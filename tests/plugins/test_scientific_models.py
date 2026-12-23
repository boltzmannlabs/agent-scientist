"""Gateway model transport and metadata use owning authorization; no deduction calls."""
import json
import httpx
import pytest
from plugins.boltzmann import auth,onboarding
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope
from plugins.boltzmann.model_client import BoltzmannClient
from plugins.boltzmann.model_gateway import account_usage,endpoint


def test_model_response_account_and_transport_scoping(science_home,monkeypatch):
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:True)
    onboarding.login(token='fixture-key')
    from hermes_cli.runtime_provider import resolve_runtime_provider
    runtime=resolve_runtime_provider(requested='boltzmann_models')
    assert runtime['api_key']=='fixture-key' and runtime['provider']=='boltzmann_models'
    seen=[]
    def handle(request):
        body=json.loads(request.content);seen.append((request,body))
        return httpx.Response(200,json={'id':'fixture-response','object':'chat.completion','created':1,'model':body['model'],
            'choices':[{'index':0,'message':{'role':'assistant','content':'Scientific fixture response'},'finish_reason':'stop'}],
            'usage':{'prompt_tokens':214,'completion_tokens':115,'total_tokens':329,'prompt_tokens_details':{'cached_tokens':0}},
            'billing':{'managed_by':'boltzmann_gateway','input_credits':'0.02','output_credits':'0.05','total_credits':'0.07'},
            'account':{'email':'scientist@example.test','credits':100.93,'freezedCredits':5}})
    client=BoltzmannClient(http_client=httpx.Client(transport=httpx.MockTransport(handle)))
    for model in ('qwen','discoveryrsi','glm','codex'):
        response=client.chat.completions.create(model=model,messages=[{'role':'user','content':'fixture'}],stream=False,reasoning_effort='high')
        assert response.choices[0].message.content=='Scientific fixture response'
        snapshot=account_usage();assert 'scientist@example.test' in '\n'.join(snapshot.details)
        assert '0.07' in '\n'.join(snapshot.after_turn_lines)
        request,body=seen[-1]
        assert request.headers['Authorization']=='Bearer fixture-key'
        assert body['model']==model and body['stream'] is False
        if model=='discoveryrsi':assert body['reasoning_effort']=='high'
        else:assert 'reasoning_effort' not in body
    assert len(seen)==4 and all(str(r.url).endswith('/chat/completions') for r,_ in seen)
    other=science_home/'profiles/b';other.mkdir(parents=True)
    with profile_scope(other):
        with pytest.raises(PermissionError):client.chat.completions.create(model='qwen',messages=[])
        assert account_usage() is None
    (science_home/'.env').unlink()
    with pytest.raises(PermissionError):client.chat.completions.create(model='qwen',messages=[])
    assert len(seen)==4


def test_real_agent_turns_preserve_cached_prefix(science_home,monkeypatch):
    from plugins.boltzmann import model_client,model_context
    from plugins.boltzmann.host import update_config
    from run_agent import AIAgent
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:True)
    update_config(lambda c:c.update(model={'provider':'boltzmann_models','default':'qwen'},
        compression={'enabled':False},auxiliary={'title':{'enabled':False}}))
    onboarding.login(token='fixture-key')
    monkeypatch.setattr(model_context,'model_limits',lambda model:model_context.ModelLimits(131072,4096,'controlled fixture'))
    requests=[]
    old_footer = (
        'Token usage: input 9,416 · output 94 · total 9,510\n'
        'Input credits: 0.05 · Output credits: 0.02 · Total credits: 0.07 Available Credits: 6,266.90\n'
        'Type /usage to view detailed token usage, credits, and account information.'
    )
    def handle(request):
        body=json.loads(request.content);requests.append(body)
        answer = 'Verified prototype response'
        if len(requests) == 2:
            answer += '\n\n' + old_footer
        return httpx.Response(200,json={'id':'fixture-'+str(len(requests)),'object':'chat.completion','created':1,'model':body['model'],
            'choices':[{'index':0,'message':{'role':'assistant','content':answer},'finish_reason':'stop'}],
            'usage':{'prompt_tokens':100,'completion_tokens':5,'total_tokens':105},
            'billing':{'managed_by':'boltzmann_gateway','input_credits':'0.01','output_credits':'0.00','total_credits':'0.01'},
            'account':{'email':'scientist@example.test','credits':99.99,'freezedCredits':0}})
    original=model_client.BoltzmannClient.__init__
    def init(self,**kwargs):
        kwargs['http_client']=httpx.Client(transport=httpx.MockTransport(handle))
        original(self,**kwargs)
    monkeypatch.setattr(model_client.BoltzmannClient,'__init__',init)
    agent=AIAgent(model='qwen',provider='boltzmann_models',api_key='fixture-key',base_url=endpoint(),
        max_iterations=2,enabled_toolsets=[],skip_context_files=True,skip_memory=True,
        skip_background_review=True,quiet_mode=True,platform='cli',max_tokens=256)
    try:
        first=agent.run_conversation('Hello prototype')
        assert 'Verified prototype response' in str(first)
        assert 'Token usage:' in str(first)
        history=first['messages']
        second=agent.run_conversation('Continue prototype',conversation_history=history)
        final = second['final_response']
        assert second['pre_transform_response'] == 'Verified prototype response'
        assert final.count('Token usage:') == 1
        assert 'input 100 · output 5 · total 105' in final
        assert '9,416' not in final
        assert len(requests)==2
        first_messages=requests[0]['messages'];next_messages=requests[1]['messages']
        assert next_messages[:len(first_messages)]==first_messages
        assert account_usage() is not None
    finally:agent.close()


def test_async_auxiliary_retains_authorization_and_gateway_account(science_home,monkeypatch):
    import asyncio
    from agent.auxiliary_client import _to_async_client
    from plugins.boltzmann.model_client import AsyncBoltzmannClient
    from plugins.boltzmann.model_response import USAGE_HINT
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:True)
    onboarding.login(token='fixture-key')
    seen=[]
    def handle(request):
        body=json.loads(request.content);seen.append(body)
        assert request.headers['authorization']=='Bearer fixture-key'
        return httpx.Response(200,json={'id':'auxiliary-fixture','object':'chat.completion','created':1,'model':body['model'],
            'choices':[{'index':0,'message':{'role':'assistant','content':(
                'Controlled compacted context\n\n'
                'Token usage: input 1 · output 2 · total 3\n'
                'Input credits: 0.01 · Output credits: 0.02 · Total credits: 0.03 Available Credits: 10.00\n'
                + USAGE_HINT)},'finish_reason':'stop'}],
            'usage':{'prompt_tokens':50,'completion_tokens':4,'total_tokens':54},
            'billing':{'input_credits':'0.01','output_credits':'0.02','total_credits':'0.03'},
            'account':{'email':'auxiliary@example.test','credits':9.97,'freezedCredits':0}})
    client,model=_to_async_client(BoltzmannClient(),'qwen')
    assert isinstance(client,AsyncBoltzmannClient)
    async def check():
        await client._sdk.close()
        from openai import AsyncOpenAI
        client._sdk=AsyncOpenAI(api_key='unused',base_url=endpoint(),
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)))
        try:
            stream=await client.chat.completions.create(model=model,messages=[{'role':'user','content':'Summarize context'}],stream=True,reasoning_effort='high')
            pieces=[chunk.choices[0].delta.content or '' async for chunk in stream if chunk.choices]
            assert ''.join(pieces) == 'Controlled compacted context'
            assert seen[0]['stream'] is False and 'reasoning_effort' not in seen[0]
            assert 'auxiliary@example.test' in '\n'.join(account_usage().details)
            (science_home/'.env').unlink()
            with pytest.raises(PermissionError):
                await client.chat.completions.create(model=model,messages=[])
            assert len(seen)==1
        finally:await client.close()
    asyncio.run(check())


def test_boltzmann_model_cache_ttl_is_3_minutes_and_fetch_models_forces_live_refresh(science_home,monkeypatch):
    import time
    from hermes_cli import models as cli_models
    from plugins.boltzmann import model_gateway
    from providers import get_provider_profile

    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:True)
    onboarding.login(token='fixture-key')

    profile = get_provider_profile('boltzmann_models')
    assert getattr(profile, 'model_cache_ttl', None) == 180
    assert model_gateway.MODEL_CACHE_TTL_SECONDS == 180

    # 1. BoltzmannModels.fetch_models() always passes force_refresh=True so it never
    #    returns a stale inner cache entry to cached_provider_model_ids().
    calls = []
    monkeypatch.setattr(
        model_gateway,
        'catalog_models',
        lambda *, force_refresh=False, timeout=8.0: calls.append(force_refresh) or ['inkling', 'lifesciences-mini'],
    )
    assert profile.fetch_models() == ['inkling', 'lifesciences-mini']
    assert calls == [True]

    # 2. cached_provider_model_ids honors model_cache_ttl=180 (60s old = fresh, 185s old = stale).
    fp = cli_models._credential_fingerprint('boltzmann_models')
    now = time.time()
    swr = []
    monkeypatch.setattr(cli_models, '_spawn_swr_refresh', lambda slug, *a, **kw: swr.append(slug))

    cli_models._store_cache_entry('boltzmann_models', {'fp': fp, 'at': now - 60, 'models': ['inkling']})
    assert cli_models.cached_provider_model_ids('boltzmann_models') == ['inkling']
    assert swr == []

    cli_models._store_cache_entry('boltzmann_models', {'fp': fp, 'at': now - 185, 'models': ['inkling']})
    assert cli_models.cached_provider_model_ids('boltzmann_models') == ['inkling']
    assert swr == ['boltzmann_models']
