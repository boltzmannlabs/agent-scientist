"""Logout uses stable auth primitives and removes only the owning profile login."""


def test_registered_logout_does_not_require_optional_auth_export(science_home, monkeypatch):
    from plugins.boltzmann import auth
    from plugins.boltzmann.host import save_secret
    from hermes_cli.plugins import discover_plugins, get_plugin_command_handler
    monkeypatch.delattr(auth, 'has_local_login_state', raising=False)
    save_secret('BOLTZMANN_API_KEY', 'fixture-only')
    discover_plugins(force=True)
    handler = get_plugin_command_handler('boltzmann_logout')
    from hermes_cli.plugin_choices import bind_asker
    for answer in ('No — Keep Boltzmann models and tools connected', None):
        with bind_asker(lambda question, labels: answer):
            result = handler('', platform='local')
        assert 'cancelled' in result
        assert auth.current_key() == 'fixture-only'


def test_confirmed_logout_preserves_other_profile_and_unrelated_state(science_home):
    from plugins.boltzmann.host import profile_scope, save_secret, PluginState, update_config
    from plugins.boltzmann.auth import current_key
    from science_layer.boltzmann_logout import run, has_local_login_state
    homes = [science_home / 'a', science_home / 'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(plugins={'enabled': ['boltzmann']}))
            save_secret('BOLTZMANN_API_KEY', 'fixture-' + home.name)
            save_secret('UNRELATED_KEY', 'keep')
            PluginState('boltzmann').set('authorization', 'fixture-auth')
            PluginState('boltzmann').set('receipt', {'keep': True})
    with profile_scope(homes[0]):
        from hermes_cli.plugins import discover_plugins, get_plugin_command_handler
        from hermes_cli.plugin_choices import bind_asker
        discover_plugins(force=True)
        handler = get_plugin_command_handler('boltzmann_logout')
        with bind_asker(lambda question, labels: 'Yes — Remove this profile’s saved key and disconnect Boltzmann'):
            assert 'Signed out of Boltzmann' in handler('', platform='local')
        assert not current_key() and not has_local_login_state()
        assert PluginState('boltzmann').get('receipt') == {'keep': True}
        assert 'UNRELATED_KEY' in (homes[0] / '.env').read_text()
    with profile_scope(homes[1]):
        assert current_key() == 'fixture-b' and has_local_login_state()
        assert PluginState('boltzmann').get('authorization') == 'fixture-auth'
    with profile_scope(homes[0]):
        assert not current_key() and not has_local_login_state()
