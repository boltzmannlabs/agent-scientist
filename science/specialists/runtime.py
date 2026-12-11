"""Named specialists use Hermes delegation with per-child execution grants."""
from dataclasses import asdict,replace
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib,json,logging,re,threading,time,uuid
from collections import OrderedDict
from pathlib import Path
from ..host import get_home,home_key,atomic_json_write,mkdir_private
from . import store,grants
from .inputs import approved_paths,check_read
from .policy import SpecialistPolicy,current_policy,specialist_scope
from .sources import instruction_fields,reference_context
from .results import assess_entry

BLOCKED=frozenset({"clarify","memory","send_message","cronjob_manage","skill_manage","manage_connections"})
EXECUTION_TOOLS=frozenset({"terminal","execute_code"})
# Handing work to approved children is granted with the children themselves, never as a picked tool.
DISPATCH_TOOL='sci_specialist_run'

_pending={};_children={};_reports={};_requests=OrderedDict();_lock=threading.RLock()
logger=logging.getLogger(__name__)
_TAG=re.compile(r'^\[SCI specialist ([a-f0-9]{32})\]')
_request_scope=ContextVar('sci_specialist_request',default=None)



def capture_request(session_id='',turn_id='',user_message='',**kwargs):
    if not session_id:return
    owner=current_policy()
    if owner is None:
        _request_scope.set((home_key(),session_id,turn_id,user_message))
        with _lock:
            key=(home_key(),session_id)
            _requests[key]=(turn_id,user_message)
            _requests.move_to_end(key)
            for report in list(_reports):
                if report[:2]==key and report[2]!=turn_id:_reports.pop(report)
            while len(_requests)>256:
                expired,_=_requests.popitem(last=False)
                for report in list(_reports):
                    if report[:2]==expired:_reports.pop(report)
    return _reminder(session_id, bool(kwargs.get('is_first_turn')), owner)


def _workflow_names(workers, bound):
    """One line naming the workflow's workers, with words that agree with their number.
    For example: "route-proposer is a worker of the retrosynthesis_specialists workflow"."""
    names=', '.join(workers);plugins=', '.join(sorted({bound[name] for name in workers}));one=len(workers)==1
    return (names+(' is a worker' if one else ' are workers')+' of the '+plugins+' workflow',
            'its' if one else 'their','it' if one else 'them')


def _reminder(session_id, first_turn, owner=None):
    """The rule again where the model reads each new message. In the system prompt alone the default
    model answered one of six requests in a specialist's subject itself, and every module-choice one.
    A team lead is reminded of the children it may hand work to; a leaf specialist gets nothing.
    A workflow's worker is never offered for dispatch: it is named with its workflow instead."""
    from .snapshots import saved
    from . import workflows
    everything=saved(session_id)
    if not everything:return None
    bound={} if owner is not None else workflows.bindings()
    items={name:item for name,item in everything.items()
           if name not in bound and (owner is None or name in owner.children)}
    workers=sorted(name for name in bound if name in everything)
    if not items and not workers:return None
    who='Saved specialists';scope='a specialist\'s subject';target='that specialist'
    if owner is not None:
        who='Approved child specialists you hand work to';scope='a child\'s subject';target='that child'
    rows=[f'{item.name}: {item.purpose[:110]}' for item in items.values()] if first_turn else list(items)
    kind='A subtask' if owner is not None else 'A request'
    note=('[Automatic delegation. '+who+': '+'; '.join(rows)+'. ') if rows else '[Automatic delegation. '
    note+=kind+' in '+scope+', in any form, goes to '+target+' through sci_specialist_run; check this before using your own tools.'
    if workers:
        named,their,them=_workflow_names(workers,bound)
        note+=(' '+named+': for '+their+' subject, start that workflow with its own tools instead of dispatching '+them+
               ' here, unless the request explicitly asks for '+them+' alone.')
    return {'context':note+']'}



def track_artifacts(tool_name='',result=None,**kwargs):
    from .assignment import track_file_result
    return track_file_result(tool_name,result) if current_policy() else None


def available():
    items,errors=store.inventory()
    return any(item.enabled and not item.needs_review for item in items.values())


def prompt(info):
    from .snapshots import capture
    from . import workflows
    items=capture(info['session_id'])
    owner=current_policy()
    # A specialist that belongs to an installed workflow is that workflow's worker, not a dispatch
    # target: its own reply is an interim result only the workflow can decode and merge.
    bound={} if owner else workflows.bindings()
    selected=[f'{item.name}: {item.purpose[:200]}' for item in items.values()
              if (not owner or item.name in owner.children) and item.name not in bound]
    workers=sorted(name for name in bound if name in items)
    if not selected and not workers:return ''
    workflow=''
    if workers:
        named,their,_=_workflow_names(workers,bound)
        workflow=('An installed workflow outranks dispatch: '+named+'. For a request in '+their+' subject, run that '
                  'workflow with its own tools instead of sci_specialist_run; dispatch the worker alone only when '
                  'the request explicitly asks for that worker. ')
    return ((('Saved SCI specialists: '+ '; '.join(selected)+'. ') if selected else '')+workflow+
            'Use sci_specialist_run for a named specialist. '
            'Match relevant assignments when appropriate: automatic delegation is the default, and a task, a question, '
            'a comparison, an explanation, a plan, or advice on which tool, module or workflow to use in that subject, '
            'all go to that specialist through sci_specialist_run. '
            'Check this list before using your own tools; being able to answer yourself is not a reason to skip the specialist. '
            'A specialist also serves a request that names it. If sci_specialist_run is not in your tool list, load it with tool_search first. '
            'If the specialist cannot run, say so; do not take over its steps. '
            'Never claim delegation without calling it. Definitions/permissions are checked again at execution. Dispatch a requested hierarchy root once. Freeze exact inputs, tool_arguments and max_submissions in assignment before scientific execution. If the exact job payload is not known yet, plan first: dispatch once with no assignment so the specialist prepares the specification and submits nothing, then dispatch again with what it returned, frozen. Descendants inherit that contract; use recorded artifacts for dependent work and delivery=intermediate for internal reviews. For audits, pass the returned report_artifacts through artifacts; they authorize only those unchanged files. A path mentioned in prose does not grant file access. Reconcile unknown effects before retrying.')


class CapabilityParent:
    def __init__(self,parent,allowed,private_toolsets=(),*,enabled=None,disabled=None):
        import weakref
        from tools.registry import registry
        from toolsets import TOOLSETS
        object.__setattr__(self,'_parent',parent)
        # Native stop/steer follows exact live ancestry, not the durable roster
        # fallback. Keep the permission proxy in that chain without rewriting
        # the real parent's own ancestry or weakening session ownership checks.
        object.__setattr__(self,'_delegate_parent_ref',weakref.ref(parent))
        # None is the parent's own "all tools". An empty list here means "no toolsets" and leaves every
        # specialist without tools on a surface that sets no toolset restriction, a team lead included.
        inherited=enabled if enabled is not None else getattr(parent,'enabled_toolsets',None)
        object.__setattr__(self,'enabled_toolsets',
                           list(inherited)+list(private_toolsets) if inherited is not None else None)
        denied=[]
        for name in set(registry.get_all_tool_names())-set(allowed):
            key='sci-deny-'+hashlib.sha256(name.encode()).hexdigest()[:16]
            TOOLSETS[key]={'tools':[name],'includes':[],'description':'Specialist execution restriction'}
            denied.append(key)
        object.__setattr__(self,'disabled_toolsets',list(disabled if disabled is not None else (getattr(parent,'disabled_toolsets',[]) or []))+denied)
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
            'started_at':time.time(),'goal':child_goal,'_policy':plan['policy']}
        if plan['policy'].assignment:row['assignment_id']=plan['policy'].assignment.id
        _children[(home_key(),child_session_id)]=row
        plan['row']=row
    try:
        grants.save(child_session_id,row)
        _receipt(row)
    except (OSError,ValueError):row['error']='Could not persist run ownership; execution stopped.'


def execution_record(session_id):
    with _lock:row=_children.get((home_key(),session_id))
    if row is None and session_id:
        try:row=grants.restore(session_id)
        except (OSError,ValueError,KeyError,TypeError,PermissionError):
            return {'error':'Specialist execution grant could not be read; no tool ran.'}
        if row is not None:
            with _lock:_children[(home_key(),session_id)]=row
    return row


@contextmanager
def execution_scope(session_id):
    row=execution_record(session_id)
    if row and row.get('error'):raise PermissionError(row['error'])
    with specialist_scope(row['_policy'] if row else current_policy()):
        yield


def guard(tool_name,args=None,session_id='',**kwargs):
    row=execution_record(session_id)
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
    else:
        from .assignment import check_arguments
        with specialist_scope(policy):
            reason=check_arguments(tool_name,params) or check_read(policy,tool_name,params)
    return {'action':'block','message':reason} if reason else None


def run(specialist,task,*,assignment=None,artifacts=None,delivery=None,output_schema=None,parent_agent=None,**kwargs):
    if parent_agent is None:return json.dumps({'error':'A live parent conversation is required.'})
    from ..host import read_config
    from tools.delegation_output_schema import coerce_output_schema
    output_schema, schema_error = coerce_output_schema(output_schema)
    if schema_error:raise ValueError('Invalid specialist output_schema: '+schema_error)
    if delivery not in {None,'final','intermediate'}:raise ValueError('delivery must be final or intermediate.')
    from .snapshots import capture
    from .extensions import extension_home,fingerprint,private_definitions
    from ..host import profile_scope
    owner=current_policy()
    owning_home=owner.home if owner else home_key()
    # Bind admission before delegation: the parent can move to another turn while
    # interrupted or detached work finishes. Completion must not adopt that new turn.
    origin_session=getattr(parent_agent,'session_id','')
    origin_turn=getattr(parent_agent,'_current_turn_id','') or ''
    captured=_request_scope.get()
    captured_request=(captured[2],captured[3]) if captured and captured[:2]==(owning_home,origin_session) else None
    with profile_scope(owning_home):
        if read_config().get('plugins',{}).get('isolation')=='host':
            return json.dumps({'error':'This prototype specialist adapter requires in-process owning-profile hooks; no child started.'})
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
        parent_agent._sci_specialist_snapshot=snapshot
        if not owner:
            with _lock:active_request=_requests.get((home_key(),parent_agent.session_id))
            request=captured_request or active_request
            if captured_request and active_request and captured_request[0]!=active_request[0]:
                return json.dumps({'error':'This delegation belongs to an earlier user turn. No child started; inspect its original task before retrying.',
                                   'status':'not_started','origin_turn_id':captured_request[0]})
            if request:
                turn,message=request
                origin_turn=turn
                if getattr(parent_agent,'_sci_specialist_request_turn',None)!=turn:
                    parent_agent._sci_specialist_assignment=None
                    parent_agent._sci_specialist_request_turn=turn
                parent_agent._sci_specialist_user_request=message if isinstance(message,str) else json.dumps(message)
            elif not getattr(parent_agent,'_sci_specialist_user_request',None):
                parent_agent._sci_specialist_user_request=task
        from .assignment import prepare, verified_artifacts, artifact_snapshot, persist
        prepare(parent_agent,[{'specialist':specialist}],assignment)
        handoff=getattr(parent_agent,'_sci_specialist_assignment',None)
        artifact_paths=verified_artifacts(handoff,artifacts) if artifacts and handoff else ()
        if artifacts and not handoff:raise ValueError('Dependent artifacts require an originating assignment.')
        # A specialist with approved children dispatches to them; one without children never holds
        # the dispatch tool, even where an older definition lists it.
        allowed=set(item.tools)-{DISPATCH_TOOL}
        if item.skills:allowed|={'skill_view','skills_list'}
        if item.children:allowed.add(DISPATCH_TOOL)
        from model_tools import _select_tool_names
        cfg=read_config()
        from tools.registry import registry
        enabled=owner.owner_toolsets if owner else getattr(parent_agent,'enabled_toolsets',None)
        disabled=owner.owner_disabled_toolsets if owner else (getattr(parent_agent,'disabled_toolsets',None) or [])
        disabled=tuple(set(disabled)|set(cfg.get('agent',{}).get('disabled_toolsets',[])))
        with specialist_scope(None):
            live=_select_tool_names(cfg.get('platform_toolsets',{}).get('cli',enabled),disabled,quiet_mode=True)
            parent_names=set(owner.owner_tools) if owner else _select_tool_names(enabled,disabled,quiet_mode=True)
        ready=set(live)&set(parent_names)
        execution_home='';private_sets=()
        if item.extension_id:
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
        # Answers "why could this specialist not use tool X" from the log alone.
        logger.info('SCI specialist %s: tools=%s unavailable=%s',item.name,sorted(allowed),sorted(missing))
        from .sources import READ_TOOLS
        paths=approved_paths(item,handoff.request if handoff else task) if not allowed-(READ_TOOLS|{'skill_view','skills_list','sci_specialist_run'}) else None
        if paths is not None:
            paths=tuple(sorted(set(paths)|set(artifact_paths)|set(owner.read_paths or () if owner else ())))
        if paths==():allowed-=READ_TOOLS
        deadline=time.monotonic()+item.timeout_seconds if item.timeout_seconds else float('inf')
        if owner:deadline=min(deadline,owner.deadline)
        policy=SpecialistPolicy(name=item.name,home=owning_home,revision=item.revision,tools=frozenset(allowed),
            skills=frozenset(item.skills),children=frozenset(item.children),ancestry=(*owner.ancestry,item.name) if owner else (item.name,),
            deadline=deadline,read_paths=paths,unavailable_tools=frozenset(missing),execution_home=execution_home,
            private_tools=frozenset(item.private_tools),private_skills=frozenset(item.private_skills),private_toolsets=private_sets,
            owner_tools=frozenset(parent_names),owner_toolsets=tuple(enabled) if enabled is not None else None,
            owner_disabled_toolsets=disabled,assignment=handoff,artifact_hashes=artifact_snapshot(artifact_paths))
        persist(parent_agent)
    token=uuid.uuid4().hex
    plan={'home':owning_home,'item':item,'policy':policy,'row':None}
    with _lock:_pending[token]=plan
    from .skills import instructions
    context='Unavailable selected tools: '+', '.join(sorted(policy.unavailable_tools))+'. Report a blocker only if this assignment needs them. Do not substitute another provider.\nPurpose: '+item.purpose+'\nInstructions: '+item.instructions+'\nExpected output: '+item.output+'\n'+reference_context(item)+'\n'+instructions(item)
    if policy.assignment:context+='\n\n'+policy.assignment.context()
    context+='\nWhen execute_code writes outputs, print one JSON object with files_modified as exact absolute output paths alongside findings. Verified outputs can be handed to dependent workers without rerunning completed code.'
    if artifact_paths:
        context+='\n\nVerified dependent artifacts (read only these exact unchanged files):\n'+'\n'.join(artifact_paths)
    try:
        from tools.delegate_tool import delegate_task
        from agent.delegation_factory import child_factory
        from .execution import factory
        with child_factory(factory(policy,snapshot,item.max_iterations)):
            response=delegate_task(goal=f'[SCI specialist {token}] {task}',context=context,
                max_iterations=item.max_iterations,background=False,output_schema=output_schema,parent_agent=CapabilityParent(parent_agent,policy.tools,policy.private_toolsets,
                    enabled=policy.owner_toolsets,disabled=policy.owner_disabled_toolsets))
        result=json.loads(response)
        row=plan.get('row')
        if row is not None:
            result.update(run_id=row['run_id'],session_id=row['session_id'],specialist=item.name,
                          origin_turn_id=origin_turn)
        entries=result.get('results',[])
        if not entries and result.get('summary'):entries=[result]
        from .handoff import record as record_handoff
        record_handoff(policy,result,token)
        from .assignment import evidence
        facts=evidence(type('Run',(),{'_sci_specialist_policy':policy})())
        for entry in entries:
            assess_entry(entry)
            entry.update(facts)
        text='\n\n'.join(str(e.get('summary','')) for e in entries if e.get('summary'))
        delivery_state='intermediate'
        if text and (delivery or ('intermediate' if owner else 'final'))=='final':
            with _lock:
                active=_requests.get((owning_home,origin_session))
                current=active[0] if active else getattr(parent_agent,'_current_turn_id','')
                delivery_state='pending' if origin_turn and current==origin_turn else 'history_only'
                if delivery_state=='pending':
                    _reports.setdefault((owning_home,origin_session,origin_turn),[]).append((row.get('started_at',0) if row else 0,text))
        if row is not None:
            row.update(status=entries[0].get('status','unknown') if entries else 'unknown',finished_at=time.time(),
                result=result,model=str(getattr(parent_agent,'model','')),provider=str(getattr(parent_agent,'provider','')),
                origin_turn_id=origin_turn,delivery_state=delivery_state)
            _receipt(row)
        return json.dumps(result)
    finally:
        with _lock:_pending.pop(token,None)


def exact_report(response_text,session_id='',turn_id='',**kwargs):
    if not turn_id:return None
    with _lock:reports=_reports.pop((home_key(),session_id,turn_id),[])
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


# Dispatch is an affordance the model has to choose on its own, so the description says when to
# choose it: measured on the default model, a request in a specialist's subject was answered by
# the main agent three times out three unless the specialist was named.
_DESCRIPTION=('Dispatch a request to a saved specialist and return its original report. '
              'Any request about a saved specialist\'s subject goes to that specialist: a task, a question, '
              'a comparison, advice, an explanation or a plan, even when you could answer it with your own tools. '
              'The saved specialists are named in the system prompt under "Saved SCI specialists"; '
              'pass one of those exact names as specialist. A specialist cannot submit a job until you authorize it in assignment; '
              'when the exact job payload is not known yet, dispatch once first so the specialist prepares the specification, '
              'then dispatch again with it frozen.')


def register(ctx):
    from . import workflows
    workflows.register()  # an installed workflow's tools stay in Main's direct tool list
    ctx.register_command('create_subagent',create_command,description='Create a saved SCI specialist')
    ctx.register_command('subagents',inventory_command,description='List this profile’s saved specialists')
    ctx.register_system_prompt_section('sci.specialists',prompt,max_chars=4000)
    ctx.register_hook('subagent_start',child_started)
    ctx.register_hook('pre_llm_call',capture_request)
    ctx.register_hook('transform_tool_result',track_artifacts)
    ctx.register_hook('pre_tool_call',guard)
    ctx.register_hook('transform_llm_output',exact_report,hold_stream=available())
    ctx.register_tool(name='sci_specialist_run',toolset='science_specialists',check_fn=available,
        schema={'name':'sci_specialist_run','description':_DESCRIPTION,
            'parameters':{'type':'object','properties':{'specialist':{'type':'string'},'task':{'type':'string'},
                'assignment':{'type':'object','description':'Freeze the task once at the root before scientific execution; all descendants inherit it unchanged. inputs: exact local paths of prepared input files. tool_arguments: maps each tool name to the arguments it must use, e.g. {\"boltzmann_submit\": {\"job_name\": \"<job name>\", \"experiment_data\": {<exact payload>}}}. max_submissions: maps each job_name to the number of submissions allowed, e.g. {\"<job name>\": 1}; every job named here must have its job_name and a non-empty experiment_data in tool_arguments. Omit assignment entirely for informational work with no job submission. Planning pass: when the exact payload is not known yet, dispatch once with no assignment; the specialist prepares the specification, submits nothing and returns the job_name and experiment_data. Dispatch again with those in tool_arguments and the allowed count in max_submissions. Omit optional fields instead of passing null. Use resume alone with an assignment_id to reconcile existing effects.',
                    'properties':{'inputs':{'type':'array','items':{'type':'string'}},
                        'tool_arguments':{'type':'object','additionalProperties':{'anyOf':[
                            {'type':'object'},{'type':'array','items':{'type':'object'}}]}},
                        'max_submissions':{'type':'object','additionalProperties':{'type':'integer','minimum':1}},
                        'resume':{'type':'string'}},'additionalProperties':False},
                'output_schema':{'type':'object','description':'Optional reviewed JSON Schema for the child result; validated through native delegation.'},
                'artifacts':{'type':'array','items':{'type':'string'},'description':'Exact frozen input or recorded output paths for a dependent child. For an audit, include the preceding result.report_artifacts; mentioning paths in task text does not authorize them.'},
                'delivery':{'type':'string','enum':['final','intermediate'],'description':'Use intermediate for an internal review; final returns the original report to the user.'}},'required':['specialist','task']}},
        handler=lambda args,**kw:run(**args,**kw),execution_timeout=0)
