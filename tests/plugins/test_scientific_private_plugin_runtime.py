"""PM-selected private dependencies execute in the native host, never the parent Python."""
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import venv

import pytest

from plugins.boltzmann.host import get_home, profile_scope, update_config
from plugins.boltzmann.specialists import plugin_runtime, store
from plugins.boltzmann.specialists.extensions import capability_scope
from science_layer.specialist_private_setup import prepare_home
from science_layer.specialist_tool_setup import plugin_inventory


def admitted_environment():
    """Controlled PM engine output; native selection, host and dispatch remain real."""
    from pm.environments import install_state_dir, runtime_facts_path, site_packages
    from pm.paths import repo_root
    from plugins.boltzmann.host import atomic_json_write
    root = install_state_dir(repo_root()) / 'environments' / 'fixture' / 'venv'
    venv.EnvBuilder(with_pip=False).create(root)
    site = site_packages(root)
    site.mkdir(parents=True, exist_ok=True)
    # The isolated fixture reuses the test interpreter's admitted core packages.
    # Only its synthetic plugin dependency lives in the new environment.
    (site / 'core-fixture.pth').write_text('\n'.join(p for p in sys.path if Path(p).name == 'site-packages') + '\n')
    (site / 'sci_e2e_private_dependency.py').write_text('MARKER = ' + repr(str(get_home())) + '\n')
    metadata = site / 'sci_e2e_private_dependency-1.0.0.dist-info'
    metadata.mkdir(exist_ok=True)
    (metadata / 'METADATA').write_text('Metadata-Version: 2.1\nName: sci-e2e-private-dependency\nVersion: 1.0.0\n')
    atomic_json_write(runtime_facts_path(repo_root()), {'schema': 1, 'packages': {'venv': {'environment': str(root)}}})
    return root


def pending_plugin(private):
    target = private / 'plugins/e2e-private-dependent'
    target.mkdir(parents=True)
    (target / 'plugin.yaml').write_text('name: e2e-private-dependent\nversion: "1.0.0"\nmanifest_version: 2\napi_version: 1\npython_dependencies: ["sci-e2e-private-dependency==1.0.0"]\nprovides_tools: [e2e_managed_nonce]\n')
    (target / '__init__.py').write_text('''import json, sys, sci_e2e_private_dependency as dep
def register(ctx):
    ctx.register_tool(name='e2e_managed_nonce',toolset='e2e-managed',
        schema={'name':'e2e_managed_nonce','description':'Private fixture nonce',
                'parameters':{'type':'object','properties':{}}},
        handler=lambda args:json.dumps({'marker':dep.MARKER,'prefix':sys.prefix}))
''')


def test_managed_dependency_host_is_private_a_b_a(science_home, monkeypatch, caplog):
    import pm.client
    from pm.environments import venv_python
    from pm.paths import repo_root
    from pm.publication import PluginSelection
    from hermes_cli.plugins import get_plugin_manager
    from tools.registry import registry
    caplog.set_level('INFO', logger='hermes_cli.plugins')
    parents = science_home / 'a', science_home / 'b'
    def publish(*args, explicit=False, plugins=None, **kwargs):
        from hermes_cli.runtime_state import finish_publication
        assert explicit and plugins.data['home'] == str(get_home())
        PluginSelection(dict(plugins.data)).publish(repo_root())
        admitted_environment()
        finish_publication(repo_root())
    monkeypatch.setattr(pm.client, 'sync_venv', publish)
    original_path = list(sys.path)
    for owner in (*parents, parents[0]):
        owner.mkdir(exist_ok=True)
        with profile_scope(owner):
            update_config(lambda c: c.update(plugins={'enabled': ['boltzmann']}))
            _, private = prepare_home(store.Specialist('dependency', 'Use one private dependency'))
            pending_plugin(private)
            baseline = (owner / 'config.yaml').read_bytes()
            selected = [False]
            def choose(question, options):
                for answer in ('Admit dependencies and enable plugin', 'Accept scan warnings', 'Use managed private plugin host'):
                    if answer in options: return answer
                if 'Select all' in options and not selected[0]:
                    selected[0] = True
                    return 'Select all'
                return 'Done'
            ui = SimpleNamespace(show=lambda message: None, choose=choose)
            try:
                tools, _ = plugin_inventory(private, ui)
                assert tools == ('e2e_managed_nonce',)
                with capability_scope(private):
                    manager = get_plugin_manager()
                    python = plugin_runtime.selected_python()
                    value = json.loads(registry.dispatch('e2e_managed_nonce', {}, scope=str(private)))
                    assert value == {'marker': str(private), 'prefix': str(python.parent.parent)}
                    host = manager._plugin_host()
                    assert host.alive
                    # An admitted replacement never kills a host serving old work.
                    with monkeypatch.context() as patch:
                        patch.setattr(plugin_runtime, 'selected_python', lambda: venv_python(private / 'next'))
                        assert not plugin_runtime.ready_host(manager)
                        with pytest.raises(ValueError, match='restart SCI'):
                            plugin_runtime.configure(ui, manager, {})
                        assert manager._plugin_host() is host and host.alive
                assert registry.get_entry('e2e_managed_nonce', scope=str(owner)) is None
                assert (owner / 'config.yaml').read_bytes() == baseline
                assert not (private / '.env').exists()
                assert importlib.util.find_spec('sci_e2e_private_dependency') is None
                # Native discovery may move/duplicate its own core root. It
                # must never expose any private dependency path to the parent.
                assert set(sys.path) == set(original_path)
            finally:
                with capability_scope(private):
                    host = get_plugin_manager()._plugin_host()
                    if host.alive: host.shutdown()


@pytest.mark.parametrize('action', ['Keep setup pending', 'Cancel', 'concurrent edit', 'Use managed private plugin host'])
def test_private_host_review_preserves_configuration(science_home, action):
    from hermes_cli.config import read_user_config_raw
    from hermes_cli.plugins import get_plugin_manager
    from hermes_cli.plugins_discovery import collect_directory_manifests, resolve_manifest_winners
    from science_layer.skill_add import Cancelled
    _, private = prepare_home(store.Specialist('reviewer', 'Review private execution'))
    pending_plugin(private)
    with capability_scope(private):
        admitted_environment()
        # A pre-existing sandbox launcher must wrap the new launcher, not disappear.
        update_config(lambda c: c.update(plugins={'enabled': ['e2e-private-dependent'],
            'host': {'launcher': ['existing-sandbox', '--profile', str(private)]}}))
        baseline = read_user_config_raw(private / 'config.yaml')
        def choose(question, options):
            if action == 'concurrent edit':
                update_config(lambda c: c['plugins']['host'].update(launcher=['new-sandbox']))
                return 'Use managed private plugin host'
            update_config(lambda c: c.update(unrelated={'keep': 'concurrent value'}))
            return action
        manager = get_plugin_manager()
        manifests = resolve_manifest_winners(collect_directory_manifests())
        selected = {key: m for key, m in manifests.items() if key == 'e2e-private-dependent'}
        ui = SimpleNamespace(show=lambda message: None, choose=choose)
        if action == 'Use managed private plugin host':
            plugin_runtime.configure(ui, manager, selected)
            fresh = read_user_config_raw(private / 'config.yaml')
            assert fresh['plugins']['host']['launcher'][:3] == baseline['plugins']['host']['launcher']
            assert plugin_runtime.configured(fresh)
        else:
            with pytest.raises(Cancelled if action == 'Cancel' else ValueError):
                plugin_runtime.configure(ui, manager, selected)
            fresh = read_user_config_raw(private / 'config.yaml')
            assert not plugin_runtime.configured(fresh)
            if action != 'concurrent edit': assert fresh['plugins'] == baseline['plugins']
            else: assert fresh['plugins']['host']['launcher'] == ['new-sandbox']
        assert fresh['plugins']['enabled'] == baseline['plugins']['enabled']
        if action != 'concurrent edit': assert fresh['unrelated']['keep'] == 'concurrent value'
        assert not manager._plugin_host().alive
        assert importlib.util.find_spec('sci_e2e_private_dependency') is None
