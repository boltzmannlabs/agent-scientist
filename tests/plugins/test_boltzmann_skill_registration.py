"""Bundled instructions remain resolvable across auth changes without granting execution."""
import json

from plugins.boltzmann import auth
from plugins.boltzmann.host import profile_scope,save_secret,update_config


def test_instruction_discovery_and_late_authorization_stay_separate_across_profiles(science_home):
    from hermes_cli.plugins import discover_plugins,get_plugin_manager
    from tools.registry import registry
    from tools.skills_tool import skill_view
    homes=[science_home/'a',science_home/'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            update_config(lambda c:c.update(plugins={'enabled':['boltzmann']}))
            discover_plugins(force=True)
            manager=get_plugin_manager()
            entry=registry.get_entry('boltzmann_submit',scope=manager.scope_key)
            assert entry is not None and not entry.check_fn()
            response=json.loads(skill_view('boltzmann:tools',preprocess=False))
            assert response['success'],response
            assert 'Boltzmann tools' in response['content']
            if home==homes[0]:
                save_secret(auth.KEY_NAME,'fixture-late-authorized')
                auth.authorize_saved_key()
                # No plugin reload: metadata must not depend on the old auth snapshot.
                assert entry.check_fn() and get_plugin_manager() is manager
            linked=json.loads(skill_view('boltzmann:tools',
                file_path='references/modules/protein-antibody-generation.md',preprocess=False))
            assert linked['success'] and 'Random_Antibody_Generation' in linked['content']
    for home,ready in ((homes[0],True),(homes[1],False),(homes[0],True)):
        with profile_scope(home):
            discover_plugins()
            entry=registry.get_entry('boltzmann_submit',scope=get_plugin_manager().scope_key)
            assert bool(entry.check_fn()) is ready
            assert json.loads(skill_view('boltzmann:tools',preprocess=False))['success']


def test_explicitly_disabled_instructions_are_not_reenabled_by_static_registration(science_home):
    from hermes_cli.plugins import discover_plugins
    from tools.skills_tool import skill_view
    update_config(lambda c:c.update(skills={'disabled':['boltzmann:tools']}))
    discover_plugins(force=True)
    response=json.loads(skill_view('boltzmann:tools',preprocess=False))
    assert not response['success'] and 'disabled' in response['error'].lower(),response
    assert not auth.available()
