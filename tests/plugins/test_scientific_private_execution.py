"""Private specialist grants use native child execution and owning model credentials."""
from dataclasses import replace
import json
from pathlib import Path
import httpx,pytest
from plugins.boltzmann import auth,onboarding,model_client,model_context
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope,update_config
from plugins.boltzmann.specialists import store,runtime,extensions


def test_private_child_uses_own_skill_and_owner_model_without_copying_key(science_home,monkeypatch):
    from run_agent import AIAgent
    from hermes_cli.plugins import discover_plugins
    from science_layer.specialist_private_setup import prepare_home
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:True)
    update_config(lambda c:c.update(model={'provider':'boltzmann_models','default':'qwen'},compression={'enabled':False},
        auxiliary={'title':{'enabled':False}},delegation={'max_spawn_depth':1,'prefix_stagger_seconds':0}))
    onboarding.login(token='fixture-owner-key')
    item,private=prepare_home(store.Specialist('private-reader','Review inline data.',tools=()))
    skill=private/'skills/private-review';skill.mkdir(parents=True)
    (skill/'SKILL.md').write_text('---\nname: private-review\ndescription: Private review instructions\n---\nReturn PRIVATE_INSTRUCTIONS_VERIFIED from the supplied inline data.')
    item=replace(item,skills=('private-review',),private_skills=('private-review',),extension_revision=extensions.fingerprint(private))
    item=store.save(item)
    discover_plugins(force=True)
    calls=[]
    def response(request):
        body=json.loads(request.content);calls.append(body)
        assert request.headers['Authorization']=='Bearer fixture-owner-key'
        assert 'PRIVATE_INSTRUCTIONS_VERIFIED' in json.dumps(body['messages'])
        return httpx.Response(200,json={'id':'private-fixture','object':'chat.completion','created':1,'model':'qwen',
            'choices':[{'index':0,'message':{'role':'assistant','content':'PRIVATE_INSTRUCTIONS_VERIFIED: evidence reviewed.'},'finish_reason':'stop'}],
            'usage':{'prompt_tokens':200,'completion_tokens':10,'total_tokens':210}})
    original=model_client.BoltzmannClient.__init__
    def initialize(self,**kwargs):
        kwargs['http_client']=httpx.Client(transport=httpx.MockTransport(response));original(self,**kwargs)
    monkeypatch.setattr(model_client.BoltzmannClient,'__init__',initialize)
    monkeypatch.setattr(model_context,'model_limits',lambda model:model_context.ModelLimits(131072,4096,'fixture'))
    parent=AIAgent(provider='boltzmann_models',model='qwen',api_key='fixture-owner-key',base_url='http://100.87.197.84:8010/v1',
        enabled_toolsets=['file','skills','terminal'],skip_memory=True,skip_context_files=True,skip_background_review=True,
        quiet_mode=True,max_iterations=3,platform='cli',max_tokens=256)
    try:
        result=json.loads(runtime.run(item.name,'Review inline data: 2, 4, 6.',parent_agent=parent))
        assert 'PRIVATE_INSTRUCTIONS_VERIFIED' in json.dumps(result),result
        assert calls and not (private/'.env').exists()
        assert list((science_home/'subagent-runs').glob('*.json'))
        assert not list((private/'subagent-runs').glob('*.json'))
        row=next(row for row in runtime._children.values() if row.get('specialist')==item.name)
        with profile_scope(private):
            assert runtime.guard('terminal',{'command':'echo denied'},session_id=row['session_id'])['action']=='block'
            runtime._children.clear()
            assert runtime.guard('terminal',{},session_id=row['session_id'])['action']=='block'
        assert auth.available()
        (skill/'SKILL.md').write_text('Changed after review.')
        with pytest.raises(PermissionError,match='Private capabilities changed'):
            runtime.run(item.name,'Review again',parent_agent=parent)
    finally:parent.close()
