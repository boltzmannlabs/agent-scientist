"""Verified login refreshes the execution owner, without cross-profile key or prompt changes."""
import json
from types import SimpleNamespace

from plugins.boltzmann import auth,onboarding,gateway_activation
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import get_home,profile_scope,save_secret,update_config


def test_login_recovers_stale_skill_registration_in_owning_profile(science_home,monkeypatch):
    from agent.secret_scope import build_profile_secret_scope
    from hermes_cli import plugins_activation
    from hermes_cli.plugins import discover_plugins,get_plugin_manager
    from tools.skills_tool import skill_view
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    homes=[science_home/'a',science_home/'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            update_config(lambda c:c.update(plugins={'enabled':['boltzmann']}))
            save_secret('UNRELATED_SERVICE_KEY','preserve-'+home.name)
            discover_plugins(force=True)
            get_plugin_manager().remove_plugin_skill('boltzmann:tools')
            assert not json.loads(skill_view('boltzmann:tools',preprocess=False))['success']
    calls=[]
    def reload():
        calls.append(get_home());assert auth.available()
        discover_plugins(force=True)
        return {'reloaded':True}
    monkeypatch.setattr(plugins_activation,'reload_running_gateway',reload)
    monkeypatch.setattr(gateway_activation,'_gateway_workflow',gateway_activation.workflow_status)
    for home in (homes[0],homes[1],homes[0]):
        with profile_scope(home):
            message=onboarding.login(token='fixture-'+home.name)
            assert 'authorized' in message and 'No new key' not in message
            assert gateway_activation.workflow_status()['skill_available']
            assert auth.current_key()=='fixture-'+home.name
            assert build_profile_secret_scope(home)['UNRELATED_SERVICE_KEY']=='preserve-'+home.name
    assert calls==[homes[0],homes[1],homes[0]]
    with profile_scope(homes[1]):assert auth.current_key()=='fixture-b'


def test_rejection_reload_failure_and_inprocess_owner_have_honest_outcomes(science_home,monkeypatch):
    from hermes_cli import plugins_activation
    from gateway import runtime_ownership
    from hermes_cli.gateway_client import GatewayClientError
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(key=='fixture-valid','verified' if key=='fixture-valid' else 'Rejected'))
    calls=[]
    monkeypatch.setattr(plugins_activation,'reload_running_gateway',lambda:calls.append(get_home()) or {'reloaded':True})
    def unavailable():raise GatewayClientError('unknown_method')
    monkeypatch.setattr(gateway_activation,'_gateway_workflow',unavailable)
    message=onboarding.login(token='fixture-valid')
    assert 'saved and authorized' in message and 'No new key is needed' in message
    before=(science_home/'.env').read_bytes()
    assert onboarding.login(token='fixture-invalid')=='Rejected'
    assert len(calls)==1 and auth.available() and (science_home/'.env').read_bytes()==before
    # A gateway-owned login already discovered locally; never call its own socket.
    monkeypatch.setattr(runtime_ownership,'process_ownership',SimpleNamespace(homes={runtime_ownership.canonical_home(science_home)}))
    assert gateway_activation.refresh_workflow()=='' and len(calls)==1
    update_config(lambda c:c.update(skills={'disabled':['boltzmann:tools']}))
    notice=gateway_activation.refresh_workflow()
    assert 'disabled' in notice.lower() and 'Credentials are retained' in notice
    assert auth.available() and (science_home/'.env').read_bytes()==before
