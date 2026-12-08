"""Opening SCI on a linked checkout leaves compatible gateways running."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time


def test_linked_chat_reuses_the_gateway_and_next_start_uses_the_update(tmp_path, monkeypatch):
    from gateway import control_socket, status
    from hermes_cli import gateway_runtime as runtime, gateway_runtime_discovery, gateway_runtime_start
    from hermes_cli import gateway_runtime_service
    from plugins.boltzmann import host
    from science_layer import gateway_generation

    root = tmp_path / '.agentsci'
    profile = root / 'profiles' / 'research'
    profile.mkdir(parents=True)
    (root / 'config.yaml').write_text('{}')
    selected = tmp_path / 'checkout/builds/candidate'
    selected.mkdir(parents=True)
    release = root / 'runtime/releases/old'
    old_build = release / 'builds/candidate'
    old_build.mkdir(parents=True)
    (release / '.agsci-release.json').write_text('{}')
    generation = 'updated'
    (selected / '.sci-runtime-generation.json').write_text(json.dumps({'generation': generation}))
    monkeypatch.setenv('HERMES_HOME', str(root))
    monkeypatch.setenv('AGSCI_RUNTIME_GENERATION', generation)
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(host, 'state_root', lambda: root)
    monkeypatch.setattr(gateway_generation, '__file__', str(selected / 'science_layer/gateway_generation.py'))
    processes = []
    lifecycle = []

    def start_process(build, *, generation=None):
        env = {**os.environ, 'HERMES_HOME': str(root), 'HERMES_INSTALL_ROOT': str(build)}
        env.pop('AGSCI_RUNTIME_GENERATION', None)
        if generation is not None:
            env['AGSCI_RUNTIME_GENERATION'] = generation
        process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], env=env)
        processes.append(process)
        return process

    def identify(control, *, timeout):
        assert control == root
        assert worker.poll() is None
        return dict(kind=status._GATEWAY_KIND, hermes_home=str(root), runtime_protocol=1, pid=worker.pid,
                    start_time=status.get_process_start_time(worker.pid), supervisor='none', state='ready')

    def discover(home, *, timeout):
        assert home in {profile, root}
        if worker.poll() is not None:
            return runtime.GatewayDiscovery('absent')
        return runtime.GatewayDiscovery('ready', runtime.GatewayEndpoint(
            'profile-id', str(worker.pid), 1, 1, 'http://127.0.0.1:2020', 'none',
            frozenset(), control_home=str(root), code_sha='the-same-hermes-commit'))

    def pause(control, *, timeout):
        raise AssertionError('Opening a chat must not request a gateway shutdown')

    def spawn(home, *, deadline, idle_exit):
        nonlocal worker
        assert home == root
        lifecycle.append('start')
        worker = start_process(selected, generation=generation)
        return worker

    monkeypatch.setattr(gateway_runtime_discovery, 'query_identify', identify)
    monkeypatch.setattr(runtime, 'discover_gateway_endpoint', discover)
    monkeypatch.setattr(control_socket, 'query_gateway_control',
                        lambda *a, **kw: {'active_agents': 0, 'active_work': []})
    monkeypatch.setattr(control_socket, 'pause_gateway_for_update', pause)
    monkeypatch.setattr(gateway_runtime_service, 'discover_existing_gateway_service', lambda *a, **kw: None)
    monkeypatch.setattr(gateway_runtime_start, 'spawn_unmanaged_gateway', spawn)

    try:
        worker = start_process(old_build)
        verdict = runtime.ensure_gateway_runtime(profile, timeout=5)
        assert runtime.attachable(verdict)
        assert verdict.endpoint.instance_id == str(worker.pid)
        assert verdict.reason_code == 'sci_update_pending'
        assert 'next gateway start' in verdict.detail
        assert lifecycle == []

        # A separate action stops the owner. Startup now uses the published build.
        worker.terminate()
        worker.wait(timeout=5)
        updated = runtime.ensure_gateway_runtime(root, timeout=5)
        assert updated.state == 'ready'
        assert updated.endpoint.instance_id == str(worker.pid)
        assert lifecycle == ['start']
        assert runtime._observe_replacing_stale(profile, time.monotonic() + 3, set()).state == 'ready'
        assert lifecycle == ['start']

        old_pid = worker.pid
        generation = 'next-edit'
        (selected / '.sci-runtime-generation.json').write_text(json.dumps({'generation': generation}))
        stale_client = runtime._observe_replacing_stale(profile, time.monotonic() + 3, set())
        assert runtime.attachable(stale_client)
        assert 'pick up the new build' in stale_client.detail
        assert lifecycle == ['start']

        monkeypatch.setenv('AGSCI_RUNTIME_GENERATION', generation)
        refreshed = runtime.ensure_gateway_runtime(root, timeout=5)
        assert refreshed.state == 'ready'
        assert refreshed.endpoint.instance_id == str(old_pid)
        assert refreshed.reason_code == 'sci_update_pending'
        assert lifecycle == ['start']

        # Existing clients can reconnect while the next generation is pending.
        monkeypatch.setenv('AGSCI_RUNTIME_GENERATION', 'updated')
        attached = runtime.ensure_gateway_runtime(profile, timeout=5)
        assert attached.endpoint.instance_id == refreshed.endpoint.instance_id
        assert attached.reason_code == 'sci_update_pending'
        assert lifecycle == ['start']
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=5)
