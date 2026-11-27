"""Real plugin/provider loading verifies public interface compatibility."""
from plugins.boltzmann import auth,onboarding
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.catalog import render_catalog


def test_plugin_and_provider_discovery(science_home,monkeypatch):
    from hermes_cli.plugins import discover_plugins,get_plugin_manager,get_plugin_commands
    from providers import get_provider_profile
    discover_plugins(force=True)
    manager=get_plugin_manager()
    commands=get_plugin_commands()
    assert 'boltzmann_login' in commands and 'add_boltzmann' not in commands
    assert 'boltzmann_tools' in commands
    assert 'add_boltz' not in commands
    provider=get_provider_profile('boltzmann_models')
    assert provider and provider.listed()
    from tools.registry import registry
    from toolsets import get_toolset_names
    assert registry.get_entry('sci_specialist_run',scope=manager.scope_key)
    assert 'science_specialists' in get_toolset_names()
    for tool in ('boltzmann_submit','boltzmann_status','boltzmann_download','boltzmann_upload'):
        entry=registry.get_entry(tool,scope=manager.scope_key)
        assert entry and entry.schema['parameters']['properties']
    assert not auth.available()
    for row in manager.list_plugins():
        if row.get('name')=='boltzmann':assert not row.get('error'),row
    text=render_catalog('enzyme')
    assert 'locked' in text and 'boltzmann_submit' not in text
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    onboarding.login(token='fixture-key')
    assert auth.available()
    assert 'configured for this profile' in render_catalog('enzyme')
