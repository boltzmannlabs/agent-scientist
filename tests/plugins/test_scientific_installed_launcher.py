"""The agsci launcher selects its own home and never targets a legacy installation."""

import importlib.util
import json
from pathlib import Path

import pytest


def source_checkout():
    from plugins.boltzmann.host import prototype_root
    return prototype_root() / 'distribution'


def load_source(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_installed_profiles_keep_one_home_and_private_runtime(tmp_path, monkeypatch):
    source = source_checkout()
    launcher = load_source('installed_launcher_fixture', source / 'distribution/scripts/launch.py')
    host = load_source('installed_host_fixture', source / 'science/integrations/hermes/host.py')
    home = tmp_path / '.agentsci'
    release = home / 'runtime/releases' / ('a' * 32)
    release.mkdir(parents=True)
    (release / '.agsci-release.json').write_text(json.dumps({'runtime': 'candidate', 'surface': 'web'}))
    (home / 'config.yaml').write_text('{}')
    old = tmp_path / '.sci'
    old.mkdir()
    old_config = old / 'config.yaml'
    old_config.write_text('fixture: keep this')
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(launcher, 'BASE', release)
    monkeypatch.setattr(host, 'prototype_root', lambda: release)
    monkeypatch.setenv('HERMES_HOME', str(old))
    monkeypatch.setenv('SCI_HOME', str(old))
    monkeypatch.setenv('BOLTZMANN_API_KEY', 'fixture-not-inherited')

    for profile, expected in (('main', home), ('review', home / 'profiles/review'), ('main', home)):
        selected, env = launcher.environment('candidate', profile)
        assert selected == expected
        assert Path(env['HERMES_HOME']) == expected
        assert Path(env['HERMES_INSTALL_ROOT']) == release / 'builds/candidate'
        assert Path(env['HERMES_DESKTOP_USER_DATA_DIR']) == expected / 'desktop'
        assert Path(env['HERMES_GATEWAY_LOCK_DIR']) == home / '.runtime/gateway-locks'
        assert 'SCI_HOME' not in env and 'BOLTZMANN_API_KEY' not in env
        assert launcher.inherited_selection(env)['profile'] == profile
        with host.profile_scope(expected):
            assert host.get_home() == expected

    assert old_config.read_text() == 'fixture: keep this'
    assert not (tmp_path / '.hermes').exists()
    assert not host.owns_home(old) and not host.owns_home(release)
    with pytest.raises(ValueError, match='owning Agent Scientist home'):
        launcher.checked_state_path(old)
    assert launcher.data_root('candidate', 'isolated-test') == release / 'data/isolated-test/candidate'


def test_public_launcher_collision_is_refused_before_state_creation(tmp_path, monkeypatch):
    scripts = source_checkout() / 'distribution/scripts'
    monkeypatch.syspath_prepend(str(scripts))
    installer = load_source('installed_setup_fixture', scripts / 'install_agsci.py')
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    command = bin_dir / ('agsci.cmd' if installer.os.name == 'nt' else 'agsci')
    command.write_text('existing launcher')
    home = tmp_path / '.agentsci'
    with pytest.raises(ValueError, match='already occupied'):
        installer.install_agsci(home, bin_dir, 'cli')
    assert command.read_text() == 'existing launcher'
    assert not home.exists()


def test_managed_installer_provisions_mcps_before_publishing_launcher(tmp_path, monkeypatch):
    import subprocess

    scripts = source_checkout() / 'distribution/scripts'
    monkeypatch.syspath_prepend(str(scripts))
    installer = load_source('installed_mcp_fixture', scripts / 'install_agsci.py')
    home = tmp_path / '.agentsci'
    release = home / 'runtime/releases' / ('c' * 32)
    release.mkdir(parents=True)
    public = tmp_path / 'bin/agsci'
    commands = []

    def run(command, **kwargs):
        assert not public.exists()
        assert not (home / 'runtime/current.json').exists()
        commands.append(command[2:])
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(installer.subprocess, 'run', run)
    installer.publish_release(home, public, release, 'candidate', 'cli', 'fixture-journal')
    assert commands == [['--help'], ['-p', 'main', '--run-module', 'plugins.boltzmann.default_mcps']]
    assert public.is_file()
    assert json.loads((home / 'runtime/current.json').read_text())['release'] == release.name


@pytest.mark.parametrize(('tty', 'flags', 'status', 'setup_exit', 'expected'), [
    (True, (), 3, 0, ['status', 'setup']),
    (True, (), 0, 0, ['status']),
    (True, (), 3, 130, ['status', 'setup']),
    (True, (), 1, 0, ['status']),
    (True, ('--non-interactive',), 3, 0, []),
    (False, (), 3, 0, []),
])
def test_installer_hands_off_to_quick_setup_only_after_install(
    tmp_path, monkeypatch, capsys, tty, flags, status, setup_exit, expected,
):
    from types import SimpleNamespace

    scripts = source_checkout() / 'distribution/scripts'
    monkeypatch.syspath_prepend(str(scripts))
    installer = load_source('installed_onboarding_fixture', scripts / 'install_agsci.py')
    installed = tmp_path / '.agentsci/bin/agsci_dispatch.py'
    calls = []

    def publish(home, public_bin, surface):
        assert home == installed.parent.parent
        assert surface == 'cli'
        calls.append('published')
        return installed

    def run(command, **options):
        assert command[:5] == [installer.sys.executable, '-I', str(installed), '-p', 'main']
        assert 'stdout' not in options
        if command[5:] == ['--run-module', 'science_layer.install_status']:
            calls.append('status')
            return SimpleNamespace(returncode=status)
        assert command[5:] == ['setup', '--quick']
        calls.append('setup')
        return SimpleNamespace(returncode=setup_exit)

    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(installer, 'install_agsci', publish)
    monkeypatch.setattr(installer.subprocess, 'run', run)
    monkeypatch.setattr(installer.sys.stdin, 'isatty', lambda: tty)
    monkeypatch.setattr(installer.sys.stdout, 'isatty', lambda: tty)
    assert installer.main(['--surface', 'cli', *flags]) == 0
    assert calls == ['published', *expected]
    if status == 1 or setup_exit == 130 or not expected:
        assert 'agsci setup --quick' in capsys.readouterr().out


def test_installer_readiness_requires_the_selected_profiles_credentials(tmp_path):
    from plugins.boltzmann.auth import authorize_saved_key
    from plugins.boltzmann.host import profile_scope, save_secret, update_config

    status = load_source('install_status_fixture',
                         source_checkout() / 'science/integrations/hermes/cli_layer/install_status.py')
    first, second = tmp_path / 'first', tmp_path / 'second'
    for home in (first, second):
        home.mkdir()
        with profile_scope(home):
            update_config(lambda config: config.update(model={'provider': 'boltzmann_models', 'default': 'qwen'}))
            save_secret('BOLTZMANN_API_KEY', 'fixture-key')
            assert not status.model_configured()
    with profile_scope(first):
        authorize_saved_key()
        assert status.model_configured()
    with profile_scope(second):
        save_secret('OPENROUTER_API_KEY', 'sk-or-v1-fixture-key')
    with profile_scope(second):
        assert not status.model_configured()
        update_config(lambda config: config.update(model={'provider': 'openrouter', 'default': 'fixture'}))
        assert status.model_configured()
    with profile_scope(first):
        assert status.model_configured()


def test_checkout_refresh_reloads_edits_once_for_both_launchers(tmp_path, monkeypatch):
    refresh = load_source('checkout_refresh_fixture',
                          source_checkout() / 'distribution/scripts/checkout_runtime.py')
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    source = tmp_path / 'workspace/distribution'
    scripts = source / 'distribution/scripts'
    scripts.mkdir(parents=True)
    link = tmp_path / '.agentscientist/runtime/checkout.json'
    link.parent.mkdir(parents=True)
    link.write_text(json.dumps({'checkout': str(source), 'surface': 'cli',
                                'installed_state_aliases': ['parity-review']}))
    setting = refresh.checkout_link(source)
    assert refresh.uses_installed_state(setting, 'parity-review', None, 'candidate')
    assert not refresh.uses_installed_state(setting, 'isolated-test', None, 'candidate')
    assert not refresh.uses_installed_state(setting, 'parity-review', 'baseline', 'candidate')
    assert refresh.checkout_link(tmp_path) is None

    build = source.parent / 'builds/candidate'
    output = build / 'science_layer/entry.py'
    output.parent.mkdir(parents=True)
    manifest = {'commit': 'controlled'}
    (build / '.sci-build.json').write_text(json.dumps(manifest))
    (scripts.parent / 'upstream.lock.yaml').write_text(json.dumps({'versions': {'candidate': manifest}}))
    (scripts / 'patches.py').write_text('')
    (scripts / 'sync_edges.py').write_text(
        "from pathlib import Path\n"
        "output = Path('../builds/candidate/science_layer/entry.py')\n"
        "output.write_bytes(Path('science/entry.py').read_bytes())\n"
        "with output.with_suffix('.log').open('a') as log: log.write('refresh\\n')\n"
    )
    module = source / 'science/entry.py'
    module.parent.mkdir()
    module.write_text('VALUE = 1')
    initial = refresh.refresh(source, 'candidate')
    assert output.read_text() == 'VALUE = 1'
    module.write_text('VALUE = 2')
    updated = refresh.refresh(source, 'candidate')
    assert initial != updated
    assert json.loads((build / '.sci-runtime-generation.json').read_text()) == {'generation': updated}
    assert output.read_text() == 'VALUE = 2'
    assert refresh.refresh(source, 'candidate') == updated
    assert output.with_suffix('.log').read_text().splitlines() == ['refresh', 'refresh']


def test_exit_summary_resumes_the_saved_chat_in_its_owning_profile(tmp_path, monkeypatch, capsys):
    from datetime import datetime
    import os
    import shlex

    from hermes_state import SessionDB
    from plugins.boltzmann import host
    from science_layer.background_chat_launch import _classic_target, _resolve_session
    from science_layer.cli import ScientistCLI

    launcher = load_source('installed_exit_launcher', source_checkout() / 'distribution/scripts/launch.py')
    root = tmp_path / '.agentsci'
    monkeypatch.setattr(host, 'state_root', lambda: root)
    title = 'Review "quoted" notes #3 and $HOME'

    for index, profile in enumerate(('main', 'research', 'profile:main')):
        home = launcher.profile_path(root, profile)
        home.mkdir(parents=True, exist_ok=True)
        session_id = 'local-' + str(index) * 64
        with host.profile_scope(home), SessionDB(home / 'state.db') as db:
            db.create_session(session_id, 'cli')
            assert db.set_session_title(session_id, title)
            cli = ScientistCLI.__new__(ScientistCLI)
            cli.session_id = session_id
            cli.session_start = datetime.now()
            cli.conversation_history = [{'role': 'user', 'content': 'fixture'}]
            cli._session_db = db
            cli._print_exit_summary(clear_screen=False)

        hints = [shlex.split(line.strip()) for line in capsys.readouterr().out.splitlines()
                 if line.startswith(('  agsci ', '  hermes '))]
        prefix = ['agsci'] if profile == 'main' else ['agsci', '-p', profile]
        assert hints[0] == [*prefix, '--resume', session_id]
        if os.name != 'nt':
            assert hints[1] == [*prefix, f'--resume={title}']
        for hint in hints:
            selected = hint[2] if hint[1] == '-p' else 'main'
            target = _classic_target(hint[3:] if hint[1] == '-p' else hint[1:])
            assert _resolve_session(launcher.profile_path(root, selected), target) == session_id
