"""Shared inference lifecycle across real native profile/config/auth resolution paths."""
import argparse,base64,json,time
from pathlib import Path
from types import SimpleNamespace
import pytest
import httpx


def test_add_remove_readd_shares_only_inference_and_preserves_profile_choices(science_home):
    from plugins.boltzmann import profiles
    from plugins.boltzmann.host import profile_scope,update_config,read_config
    from hermes_cli.main_provider_setup import _save_custom_provider
    from hermes_cli.runtime_provider import resolve_runtime_provider
    from hermes_cli.inventory import load_picker_context
    from hermes_cli.providers import custom_provider_slug
    from science_layer import provider_removal as removal
    from hermes_cli.inference_library import enforce_access
    from science_layer.shared_provider_lifecycle import ProviderRemovedError
    update_config(lambda c:c.update(model={'provider':'unconfigured','default':'main-choice'}))
    a=profiles.create('llm-a');b=profiles.create('llm-b')
    for home,label in [(a,'a-choice'),(b,'b-choice')]:
        with profile_scope(home):update_config(lambda c:c.update(model={'provider':'unconfigured','default':label}))
        (home/'.env').write_text('BOLTZMANN_API_KEY=private-'+label+'\n')
        (home/'history-fixture').write_text('conversation '+label)
    preserved={h:((h/'.env').read_bytes(),(h/'history-fixture').read_bytes()) for h in (a,b)}
    provider=custom_provider_slug('Research model')
    with profile_scope(a):
        _save_custom_provider('http://127.0.0.1:19001/v1',api_key='fixture-key-1',model='fixture-model',name='Research model')
        assert not read_config().get('custom_providers')
    for home,label in [(science_home,'main-choice'),(a,'a-choice'),(b,'b-choice'),(a,'a-choice')]:
        with profile_scope(home):
            runtime=resolve_runtime_provider(requested=provider,target_model='fixture-model')
            assert runtime['api_key']=='fixture-key-1' and runtime['base_url']=='http://127.0.0.1:19001/v1'
            assert any(e['name']=='Research model' for e in load_picker_context().custom_providers)
            assert read_config()['model']['default']==label
            enforce_access(provider)
    target=next(t for t in removal.targets(science_home) if t.slug==provider)
    with profile_scope(b):
        update_config(lambda c:c.update(auxiliary={'compression':{'provider':provider,'model':'fixture-model'}}))
    with pytest.raises(removal.RemovalError,match='saved settings'):
        removal.prepare(science_home,target,everywhere=True)
    plan=removal.prepare(science_home,target,everywhere=True,replacements={b:{('auxiliary','compression'):None}})
    removal.apply(plan)
    for home in (science_home,a,b,a):
        with profile_scope(home):
            with pytest.raises(ValueError,match='disabled'):resolve_runtime_provider(requested=provider)
            with pytest.raises(ProviderRemovedError):enforce_access(provider)
    with profile_scope(b):_save_custom_provider('http://127.0.0.1:19001/v1',api_key='fixture-key-2',model='fixture-model',name='Research model')
    for home in (science_home,a,b,a):
        with profile_scope(home):assert resolve_runtime_provider(requested=provider)['api_key']=='fixture-key-2'
    for home,baseline in preserved.items():
        assert ((home/'.env').read_bytes(),(home/'history-fixture').read_bytes())==baseline
    with profile_scope(b):assert read_config()['auxiliary']['compression']['provider']=='unconfigured'
    from dotenv import dotenv_values
    shared_env=dotenv_values(science_home/'.env') if (science_home/'.env').exists() else {}
    assert 'BOLTZMANN_API_KEY' not in shared_env
    if shared_env:
        assert 'fixture-key-2' in shared_env.values()


@pytest.mark.parametrize('protection', ['referenced', 'rotated'])
def test_custom_secret_consolidation_preserves_referenced_or_concurrently_rotated_keys(science_home,monkeypatch,protection):
    refs=pytest.importorskip('hermes_cli.config_secret_refs')
    from plugins.boltzmann import profiles
    from plugins.boltzmann.host import profile_scope,update_config
    from hermes_constants import get_hermes_home
    from hermes_cli import config
    from hermes_cli.main_provider_setup import _save_custom_provider
    from dotenv import dotenv_values
    owner=profiles.create('protected-llm-key')
    endpoint='http://127.0.0.1:19002/v1'
    name=refs.endpoint_api_key_env(endpoint)
    original=config.save_env_value
    def save(key,value):
        original(key,value)
        if protection=='rotated' and key==name and get_hermes_home()==science_home:
            with profile_scope(owner):original(key,'fixture-concurrent-key')
    monkeypatch.setattr(config,'save_env_value',save)
    with profile_scope(owner):
        original('BOLTZMANN_API_KEY','fixture-private-service')
        if protection=='referenced':update_config(lambda c:c.update(retained_secret_reference='${'+name+'}'))
        _save_custom_provider(endpoint,api_key='fixture-shared-key',model='fixture',name='Protected model')
    local=dotenv_values(owner/'.env');shared=dotenv_values(science_home/'.env')
    assert local['BOLTZMANN_API_KEY']=='fixture-private-service'
    assert 'BOLTZMANN_API_KEY' not in shared
    assert shared[name]=='fixture-shared-key'
    assert local[name]==('fixture-concurrent-key' if protection=='rotated' else 'fixture-shared-key')


def test_codex_file_reference_follows_rotation_without_copying_refresh_tokens(science_home,monkeypatch):
    from plugins.boltzmann import profiles
    from plugins.boltzmann.host import profile_scope
    from science_layer import auth_codex_shared as codex
    from hermes_cli import auth,auth_commands
    from hermes_cli.runtime_provider import resolve_runtime_provider
    from hermes_cli.inference_library import before_request
    from agent.auxiliary_client import _resolve_codex_credential_and_base
    from openai import OpenAI
    external=science_home/'codex-owner';external.mkdir()
    monkeypatch.setenv('CODEX_HOME',str(external))
    monkeypatch.setattr(codex,'_confirm',lambda *args,**kwargs:True)
    from science_layer.inference_policy import provider_available
    from hermes_cli import model_switch_providers
    a=profiles.create('codex-a');b=profiles.create('codex-b')
    with profile_scope(a):assert not provider_available('openai-codex')
    seen=[]
    def token(generation,account='account-one'):
        claims={'exp':int(time.time())+3600,'sub':'fixture-user','generation':generation,
                'https://api.openai.com/auth':{'chatgpt_account_id':account}}
        payload=base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip('=')
        return 'e30.'+payload+'.fixture'
    def write(generation,account='account-one'):
        value=token(generation,account)
        (external/'auth.json').write_text(json.dumps({'tokens':{'access_token':value,'refresh_token':'external-refresh-'+str(generation)}}))
        return value
    current=write(1)
    class Client:
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def get(self,url,headers):
            seen.append(headers['Authorization'])
            return httpx.Response(200,json={},request=httpx.Request('GET',url))
    from hermes_cli import auth_codex
    monkeypatch.setattr(auth_codex,'_codex_http_client',lambda **kwargs:Client())
    with profile_scope(a):
        args=argparse.Namespace(provider='openai-codex',auth_type='oauth',browser=False,priority=None,label=None)
        auth_commands.auth_add_command(args)
    assert seen==['Bearer '+current]
    monkeypatch.setattr(model_switch_providers,'_build_curated_lists',lambda *args,**kwargs:{'openai-codex':['gpt-6.2-sol']})
    monkeypatch.setattr(model_switch_providers,'_live_or_curated_ids',lambda slug,*args,**kwargs:['gpt-6.2-sol'] if slug=='openai-codex' else [])
    for home in (science_home,a,b,a):
        with profile_scope(home):
            assert provider_available('openai-codex')
            rows=model_switch_providers.list_authenticated_providers(
                current_provider='boltzmann_models',user_providers={},custom_providers=[],
                excluded_providers=[],for_picker=True,non_blocking_catalogs=True)
            codex_row=next((row for row in rows if row.get('slug')=='openai-codex'),None)
            assert codex_row is not None and 'gpt-6.2-sol' in codex_row['models']
    stores=[science_home/'auth.json',a/'auth.json',b/'auth.json']
    for path in stores:
        if path.exists():assert 'external-refresh-' not in path.read_text() and current not in path.read_text()
    wire=httpx.Client(transport=httpx.MockTransport(lambda request:httpx.Response(200,json={'id':'fixture'})))
    client=OpenAI(api_key='stale-fixture',http_client=wire)
    agent=SimpleNamespace(provider='openai-codex',api_mode='codex_responses',client=client,api_key='stale-fixture')
    try:
        before=(external/'auth.json').read_bytes()
        for home in (science_home,a,b,a):
            with profile_scope(home):
                assert resolve_runtime_provider(requested='openai-codex')['api_key']==current
                assert _resolve_codex_credential_and_base()[0]==current
        assert (external/'auth.json').read_bytes()==before
        current=write(2)
        with profile_scope(b):
            before_request(agent)
            assert client.api_key==agent.api_key==current
            assert _resolve_codex_credential_and_base()[0]==current
        write(3,'different-account')
        with profile_scope(a):
            with pytest.raises(auth.AuthError,match='another account'):resolve_runtime_provider(requested='openai-codex')
        assert client.api_key==current
    finally:client.close()
