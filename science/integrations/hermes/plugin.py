"""Hermes plugin entry: commands, schemas and session-frozen scientific guidance."""
import json
from functools import partial
from plugins.boltzmann.auth import available
from plugins.boltzmann.schemas import SCHEMAS
from plugins.boltzmann import tools


def _call(handler,args,**context):
    from gateway.session_context import scoped_current_session_id
    with scoped_current_session_id(context.get('session_id') or ''):
        result=handler(**args)
    return json.dumps(result) if isinstance(result,dict) else result


def catalog(raw_args='',**context):
    from plugins.boltzmann.catalog import render_catalog
    return render_catalog(raw_args)


def _login(ctx,args,**context):
    if context.get('platform') not in {None,'cli'} or context.get('source') in {'telegram','discord'}:
        return 'Run sci-prototype boltzmann-login in the owning profile terminal to enter a key securely.'
    from plugins.boltzmann.onboarding import add_boltzmann
    return add_boltzmann(ctx,args)


def terminal_management(raw_args='',**context):
    return 'Open the owning profile with sci-prototype --cli to use this interactive SCI command. No configuration was changed.'


def account_status(raw_args='',**context):
    from plugins.boltzmann.auth import available,current_key
    if not available():return 'Boltzmann is not authorized for this profile. Use /boltzmann_login.'
    from plugins.boltzmann.nodeapi_helpers import authenticate_api_key
    return authenticate_api_key(current_key()).account_summary()


def _setup(parser):
    pass


def _login_cli(args):
    from plugins.boltzmann.onboarding import verify_and_save,login_message
    try:
        result=verify_and_save()
    except (EOFError,KeyboardInterrupt):
        print('\nBoltzmann login cancelled.')
        return
    print(login_message(result))
    if not result.authenticated:raise SystemExit(1)


def register(ctx):
    from plugins.boltzmann.profile_transactions import recover
    recover()
    from plugins.boltzmann.specialists.runtime import register as register_specialists
    register_specialists(ctx)
    from science_layer.rpc import register as register_rpc
    register_rpc(ctx)
    from science_layer.side_session import snapshot_rpc
    ctx.register_rpc("side.snapshot",snapshot_rpc)
    from plugins.boltzmann.profiles import list_command,create_command,capability_guard
    ctx.register_command('profiles_list',list_command,description='List native prototype profiles')
    commands={'activate':'Switch or resume a native profile',
        'update_profile':'Review and update this profile’s scientific capabilities',
        'update_subagent':'Review and update a saved specialist',
        'subagent':'Run, inspect or manage saved specialists',
        'add_tool':'Queue a tool setup request for the ordinary agent',
        'add_mcp':'Queue an MCP setup request for the ordinary agent',
        'add_skill':'Add or draft reviewed skill instructions',
        'side':'Open the independent side conversation',
        'export-chat':'Export retained user and assistant messages as Markdown'}
    for name,description in commands.items():
        ctx.register_command(name,terminal_management,description='SCI terminal: '+description)
    ctx.register_command('boltzmann_status',account_status,description='Read-only verification and account credits for this profile')
    from plugins.boltzmann.services import capability_overview
    ctx.register_command('capabilities',lambda raw_args='',**kw:capability_overview(raw_args),description='Search skills, tools, MCPs and plugins without running services')
    ctx.register_command('create_profile',create_command,description='Create a native scientific profile')
    ctx.register_hook('pre_tool_call',capability_guard)
    from plugins.boltzmann.job_continuation import guard as continuation_guard
    ctx.register_hook('pre_tool_call',continuation_guard)
    from plugins.boltzmann.onboarding import register_skills
    from plugins.boltzmann.execution_policy import render_execution_policy
    from plugins.boltzmann.receipt_cli import register_cli,receipt_command
    from plugins.boltzmann.job_monitor import register_cli as jobs_cli,command as jobs_command
    ctx.register_system_prompt_section('boltzmann.execution',lambda info:render_execution_policy(info)[:3500],max_chars=4000)
    ctx.register_system_prompt_section('boltzmann.execution.continued',lambda info:render_execution_policy(info)[3500:],max_chars=4000)
    if available():
        register_skills(ctx)
    from plugins.boltzmann.presentation import before_turn,after_request,finish_reply
    ctx.register_hook('pre_llm_call',before_turn)
    ctx.register_hook('post_api_request',after_request)
    ctx.register_hook('transform_llm_output',finish_reply)
    for name in ('boltzmann_login','add_boltzmann','add_boltz'):
        ctx.register_command(name,partial(_login,ctx),description='Sign in to Boltzmann using a masked API-key prompt')
    ctx.register_command('boltzmann_tools',catalog,description='Scientific catalog by domain/module',args_hint='[search text] [--page N]')
    ctx.register_cli_command('boltzmann-login','Authorize this prototype profile',_setup,_login_cli)
    ctx.register_cli_command('boltzmann-receipts','Inspect and safely clean upload receipts',register_cli,receipt_command)
    ctx.register_cli_command('boltzmann-jobs','Inspect scientific job monitors',jobs_cli,jobs_command)
    for schema in SCHEMAS:
        wire_schema={**schema,'parameters':schema.get('parameters',schema.get('input_schema',{}))}
        wire_schema.pop('input_schema',None)
        ctx.register_tool(name=schema['name'],toolset='boltzmann',schema=wire_schema,
            handler=partial(_call,getattr(tools,'handle_'+schema['name'])),check_fn=available,
            description=schema.get('description',''),
            execution_timeout=0 if schema['name']=='boltzmann_status' else None)
