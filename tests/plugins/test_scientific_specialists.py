"""Saved specialists retain instructions, profile scope and real child-tool restrictions."""
from dataclasses import replace
import json
from pathlib import Path
import httpx
import pytest
from plugins.boltzmann import auth,onboarding,model_client,model_context
from plugins.boltzmann.host import get_home,profile_scope,update_config
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.specialists import store,sources,runtime


def test_capability_parent_retains_exact_native_ancestry_without_granting_sibling_control(science_home):
    import weakref
    from tools.delegate_tool_registry import _is_descendant_of
    class Agent:
        enabled_toolsets=['file']
        disabled_toolsets=[]
    owner=Agent();sibling=Agent()
    proxy=runtime.CapabilityParent(owner,{'read_file'})
    child=Agent();child._delegate_parent_ref=weakref.ref(proxy)
    assert _is_descendant_of(child,owner)
    assert not _is_descendant_of(child,sibling)
    assert not hasattr(owner,'_delegate_parent_ref')


def test_saved_instructions_and_destination_review(science_home):
    path=science_home/'instructions.md';path.write_text('# Review\nReturn exactly an evidence table.\n')
    fields=sources.instruction_fields(str(path))
    item=store.save(store.Specialist(name='reviewer',tools=('read_file',),**fields))
    assert store.load('reviewer').instructions==path.read_text()
    target=science_home/'profiles/b';target.mkdir(parents=True)
    with profile_scope(target):
        assert not store.inventory()[0]
        copied=store.copy_to(item,target)
        assert not copied.enabled and copied.needs_review and not copied.sources
    assert store.load('reviewer').enabled
    changed=store.save(replace(item,output='A table'),expected_revision=item.revision)
    assert changed.revision!=item.revision
    with pytest.raises(ValueError):store.save(item,expected_revision=item.revision)


def test_real_child_reads_only_approved_input_and_delivers_raw_report(science_home,monkeypatch):
    from run_agent import AIAgent
    from hermes_cli.plugins import discover_plugins
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:True)
    update_config(lambda c:c.update(model={'provider':'boltzmann_models','default':'qwen'},
        compression={'enabled':False},auxiliary={'title':{'enabled':False}},delegation={'max_spawn_depth':1,'prefix_stagger_seconds':0}))
    onboarding.login(token='fixture-key')
    from plugins.boltzmann.profiles import install_selected_skills
    install_selected_skills(science_home,['biopython'])
    item=store.save(store.Specialist(name='reader',purpose='Read only the explicitly supplied input.',
        tools=('read_file',),skills=('biopython',),output='Return the exact input marker.'))
    discover_plugins(force=True)
    allowed=science_home/'input.txt';allowed.write_text('SCI_APPROVED_INPUT')
    other=science_home/'unrelated.txt';other.write_text('SHOULD_NOT_BE_READ')
    calls=[]
    def handler(request):
        body=json.loads(request.content);calls.append(body)
        if len(calls)==1:
            message={'role':'assistant','content':None,'tool_calls':[{'id':'fixture-read','type':'function',
                'function':{'name':'read_file','arguments':json.dumps({'path':str(allowed)})}}]};reason='tool_calls'
        else:message={'role':'assistant','content':'SCI_APPROVED_INPUT — original specialist report'};reason='stop'
        return httpx.Response(200,json={'id':'specialist-fixture','object':'chat.completion','created':1,'model':'qwen',
            'choices':[{'index':0,'message':message,'finish_reason':reason}],
            'usage':{'prompt_tokens':200,'completion_tokens':10,'total_tokens':210}})
    original=model_client.BoltzmannClient.__init__
    def initialize(self,**kwargs):
        kwargs['http_client']=httpx.Client(transport=httpx.MockTransport(handler));original(self,**kwargs)
    monkeypatch.setattr(model_client.BoltzmannClient,'__init__',initialize)
    monkeypatch.setattr(model_context,'model_limits',lambda model:model_context.ModelLimits(131072,4096,'controlled fixture'))
    parent=AIAgent(provider='boltzmann_models',model='qwen',api_key='fixture-key',base_url='http://100.87.197.84:8010/v1',
        enabled_toolsets=['file','terminal'],skip_memory=True,skip_context_files=True,skip_background_review=True,
        quiet_mode=True,max_iterations=3,platform='cli',max_tokens=256)
    try:
        parent._current_turn_id='fixture-owner-turn'
        result=json.loads(runtime.run('reader','Read '+str(allowed),parent_agent=parent))
        assert 'SCI_APPROVED_INPUT' in json.dumps(result),result
        rows=list(runtime._children.values());row=next(r for r in rows if r.get('specialist')=='reader')
        assert result['run_id']==row['run_id'] and result['session_id']==row['session_id']
        assert result['origin_turn_id']=='fixture-owner-turn'
        assert runtime.guard('terminal',{'command':'echo forbidden'},session_id=row['session_id'])['action']=='block'
        assert runtime.guard('read_file',{'path':str(other)},session_id=row['session_id'])['action']=='block'
        runtime._children.clear()  # A fresh process must enforce the saved grant too.
        assert runtime.guard('terminal',{'command':'echo forbidden'},session_id=row['session_id'])['action']=='block'
        assert runtime.guard('read_file',{'path':str(allowed)},session_id=row['session_id']) is None
        with profile_scope(science_home/'profiles/other'):
            assert runtime.guard('terminal',{},session_id=row['session_id']) is None
        assert runtime.exact_report('rewritten',session_id=parent.session_id,turn_id='fixture-owner-turn')=='SCI_APPROVED_INPUT — original specialist report'
        assert len(calls)==2 and 'SCI_APPROVED_INPUT' in json.dumps(calls[1]['messages'])
        assert 'Biopython' in json.dumps(calls[0]['messages'])
        exposed={tool['function']['name'] for tool in calls[0].get('tools',[])}
        assert 'terminal' not in exposed
        assert list((science_home/'subagent-runs').glob('*.json'))
    finally:parent.close()
