"""Login and execution authorization remain profile-owned and fail closed."""
from pathlib import Path
import json
import pytest
from plugins.boltzmann import auth,onboarding
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import PluginState,profile_scope,update_config


def test_login_and_revocation_across_profiles(science_home,monkeypatch):
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(key=='fixture-A','verified','researcher@example.test',100,5))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:key=='fixture-A')
    a=science_home/'profiles/a';b=science_home/'profiles/b'
    for home in (a,b):home.mkdir(parents=True)
    from hermes_cli.main import _has_any_provider_configured
    with profile_scope(a):
        update_config(lambda config:config.update(model={'provider':'boltzmann_models','default':'qwen'}))
        assert not _has_any_provider_configured(strict_profile_scope=True)
        assert not auth.available()
        text=onboarding.login(token='fixture-A')
        assert 'researcher@example.test' in text and '100' in text
        assert auth.available() and auth.require_authorized()=='fixture-A'
        assert _has_any_provider_configured(strict_profile_scope=True)
        assert (a/'.env').stat().st_mode & 0o777 == 0o600
        before=PluginState('boltzmann').path.read_bytes()
    with profile_scope(b):
        update_config(lambda config:config.update(model={'provider':'boltzmann_models','default':'qwen'}))
        assert not _has_any_provider_configured(strict_profile_scope=True)
        assert not auth.available()
        with pytest.raises(PermissionError):auth.require_authorized()
        assert 'verified' in onboarding.login(token='invalid')
        assert not (b/'.env').exists()
    with profile_scope(a):
        assert auth.available() and PluginState('boltzmann').path.read_bytes()==before
        (a/'.env').write_text('BOLTZMANN_API_KEY=rotated\n')
        assert not _has_any_provider_configured(strict_profile_scope=True)
        assert not auth.available()
        with pytest.raises(PermissionError):auth.require_authorized()


def test_missing_profile_key_points_to_boltzmann_login_not_generic_config(science_home):
    """A main-profile key stays isolated; the error tells the owner how to authorize this profile."""
    import importlib.util
    from plugins.boltzmann.host import save_secret
    from hermes_cli.auth import AuthError
    from hermes_cli.runtime_provider import resolve_runtime_provider
    provider_path = Path(__file__).resolve().parents[3] / 'plugins' / 'model-providers' / 'boltzmann_models' / '__init__.py'
    spec = importlib.util.spec_from_file_location('boltzmann_model_provider_test', provider_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # register the provider-owned profile resolver

    main = science_home / 'main'
    named = science_home / 'profiles' / 'experiment'
    main.mkdir()
    named.mkdir(parents=True)
    with profile_scope(main):
        save_secret('BOLTZMANN_API_KEY', 'fixture-main-key')
        auth.authorize_saved_key()
    with profile_scope(named):
        update_config(lambda config: config.update(model={'provider':'boltzmann_models','default':'codex'}))
        with pytest.raises(AuthError) as error:
            resolve_runtime_provider(requested='boltzmann_models', target_model='codex')
        message = str(error.value)
        assert '/boltzmann_login' in message
        assert 'this profile' in message
        assert 'hermes' not in message and 'config set' not in message
        assert 'BOLTZMANN_API_KEY' not in message
        assert not auth.available()


def test_authentication_request_contract(monkeypatch):
    from plugins.boltzmann.authentication import authenticate
    import requests
    seen=[]
    class Response:
        status_code=200
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def iter_content(self,chunk_size):
            yield json.dumps({'success':True,'email':'scientist@example.test','credits':123.45,'freezedCredits':10}).encode()
    def get(url,**kwargs):seen.append((url,kwargs));return Response()
    monkeypatch.setattr(requests,'get',get)
    result=authenticate('fixture')
    assert result.authenticated and result.credits==123.45
    url,kw=seen[0]
    assert url.endswith('/agent-authenticate') and kw['json']=={'apiToken':'fixture'}
    assert kw['allow_redirects'] is False and kw['timeout']>0 and 'params' not in kw


def test_standalone_login_cancellation_preserves_profile_state(science_home,monkeypatch,capsys):
    import plugins.boltzmann as plugin
    from plugins.boltzmann.host import save_secret
    from hermes_cli import secret_prompt
    homes={name:science_home/name for name in ('a','b')};snapshots={}
    for name,home in homes.items():
        home.mkdir()
        with profile_scope(home):
            update_config(lambda c:c.update(model={'provider':'fixture','default':name}))
            save_secret('BOLTZMANN_API_KEY','fixture-retained-'+name)
            auth.authorize_saved_key();state=PluginState('boltzmann')
            state.set('unrelated',{'keep':name})
            snapshots[name]={p:p.read_bytes() for p in (home/'config.yaml',home/'.env',state.path)}
    for name in ('a','b','a'):
        with profile_scope(homes[name]):
            for error in (KeyboardInterrupt,EOFError):
                def cancel(*a,**kw):raise error()
                monkeypatch.setattr(secret_prompt,'masked_secret_prompt',cancel)
                try:plugin._login_cli(None)
                except (KeyboardInterrupt,EOFError):pytest.fail('Standalone login leaked secret-prompt cancellation.')
                assert auth.available()
            assert all(p.read_bytes()==value for p,value in snapshots[name].items())
    output=capsys.readouterr().out
    assert 'Boltzmann login cancelled.' in output and 'Traceback' not in output
    assert all('fixture-retained-'+name not in output for name in homes)


def test_standalone_login_rejection_returns_failure_and_keeps_saved_authorization(science_home,monkeypatch,capsys):
    import plugins.boltzmann as plugin
    from plugins.boltzmann.host import save_secret
    from hermes_cli import secret_prompt
    save_secret('BOLTZMANN_API_KEY','fixture-retained')
    save_secret('OTHER_SERVICE_API_KEY','fixture-unrelated')
    auth.authorize_saved_key();state=PluginState('boltzmann');state.set('unrelated',{'keep':True})
    before={p:p.read_bytes() for p in (science_home/'config.yaml',science_home/'.env',state.path)}
    monkeypatch.setattr(secret_prompt,'masked_secret_prompt',lambda *a,**kw:'fixture-rejected')
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(False,'Key rejected. Nothing was saved.'))
    with pytest.raises(SystemExit) as stopped:plugin._login_cli(None)
    assert stopped.value.code==1
    assert auth.available() and auth.current_key()=='fixture-retained'
    assert all(p.read_bytes()==value for p,value in before.items())
    output=capsys.readouterr().out
    assert 'Key rejected' in output and 'fixture-rejected' not in output and 'fixture-unrelated' not in output
