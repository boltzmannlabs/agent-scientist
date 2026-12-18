"""SCI UI routes share profile authorization and never execute scientific operations."""
import importlib.util
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from plugins.boltzmann import __file__ as plugin_file


def test_read_only_dashboard_catalog_and_account_do_not_expose_credentials(science_home):
    path=Path(plugin_file).parent/'dashboard/plugin_api.py'
    spec=importlib.util.spec_from_file_location('scientific_ui_api',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    app=FastAPI();app.include_router(module.router,prefix='/api/plugins/boltzmann')
    with TestClient(app) as client:
        response=client.get('/api/plugins/boltzmann/catalog?query=enzyme')
        assert response.status_code==200 and response.json()['tools'] and not response.json()['authorized']
        account=client.get('/api/plugins/boltzmann/account').json()
        assert not account['available'] and not account['authorization']
        assert 'api_key' not in str(account).lower()
        assert client.post('/api/plugins/boltzmann/catalog').status_code==405


def test_overview_distinguishes_live_tools_from_pending_and_unconnected_services(science_home):
    from plugins.boltzmann import services
    from plugins.boltzmann.host import update_config
    update_config(lambda c:c.update(mcp_servers={'company':{'enabled':True,'url':'https://fixture.invalid/mcp'}},
        platform_toolsets={'cli':['boltzmann']}))
    # A saved choice does not claim that an unprobed MCP is connected, or that
    # credentials grant access in an existing conversation's frozen toolset.
    output=services.capability_overview(conversation_tools={'read_file'})
    assert 'mcp:company: enabled for new conversations; dependencies/connection not probed' in output
    assert 'tool:read_file · available in this conversation' in output
    assert 'tool:boltzmann_submit · missing profile authorization; execution blocked' in output
    assert 'api_key' not in output.lower()


def test_rejected_replacement_login_is_failure_even_when_previous_key_remains_authorized(science_home,monkeypatch):
    from types import SimpleNamespace
    from plugins.boltzmann import auth,onboarding
    from science_layer import rpc
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import profile_scope
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(
        key=='fixture-approved','Verified' if key=='fixture-approved' else 'Replacement rejected'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:key=='fixture-approved')
    path=Path(plugin_file).parent/'dashboard/plugin_api.py'
    spec=importlib.util.spec_from_file_location('scientific_login_api',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    app=FastAPI();app.include_router(module.router)
    methods={};rpc.register(SimpleNamespace(register_rpc=lambda name,handler:methods.update({name:handler})))
    a=science_home/'profiles/a';b=science_home/'profiles/b'
    for home in (a,b):home.mkdir(parents=True)
    with profile_scope(a):
        assert onboarding.verify_and_save(token='fixture-approved').authenticated
        before=(a/'.env').read_bytes()
        assert auth.available()
        with TestClient(app) as client:
            result=client.post('/login',json={'api_key':'fixture-rejected'}).json()
        assert result['authorized'] is False and result['ok'] is False
        assert result['message']=='Replacement rejected'
        rpc_result=methods['login']({'api_key':'fixture-rejected'})
        assert rpc_result['authorized'] is False and rpc_result['message']==result['message']
        assert (a/'.env').read_bytes()==before and auth.available()
    with profile_scope(b):
        assert not methods['login']({'api_key':'fixture-rejected'})['authorized']
        assert not (b/'.env').exists() and not auth.available()
    with profile_scope(a):
        assert auth.available() and (a/'.env').read_bytes()==before


def test_distribution_update_status_is_truthful_and_never_updates_a_runtime(science_home,monkeypatch):
    import json,subprocess
    from plugins.boltzmann.host import profile_scope,save_secret
    path=Path(plugin_file).parent/'dashboard/plugin_api.py'
    spec=importlib.util.spec_from_file_location('scientific_distribution_api',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    app=FastAPI();app.include_router(module.router,prefix='/api/plugins/boltzmann')
    metadata=json.loads((path.parents[3]/'.sci-build.json').read_text())
    def forbidden(*args,**kwargs):raise AssertionError('A managed-distribution status request must not run commands')
    monkeypatch.setattr(subprocess,'run',forbidden)
    homes=[science_home/'profiles'/name for name in ('a','b')]
    for home in homes:home.mkdir(parents=True)
    for home in [*homes,homes[0]]:
        with profile_scope(home):
            save_secret('SCI_FIXTURE_PRIVATE_TOKEN','private-'+home.name)
            before=(home/'.env').read_bytes()
            with TestClient(app) as client:
                response=client.get('/api/plugins/boltzmann/distribution/update/check?force=true')
                assert response.status_code==200
                status=response.json()
                assert status['current_version'] == str(metadata['distribution_version']).lstrip('v')
                assert status['current_version'] == '0.2.3'
                assert status['distribution_version'] == metadata['distribution_version']
                assert status['runtime_release']==metadata['release']
                assert status['runtime_commit']==metadata['commit']
                assert status['behind'] is None and not status['update_available'] and not status['can_apply']
                refused=client.post('/api/plugins/boltzmann/distribution/update').json()
                assert refused['ok'] is False and refused['error']=='managed_distribution'
                assert 'private-'+home.name not in str(status)+str(refused)
            assert (home/'.env').read_bytes()==before


def _make_urlopen_mock(payload_bytes, expected_urls=None):
    class FakeResponse:
        def __init__(self, data):
            self._data = data
        def read(self):
            return self._data
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
    def fake_urlopen(request, timeout=0):
        url = request.full_url if hasattr(request, 'full_url') else str(request)
        if expected_urls is not None:
            expected_urls.append(url)
        return FakeResponse(payload_bytes)
    return fake_urlopen


def test_distribution_update_check_detects_remote_commits_from_update_source(science_home, monkeypatch):
    import json, subprocess, urllib.request
    from plugins.boltzmann import host
    state = science_home / 'managed-sci'
    state.mkdir(parents=True)
    (state / 'update-source.json').write_text(json.dumps({
        'url': 'https://github.com/boltzmannlabs/Agent-Scientist.git',
        'branch': 'main',
        'commit': '1111111111111111111111111111111111111111',
    }))
    monkeypatch.setattr(host, 'state_root', lambda: state)
    monkeypatch.setattr(subprocess, 'run', lambda *a, **kw: (_ for _ in ()).throw(AssertionError('No subprocesses allowed')))
    called = []
    monkeypatch.setattr(urllib.request, 'urlopen', _make_urlopen_mock(json.dumps({'ahead_by': 3}).encode(), called))
    path = Path(plugin_file).parent / 'dashboard/plugin_api.py'
    spec = importlib.util.spec_from_file_location('scientific_update_source_api', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    app = FastAPI(); app.include_router(module.router, prefix='/api/plugins/boltzmann')
    with TestClient(app) as client:
        ahead = client.get('/api/plugins/boltzmann/distribution/update/check?force=true').json()
        assert ahead['update_available'] is True
        assert ahead['behind'] == 3
        assert ahead['update_command'] == 'sci update'
        assert ahead['can_apply'] is True
        assert '3 new commits' in ahead['message']
        monkeypatch.setattr(urllib.request, 'urlopen', _make_urlopen_mock(json.dumps({'ahead_by': 0}).encode()))
        current = client.get('/api/plugins/boltzmann/distribution/update/check?force=true').json()
        assert current['update_available'] is False
        assert current['behind'] == 0
        assert current['update_command'] == 'sci update'
        assert current['can_apply'] is True
    assert any('boltzmannlabs/Agent-Scientist/compare/1111111111111111111111111111111111111111...main' in u for u in called)


def test_distribution_update_check_detects_remote_commits_from_git_checkout(science_home, monkeypatch):
    import json, subprocess, urllib.request
    from plugins.boltzmann import host
    state = science_home / 'checkout-sci'
    (state / 'runtime').mkdir(parents=True)
    checkout = science_home / 'checkout-repo'
    (checkout / '.git' / 'refs' / 'heads').mkdir(parents=True)
    (checkout / '.git' / 'HEAD').write_text('ref: refs/heads/main\n')
    (checkout / '.git' / 'refs' / 'heads' / 'main').write_text('2222222222222222222222222222222222222222\n')
    (checkout / '.git' / 'config').write_text('[remote "origin"]\n\turl = https://github.com/boltzmannlabs/Agent-Scientist.git\n')
    (state / 'runtime' / 'checkout.json').write_text(json.dumps({'checkout': str(checkout)}))
    monkeypatch.setattr(host, 'state_root', lambda: state)
    monkeypatch.setattr(subprocess, 'run', lambda *a, **kw: (_ for _ in ()).throw(AssertionError('No subprocesses allowed')))
    called = []
    monkeypatch.setattr(urllib.request, 'urlopen', _make_urlopen_mock(json.dumps({'ahead_by': 2}).encode(), called))
    path = Path(plugin_file).parent / 'dashboard/plugin_api.py'
    spec = importlib.util.spec_from_file_location('scientific_update_checkout_api', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    app = FastAPI(); app.include_router(module.router, prefix='/api/plugins/boltzmann')
    with TestClient(app) as client:
        resp = client.get('/api/plugins/boltzmann/distribution/update/check?force=true').json()
        assert resp['update_available'] is True
        assert resp['behind'] == 2
        assert resp['update_command'] == 'git pull'
        assert resp['can_apply'] is False
    assert any('boltzmannlabs/Agent-Scientist/compare/2222222222222222222222222222222222222222...main' in u for u in called)


def test_sci_distribution_cli_update_check_shows_commits_behind(science_home, monkeypatch):
    import json, urllib.request
    from pathlib import Path
    from science_layer import update_check

    state = science_home / 'cli-update-home'
    state.mkdir(parents=True)
    (state / 'update-source.json').write_text(json.dumps({
        'url': 'https://github.com/boltzmannlabs/Agent-Scientist.git',
        'branch': 'main',
        'commit': '3333333333333333333333333333333333333333',
    }), encoding='utf-8')
    update_check._memory_cache.clear()
    monkeypatch.setattr(update_check, '_default_state_root', lambda: state)

    called = []
    monkeypatch.setattr(urllib.request, 'urlopen', _make_urlopen_mock(json.dumps({'ahead_by': 4}).encode(), called))
    res = update_check.check_sci_updates(force=True)
    assert res['supported'] is True
    assert res['behind'] == 4
    assert res['updateAvailable'] is True
    assert res['update_command'] == 'sci update'
    assert any('compare/3333333333333333333333333333333333333333...main' in u for u in called)

    # Cached result avoids hitting network again when force=False.
    monkeypatch.setattr(urllib.request, 'urlopen', lambda *a, **kw: (_ for _ in ()).throw(AssertionError('expected cache hit')))
    cached = update_check.check_sci_updates(force=False)
    assert cached['behind'] == 4

    # Passive banner check returns gracefully when offline/unmatched.
    monkeypatch.delenv('PYTEST_CURRENT_TEST', raising=False)
    monkeypatch.setattr(urllib.request, 'urlopen', lambda *a, **kw: (_ for _ in ()).throw(OSError('offline')))
    offline = update_check.check_sci_updates(force=True, passive=True)
    assert offline['supported'] is False and offline['behind'] is None
    monkeypatch.setenv('PYTEST_CURRENT_TEST', 'test_scientific_ui_api')


def test_dashboard_background_update_lifecycle_and_status(science_home, monkeypatch):
    import json, sys, time
    from plugins.boltzmann import host
    from science_layer import update_runner

    state = science_home / 'bg-update-home'
    state.mkdir(parents=True)
    (state / 'update-source.json').write_text(json.dumps({
        'url': 'https://github.com/boltzmannlabs/Agent-Scientist.git',
        'branch': 'main',
        'commit': '1111111111111111111111111111111111111111',
    }), encoding='utf-8')
    monkeypatch.setattr(host, 'state_root', lambda: state)
    update_runner._JOBS.clear()

    success_script = (
        "import time, sys\n"
        "print('Pulling latest changes...', flush=True)\n"
        "time.sleep(0.25)\n"
        "print('Update completed cleanly.', flush=True)\n"
    )
    monkeypatch.setattr(
        update_runner,
        'resolve_update_plan',
        lambda home=None, *, url=None, branch=None: {
            'mode': 'managed',
            'root': state,
            'cwd': state,
            'cmd': [sys.executable, '-u', '-c', success_script],
        },
    )

    path = Path(plugin_file).parent / 'dashboard/plugin_api.py'
    spec = importlib.util.spec_from_file_location('scientific_bg_update_api', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    app = FastAPI(); app.include_router(module.router, prefix='/api/plugins/boltzmann')

    with TestClient(app) as client:
        idle = client.get('/api/plugins/boltzmann/distribution/update/status').json()
        assert idle['status'] == 'idle' and idle['ok'] is True and idle['restart_required'] is False

        started = client.post('/api/plugins/boltzmann/distribution/update').json()
        assert started['ok'] is True and started['status'] == 'running' and started['pid']
        assert started['already_running'] is False and started['mode'] == 'managed'

        dedup = client.post('/api/plugins/boltzmann/distribution/update').json()
        assert dedup['ok'] is True and dedup['already_running'] is True and dedup['pid'] == started['pid']

        deadline = time.monotonic() + 10
        final = {}
        while time.monotonic() < deadline:
            final = client.get('/api/plugins/boltzmann/distribution/update/status').json()
            if final['status'] != 'running':
                break
            time.sleep(0.05)

        assert final['status'] == 'succeeded'
        assert final['ok'] is True
        assert final['exit_code'] == 0
        assert final['restart_required'] is True
        assert 'Update completed cleanly.' in final['log_tail']
        assert Path(final['log_path']).is_file()

        # Verify failed update reporting
        update_runner._JOBS.clear()
        monkeypatch.setattr(
            update_runner,
            'resolve_update_plan',
            lambda home=None, *, url=None, branch=None: {
                'mode': 'checkout',
                'root': state,
                'cwd': state,
                'cmd': [sys.executable, '-u', '-c', "import sys; print('boom error line', flush=True); sys.exit(2)"],
            },
        )
        failed_start = client.post('/api/plugins/boltzmann/distribution/update').json()
        assert failed_start['ok'] is True and failed_start['status'] == 'running'
        deadline = time.monotonic() + 10
        failed_final = {}
        while time.monotonic() < deadline:
            failed_final = client.get('/api/plugins/boltzmann/distribution/update/status').json()
            if failed_final['status'] != 'running':
                break
            time.sleep(0.05)
        assert failed_final['status'] == 'failed'
        assert failed_final['ok'] is False
        assert failed_final['exit_code'] == 2
        assert failed_final['restart_required'] is False
        assert 'boom error line' in (failed_final.get('error') or '')

    update_runner._JOBS.clear()


def test_dashboard_gateway_restart_detaches_when_noninteractive(science_home, monkeypatch):
    from types import SimpleNamespace
    import pytest
    from hermes_cli import gateway, gateway_runtime_start, gateway_supervised_restart

    calls = []
    monkeypatch.setattr(gateway, "get_hermes_home", lambda: science_home)
    monkeypatch.setattr(gateway_runtime_start, "start_detached_replacement", lambda home, *, force=False: calls.append(("detached", home, force)) or 0)
    monkeypatch.setattr(gateway, "run_gateway", lambda verbose=0, force=False: calls.append(("foreground", force)))

    monkeypatch.setenv("HERMES_NONINTERACTIVE", "1")
    with pytest.raises(SystemExit) as exc:
        gateway_supervised_restart.start_restart_replacement(SimpleNamespace(detach=False), force=False)
    assert exc.value.code == 0
    assert calls == [("detached", science_home, False)]

    calls.clear()
    monkeypatch.delenv("HERMES_NONINTERACTIVE", raising=False)
    gateway_supervised_restart.start_restart_replacement(SimpleNamespace(detach=False), force=True)
    assert calls == [("foreground", True)]


def test_dashboard_gateway_start_detaches_when_noninteractive_without_service(science_home, monkeypatch, capsys):
    from types import SimpleNamespace
    import pytest
    from hermes_cli import gateway, gateway_profile_lifecycle, gateway_runtime_start

    calls = []
    monkeypatch.setattr(gateway_profile_lifecycle, "profile_lifecycle", lambda verb, args: False)
    monkeypatch.setattr(gateway, "_guard_named_profile_under_multiplexer", lambda *, force=False: None)
    monkeypatch.setattr(gateway, "_dispatch_via_service_manager_if_s6", lambda verb: False)
    monkeypatch.setattr(gateway, "_service_mgmt_blocked", lambda: False)
    monkeypatch.setattr(gateway, "_installed_service_kind", lambda: None)
    monkeypatch.setattr(gateway, "get_hermes_home", lambda: science_home)
    monkeypatch.setattr(gateway, "find_gateway_pids", lambda: [])
    monkeypatch.setattr(
        gateway_runtime_start,
        "start_detached_replacement",
        lambda home, *, force=False: calls.append(("detached", home, force)) or 0,
    )
    monkeypatch.setattr(gateway, "_service_backend", lambda: "systemd")
    monkeypatch.setattr(gateway, "_service_call", lambda backend, verb, system: calls.append(("service", backend, verb, system)))

    args = SimpleNamespace(system=False, all=False, force=False)

    monkeypatch.setenv("HERMES_NONINTERACTIVE", "1")
    with pytest.raises(SystemExit) as exc:
        gateway._cmd_start(args)
    assert exc.value.code == 0
    assert calls == [("detached", science_home, False)]

    # Already running in non-interactive mode: no duplicate spawn
    calls.clear()
    monkeypatch.setattr(gateway, "find_gateway_pids", lambda: [43210])
    gateway._cmd_start(args)
    assert calls == []
    assert "43210" in capsys.readouterr().out

    # Interactive mode still delegates to the OS service backend
    calls.clear()
    monkeypatch.delenv("HERMES_NONINTERACTIVE", raising=False)
    gateway._cmd_start(args)
    assert calls == [("service", "systemd", "start", False)]


def test_dashboard_gateway_restart_cooldown_does_not_coalesce_failed_restart(monkeypatch):
    from unittest.mock import MagicMock
    from hermes_cli import web_server, web_server_gateway

    failed = MagicMock()
    failed.poll.return_value = 1
    failed.pid = 111
    fresh = MagicMock()
    fresh.poll.return_value = None
    fresh.pid = 222

    spawned = [failed, fresh]
    monkeypatch.setattr(web_server, "_LAST_GATEWAY_RESTART", None)
    monkeypatch.setattr(web_server_gateway, "_ACTION_PROCS", {})
    monkeypatch.setattr(web_server_gateway, "_ACTION_COMMANDS", {})
    monkeypatch.setattr(web_server_gateway, "_gateway_subcommand", lambda profile, verb: ["gateway", verb])
    monkeypatch.setattr(web_server_gateway, "_spawn_hermes_action", lambda subcommand, name: spawned.pop(0))
    times = iter([100.0, 102.0, 102.0])
    monkeypatch.setattr(web_server.time, "monotonic", lambda: next(times))

    first, first_reused = web_server._spawn_gateway_restart()
    second, second_reused = web_server._spawn_gateway_restart()

    assert first is failed and first_reused is False
    assert second is fresh and second_reused is False
    monkeypatch.setattr(web_server, "_LAST_GATEWAY_RESTART", None)


def test_sci_venv_runtime_python_avoids_bare_store_python_without_committed_env(science_home, monkeypatch):
    import os
    import subprocess
    import sys
    from pathlib import Path
    from hermes_cli import _launchers, gateway
    from pm import environments as pm_envs

    root = Path(_launchers.__file__).resolve().parents[1]
    fake_store_python = science_home / "pm-store" / "python-3.14" / "bin" / "python3"
    fake_store_python.parent.mkdir(parents=True)
    fake_store_python.write_text("", encoding="utf-8")

    monkeypatch.setattr(_launchers, "resolve_store_python", lambda _r, **_k: fake_store_python)
    monkeypatch.setattr(gateway, "PROJECT_ROOT", root)

    # 1. Fresh managed install (no PM committed_venv): venv keeps sys.executable, not bare store Python
    monkeypatch.delenv("SCI_COMMAND_NAME", raising=False)
    monkeypatch.setattr(pm_envs, "committed_venv", lambda _r: None)
    assert _launchers.preferred_runtime_python(root) == Path(sys.executable)
    assert gateway.get_python_path() == str(Path(sys.executable))
    cmd = _launchers.runtime_command(root, ["gateway", "status"])
    assert Path(cmd[0]) == Path(sys.executable)

    # 2. SCI-managed venv keeps sys.executable even if a stale PM committed_venv exists
    monkeypatch.setenv("SCI_COMMAND_NAME", "sci")
    monkeypatch.setattr(pm_envs, "committed_venv", lambda _r: science_home / "stale-pm-venv")
    assert _launchers.preferred_runtime_python(root) == Path(sys.executable)
    assert gateway.get_python_path() == str(Path(sys.executable))
    inst_cmd = _launchers.installation_command(root, ["gateway", "run"])
    assert Path(inst_cmd[0]) == Path(sys.executable)

    # 3. Non-SCI install WITH a committed PM venv still selects PM's store Python
    monkeypatch.delenv("SCI_COMMAND_NAME", raising=False)
    assert _launchers.preferred_runtime_python(root) == fake_store_python
    assert gateway.get_python_path() == str(fake_store_python)

    # 4. End-to-end child boot via runtime_command with empty HERMES_HOME (no installs/<key>/facts.json)
    #    and HERMES_RUNTIME_DIR pointing at a PM store containing bare store Python: must NOT fail
    #    with "no dependency environment is committed for this install".
    monkeypatch.undo()
    empty_home = science_home / "fresh-home"
    empty_home.mkdir(parents=True)
    env = dict(os.environ)
    env["HERMES_HOME"] = str(empty_home)
    env["SCI_COMMAND_NAME"] = "sci"
    pm_dir = root.parent.parent / "environments" / "pm-candidate"
    if pm_dir.is_dir():
        env["HERMES_RUNTIME_DIR"] = str(pm_dir)
    monkeypatch.setenv("HERMES_HOME", str(empty_home))
    monkeypatch.setenv("SCI_COMMAND_NAME", "sci")
    if pm_dir.is_dir():
        monkeypatch.setenv("HERMES_RUNTIME_DIR", str(pm_dir))
    probe_cmd = _launchers.runtime_command(
        root,
        code="import ruamel.yaml, fastapi; print('BOOT_OK')",
    )
    result = subprocess.run(
        probe_cmd, cwd=str(root), env=env, capture_output=True, text=True, timeout=30, check=False
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "BOOT_OK" in result.stdout
    assert "no dependency environment is committed" not in result.stderr
