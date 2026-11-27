"""Real native nested children preserve separate grants, immutable inputs and original delivery."""
from dataclasses import replace
import json
from types import SimpleNamespace
import httpx
import pytest
from plugins.boltzmann import auth,onboarding,model_client,model_context
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope,update_config
from plugins.boltzmann.specialists import runtime,store,grants
from plugins.boltzmann.specialists.assignment import prepare,current_assignment
from plugins.boltzmann.specialists.policy import SpecialistPolicy,specialist_scope


def test_native_root_child_handoff_has_own_grants_and_owner_route_across_a_b_a(science_home,monkeypatch):
    from run_agent import AIAgent
    from hermes_cli.plugins import discover_plugins
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:True)
    monkeypatch.setattr(model_context,'model_limits',lambda model:model_context.ModelLimits(131072,4096,'fixture'))
    original=model_client.BoltzmannClient.__init__
    seen=[]
    def initialize(self,**kwargs):
        kwargs['http_client']=httpx.Client(transport=httpx.MockTransport(respond))
        original(self,**kwargs)
    monkeypatch.setattr(model_client.BoltzmannClient,'__init__',initialize)
    expected={}
    def respond(request):
        body=json.loads(request.content);seen.append(body)
        assert request.headers['Authorization']=='Bearer '+expected['key']
        names={tool['function']['name'] for tool in body.get('tools',[])}
        user=next(row['content'] for row in reversed(body['messages']) if row['role']=='user')
        leaf='WORKER_TASK_ID' in user
        prior=[row for row in body['messages'] if row['role']=='tool']
        if leaf:
            assert 'terminal' not in names and 'execute_code' not in names
            if prior:
                assert expected['marker'] in json.dumps(prior)
                message={'role':'assistant','content':'WORKER_REPORT '+expected['marker']};finish='stop'
            else:
                arguments={'path':str(expected['path'])};name='read_file'
        elif prior:
            assert 'WORKER_REPORT '+expected['marker'] in json.dumps(prior)
            message={'role':'assistant','content':'LEAD_FINAL '+expected['marker']};finish='stop'
        else:
            assert 'terminal' not in names
            name='sci_specialist_run'
            arguments={'specialist':'worker','task':'WORKER_TASK_ID Read exactly '+str(expected['path']),
                       'artifacts':[str(expected['path'])],'delivery':'intermediate'}
        if not (leaf and prior or not leaf and prior):
            if name not in names:
                arguments={'name':name,'arguments':arguments};name='tool_call'
            message={'role':'assistant','tool_calls':[{'id':'fixture-'+str(len(seen)),'type':'function',
                'function':{'name':name,'arguments':json.dumps(arguments)}}]};finish='tool_calls'
        return httpx.Response(200,json={'id':'fixture-'+str(len(seen)),'object':'chat.completion','created':1,
            'model':'qwen','choices':[{'index':0,'message':message,'finish_reason':finish}],
            'usage':{'prompt_tokens':200,'completion_tokens':20,'total_tokens':220}})
    homes={name:science_home/name for name in ('a','b')}
    for label in ('a','b','a'):
        home=homes[label];home.mkdir(exist_ok=True)
        with profile_scope(home):
            update_config(lambda cfg:cfg.update(model={'provider':'boltzmann_models','default':'qwen'},
                compression={'enabled':False},auxiliary={'title_generation':{'model_upgrade_enabled':False}},
                delegation={'orchestrator_enabled':True,'max_spawn_depth':3,'prefix_stagger_seconds':0},
                platform_toolsets={'cli':['file','science_specialists']}))
            onboarding.login(token='fixture-owner-'+label)
            if not store.inventory()[0]:
                store.save(store.Specialist('worker','Read the supplied file.',tools=('read_file',),timeout_seconds=0))
                store.save(store.Specialist('lead','Coordinate one worker.',tools=('sci_specialist_run',),
                    children=('worker',),timeout_seconds=0,max_iterations=6))
            path=home/'input.txt';path.write_text('PROFILE_'+label.upper())
            expected.update(key='fixture-owner-'+label,marker=path.read_text(),path=path)
            discover_plugins(force=True)
            parent=AIAgent(provider='boltzmann_models',model='qwen',api_key=expected['key'],
                enabled_toolsets=['file','science_specialists'],skip_memory=True,skip_context_files=True,
                skip_background_review=True,quiet_mode=True,max_iterations=6,platform='cli',max_tokens=512)
            try:
                parent._current_turn_id='fixture-owner-turn'
                value=json.loads(runtime.run('lead','LEAD_TASK_ID use '+str(path),
                    assignment={'inputs':[str(path)]},parent_agent=parent))
                assert 'LEAD_FINAL '+expected['marker'] in json.dumps(value),value
                assert runtime.exact_report('parent rewrite',session_id=parent.session_id,turn_id='fixture-owner-turn')=='LEAD_FINAL '+expected['marker']
                from plugins.boltzmann.specialists.runs import history
                rows=history()
                lead=next(row for row in rows if row['specialist']=='lead')
                worker=next(row for row in rows if row['specialist']=='worker')
                assert lead['assignment_id']==worker['assignment_id']
                restored=grants.restore(worker['session_id'])['_policy']
                assert restored.tools==frozenset({'read_file'}) and restored.deadline==float('inf')
                assert restored.assignment.id==lead['assignment_id']
                assert runtime.guard('terminal',{},session_id=worker['session_id'])['action']=='block'
            finally:parent.close()
    assert not list((science_home/'subagent-runs').glob('*.json'))


def test_resumed_scientific_dispatch_restores_frozen_assignment_without_leaking_to_sibling(science_home,monkeypatch):
    from hermes_cli.plugins import discover_plugins,get_plugin_manager
    from tools.registry import registry
    a=science_home/'a';b=science_home/'b'
    for home in (a,b):home.mkdir()
    with profile_scope(a):
        update_config(lambda cfg:cfg.update(plugins={'enabled':['boltzmann']}))
        parent=SimpleNamespace(_sci_specialist_user_request='Keep charge zero.',_sci_specialist_snapshot={})
        prepare(parent,[{'specialist':'worker'}],{'tool_arguments':{'boltzmann_submit':{'job_name':'Single_Point_Energy',
            'experiment_data':{'charge':0}}},'max_submissions':{'Single_Point_Energy':1}})
        policy=SpecialistPolicy('worker',str(a),'fixture',frozenset({'boltzmann_submit'}),frozenset(),frozenset(),
            ('worker',),float('inf'),assignment=parent._sci_specialist_assignment)
        grants.save('fixture-child',{'run_id':'fixture-run','_policy':policy})
    runtime._children.clear()
    for home in (a,b,a):
        with profile_scope(home),runtime.execution_scope('fixture-child'):
            assert (current_assignment() is not None)==(home==a)
    # Exercise the registered scientific adapter without a live child ContextVar.
    with profile_scope(a):
        from plugins.boltzmann import tools
        monkeypatch.setattr(tools,'require_authorized',lambda:None)
        monkeypatch.setattr(tools,'submit_request',lambda *args,**kw:pytest.fail('A conflicting frozen argument reached submission.'))
        discover_plugins(force=True)
        result=json.loads(registry.dispatch('boltzmann_submit',{'job_name':'Single_Point_Energy',
            'experiment_data':{'charge':1},'experiment_name':'fixture'},
            scope=get_plugin_manager().scope_key,session_id='fixture-child'))
        assert result.get('status')=='not_started' and 'frozen assignment' in result['error'],result
        assert current_assignment() is None
