"""Named specialists use Hermes delegation with per-child execution grants."""
from dataclasses import asdict,replace
import hashlib,json,re,threading,time,uuid
from pathlib import Path
from ..host import get_home,home_key,atomic_json_write,mkdir_private
from . import store,grants
from .inputs import approved_paths,check_read
from .policy import SpecialistPolicy,current_policy,specialist_scope
from .sources import instruction_fields,reference_context
from .results import assess_entry

BLOCKED=frozenset({"clarify","memory","send_message","cronjob_manage","skill_manage","manage_connections"})
EXECUTION_TOOLS=frozenset({"terminal","execute_code"})

_pending={};_children={};_reports={};_lock=threading.RLock()
_TAG=re.compile(r'^\[SCI specialist ([a-f0-9]{32})\]')


def available():
    items,errors=store.inventory()
    return any(item.enabled and not item.needs_review for item in items.values())


def prompt(info):
    from .snapshots import capture
    items=capture(info['session_id'])
    owner=current_policy()
    selected=[f'{item.name}: {item.purpose[:200]}' for item in items.values()
              if not owner or item.name in owner.children]
    return ('Saved SCI specialists: '+ '; '.join(selected)+'. Use sci_specialist_run for a named specialist. Match relevant assignments when appropriate. Never claim delegation without calling it. Definitions/permissions are checked again at execution.') if selected else ''


class CapabilityParent:
    def __init__(self,parent,allowed,private_toolsets=()):
        import weakref
        from tools.registry import registry
        from toolsets import TOOLSETS
        object.__setattr__(self,'_parent',parent)
        # Native stop/steer follows exact live ancestry, not the durable roster
        # fallback. Keep the permission proxy in that chain without rewriting
        # the real parent's own ancestry or weakening session ownership checks.
        object.__setattr__(self,'_delegate_parent_ref',weakref.ref(parent))
        object.__setattr__(self,'enabled_toolsets',list(getattr(parent,'enabled_toolsets',[]) or [])+list(private_toolsets))
        denied=[]
        for name in set(registry.get_all_tool_names())-set(allowed):
            key='sci-deny-'+hashlib.sha256(name.encode()).hexdigest()[:16]
            TOOLSETS[key]={'tools':[name],'includes':[],'description':'Specialist execution restriction'}
            denied.append(key)
        object.__setattr__(self,'disabled_toolsets',list(getattr(parent,'disabled_toolsets',[]) or [])+denied)
    def __getattr__(self,name):return getattr(self._parent,name)
    def __setattr__(self,name,value):setattr(self._parent,name,value)


def _receipt(row):
    from ..host import profile_scope
    policy=row.get('_policy')
    with profile_scope(policy.home if policy else get_home()):
        root=get_home()/'subagent-runs';mkdir_private(root)
        atomic_json_write(root/(row['run_id']+'.json'),{k:v for k,v in row.items() if not k.startswith('_')},mode=0o600,fsync_dir=True)


def child_started(parent_session_id='',child_session_id='',child_goal='',child_subagent_id='',**kwargs):
    match=_TAG.match(child_goal)
    if not match:return
    with _lock:
        plan=_pending.get(match[1])
        if not plan or home_key() not in {plan['home'],plan['policy'].execution_home}:
            _children[(home_key(),child_session_id)]={'error':'Unreviewed specialist run; execution stopped.'}
            return
        row={'run_id':child_subagent_id,'specialist':plan['item'].name,'session_id':child_session_id,
            'parent_session_id':parent_session_id,'revision':plan['item'].revision,'status':'running',
            'started_at':time.time(),'_policy':plan['policy']}
        _children[(home_key(),child_session_id)]=row
        plan['row']=row
    try:
        grants.save(child_session_id,row)
        _receipt(row)
    except (OSError,ValueError):row['error']='Could not persist run ownership; execution stopped.'


def guard(tool_name,args=None,session_id='',**kwargs):
    with _lock:row=_children.get((home_key(),session_id))
    if row is None and session_id:
        try:row=grants.restore(session_id)
        except (OSError,ValueError,KeyError,TypeError,PermissionError):
            return {'action':'block','message':'Specialist execution grant could not be read; no tool ran.'}
        if row is not None:
            with _lock:_children[(home_key(),session_id)]=row
    if row is None:return None
    if row.get('error'):return {'action':'block','message':row['error']}
    policy=row['_policy'];params=args or kwargs.get('tool_args') or {}
    try:current=store.load(policy.name,home=policy.home)
    except (OSError,ValueError):
        return {'action':'block','message':'Specialist definition is unavailable; execution stopped.'}
    reason=None
    if not current.enabled or current.needs_review or current.revision!=policy.revision:
        reason='Specialist permissions changed; start a reviewed new assignment.'
    elif time.monotonic()>policy.deadline:reason='Specialist execution deadline reached.'
    elif tool_name not in policy.tools and tool_name not in {'tool_search','tool_describe','tool_call'}:
        reason=f'Tool {tool_name} is not approved for this specialist.'
    elif tool_name=='skill_view' and params.get('name') not in policy.skills:
        reason='This skill is not approved for this specialist.'
    elif tool_name=='skill_view' and params.get('name')=='boltzmann:tools' and params.get('file_path','').startswith('references/modules/'):
        allowed=current.skill_files
        if params.get('name')+'#'+params['file_path'] not in allowed:
            reason='This skill module is not approved for this specialist.'
    elif tool_name.startswith('boltzmann_') and params.get('job_name') and 'boltzmann:tools' in policy.skills:
        from ..contracts import ContractStore
        module=ContractStore().tool(params['job_name']).get('module_id')
        if 'boltzmann:tools#references/modules/'+str(module)+'.md' not in current.skill_files:
            reason='This scientific module is not approved for the specialist.'
    else:reason=check_read(policy,tool_name,params)
    return {'action':'block','message':reason} if reason else None


def run(specialist,task,*,parent_agent=None,**kwargs):
    if parent_agent is None:return json.dumps({'error':'A live parent conversation is required.'})
    from ..host import read_config
    if read_config().get('plugins',{}).get('isolation')=='host':
        return json.dumps({'error':'This prototype specialist adapter requires in-process plugin hooks; no child started.'})
    from .snapshots import capture
    from .extensions import extension_home,fingerprint,private_definitions
    from ..host import profile_scope
    owner=current_policy()
    owning_home=owner.home if owner else home_key()
    with profile_scope(owning_home):
        snapshot=getattr(parent_agent,'_sci_specialist_snapshot',None)
        if snapshot is None:
            snapshot=capture(parent_agent.session_id,existing_prompt=bool(getattr(parent_agent,'_cached_system_prompt',None)))
        item=snapshot.get(specialist)
        if item is None:raise PermissionError('This specialist is not enabled in this conversation. Review it and start /new.')
        current=store.load(specialist)
        if not current.enabled or current.needs_review or current.revision!=item.revision:
            raise PermissionError('Specialist permissions changed. Review it and start /new.')
        if item.package_info and item.package_info.get('state')!='ready':
            raise PermissionError('Specialist package setup is incomplete. Finish its declared requirements first.')
        if set(item.tools)&BLOCKED:raise PermissionError('Specialist contains authoring or configuration tools that cannot be delegated.')
        if owner and (specialist not in owner.children or specialist in owner.ancestry):
            raise PermissionError('This named child is not approved, or would create a delegation cycle.')
        allowed=set(item.tools)
        if item.skills:allowed|={'skill_view','skills_list'}
        if item.children:allowed.add('sci_specialist_run')
        from model_tools import _select_tool_names
        cfg=read_config()
        from tools.registry import registry
        live=_select_tool_names(cfg.get('platform_toolsets',{}).get('cli',getattr(parent_agent,'enabled_toolsets',None)),getattr(parent_agent,'disabled_toolsets',None),quiet_mode=True)
        # Parent permission revocations always beat the saved maximum grant.
        parent_names=_select_tool_names(getattr(parent_agent,'enabled_toolsets',None),getattr(parent_agent,'disabled_toolsets',None),quiet_mode=True)
        ready=set(live)&set(parent_names)
        execution_home='';private_sets=()
        if item.extension_id:
            if owner:raise PermissionError('Private capabilities require a direct assignment from the owning profile.')
            private=extension_home(item)
            if not item.extension_revision or fingerprint(private)!=item.extension_revision:
                raise PermissionError('Private capabilities changed. Review this specialist and start /new.')
            defs=private_definitions(item)
            names={t['function']['name'] for t in defs}
            ready=(ready-set(item.private_tools))|(set(item.private_tools)&names)
            if item.private_skills:ready|={'skill_view','skills_list'}
            execution_home=str(private.resolve())
            from hermes_cli.config import read_user_config_raw
            private_sets=tuple(read_user_config_raw(private/'config.yaml').get('platform_toolsets',{}).get('cli',[]))
        missing=allowed-ready
        allowed-=missing
        if owner and (not allowed<=owner.tools or not set(item.skills)<=owner.skills):
            raise PermissionError('Child permissions exceed the owning specialist grant.')
        from .sources import READ_TOOLS
        paths=approved_paths(item,task) if not allowed-(READ_TOOLS|{'skill_view','skills_list','sci_specialist_run'}) else None
        if paths==():allowed-=READ_TOOLS
        deadline=min(time.monotonic()+item.timeout_seconds,owner.deadline) if owner else time.monotonic()+item.timeout_seconds
        policy=SpecialistPolicy(name=item.name,home=owning_home,revision=item.revision,tools=frozenset(allowed),
            skills=frozenset(item.skills),children=frozenset(item.children),ancestry=(*owner.ancestry,item.name) if owner else (item.name,),
            deadline=deadline,read_paths=paths,unavailable_tools=frozenset(missing),execution_home=execution_home,
            private_tools=frozenset(item.private_tools),private_skills=frozenset(item.private_skills),private_toolsets=private_sets)
    token=uuid.uuid4().hex
    plan={'home':owning_home,'item':item,'policy':policy,'row':None}
    with _lock:_pending[token]=plan
    from .skills import instructions
    context='Unavailable selected tools: '+', '.join(sorted(policy.unavailable_tools))+'. Report a blocker only if this assignment needs them. Do not substitute another provider.\nPurpose: '+item.purpose+'\nInstructions: '+item.instructions+'\nExpected output: '+item.output+'\n'+reference_context(item)+'\n'+instructions(item)
    try:
        from tools.delegate_tool import delegate_task
        from agent.delegation_factory import child_factory
        from .execution import factory
        with child_factory(factory(policy,snapshot,item.max_iterations)):
            response=delegate_task(goal=f'[SCI specialist {token}] {task}',context=context,
                max_iterations=item.max_iterations,background=False,parent_agent=CapabilityParent(parent_agent,policy.tools,policy.private_toolsets))
        result=json.loads(response)
        entries=result.get('results',[])
        if not entries and result.get('summary'):entries=[result]
        for entry in entries:assess_entry(entry)
        row=plan.get('row')
        if row is not None:
            row.update(status=entries[0].get('status','unknown') if entries else 'unknown',finished_at=time.time(),
                result=result,model=str(getattr(parent_agent,'model','')),provider=str(getattr(parent_agent,'provider','')))
            _receipt(row)
        text='\n\n'.join(str(e.get('summary','')) for e in entries if e.get('summary'))
        if text:
            with _lock:_reports.setdefault((home_key(),getattr(parent_agent,'session_id','')),[]).append((row.get('started_at',0) if row else 0,text))
        return json.dumps(result)
    finally:
        with _lock:_pending.pop(token,None)


def exact_report(response_text,session_id='',**kwargs):
    with _lock:reports=_reports.pop((home_key(),session_id),[])
    return '\n\n'.join(text for _,text in sorted(reports)) if reports else None


def inventory_command(raw_args='',**kwargs):
    items,errors=store.inventory()
    return '\n'.join(f'{name}: {item.purpose[:120]}'+(' [review required]' if item.needs_review else '') for name,item in items.items())+'\n'+'\n'.join(errors)


def create_command(raw_args='',**kwargs):
    name=raw_args.strip() or input('Specialist name: ').strip()
    purpose=input('Purpose or Markdown instruction path: ').strip()
    fields=instruction_fields(purpose)
    tools=tuple(x.strip() for x in input('Allowed tool names (comma separated): ').split(',') if x.strip())
    skills=tuple(x.strip() for x in input('Selected skill names (comma separated): ').split(',') if x.strip())
    output=input('Expected output: ').strip() or 'A concise report with evidence and limitations.'
    print(f'{name}: {fields["purpose"]}; tools={tools}; skills={skills}; output={output}')
    if input('Save specialist? [y/N]: ').lower()!='y':return 'Creation cancelled.'
    store.save(store.Specialist(name=name,tools=tools,skills=skills,output=output,**fields))
    return 'Specialist saved. Start /new to load its frozen instructions and tool availability.'


def register(ctx):
    ctx.register_command('create_subagent',create_command,description='Create a saved SCI specialist')
    ctx.register_command('subagents',inventory_command,description='List this profile’s saved specialists')
    ctx.register_system_prompt_section('sci.specialists',prompt,max_chars=4000)
    ctx.register_hook('subagent_start',child_started)
    ctx.register_hook('pre_tool_call',guard)
    ctx.register_hook('transform_llm_output',exact_report,hold_stream=available())
    ctx.register_tool(name='sci_specialist_run',toolset='science_specialists',check_fn=available,
        schema={'name':'sci_specialist_run','description':'Run a reviewed, named scientific specialist through Hermes delegation. Return its original report.',
            'parameters':{'type':'object','properties':{'specialist':{'type':'string'},'task':{'type':'string'}},'required':['specialist','task']}},
        handler=lambda args,**kw:run(**args,**kw))
