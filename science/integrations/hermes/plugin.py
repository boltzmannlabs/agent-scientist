"""Hermes plugin entry: commands, schemas and session-frozen scientific guidance."""
import json
from functools import partial
from plugins.boltzmann.auth import available
from plugins.boltzmann.schemas import SCHEMAS
from plugins.boltzmann import tools


def _call(handler,args,**context):
    from gateway.session_context import scoped_current_session_id
    from plugins.boltzmann.specialists.runtime import execution_scope
    with scoped_current_session_id(context.get('session_id') or ''), execution_scope(context.get('session_id') or ''):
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


def _logout(ctx,args,**context):
    from science_layer.boltzmann_logout import run, has_local_login_state
    platform = context.get('platform')
    if args.strip() or platform not in {None, 'cli', 'local'} or not has_local_login_state():
        return run(args, platform=platform)
    from plugins.boltzmann.host import get_home, profile_name_for_home
    name = profile_name_for_home(get_home())
    profile = 'main' if name == 'default' else name or 'current profile'
    choice = ctx.ask_choice(
        f"Sign out of Boltzmann · {profile}\nAre you sure you want to log out? "
        "Your saved key will be removed from this profile. Submitted jobs will continue.",
        [{'value': 'no', 'label': 'No', 'description': 'Keep Boltzmann models and tools connected'},
         {'value': 'yes', 'label': 'Yes', 'description': 'Remove this profile’s saved key and disconnect Boltzmann'}],
    )
    if choice != 'yes':
        return 'Boltzmann sign-out cancelled. Nothing was changed.'
    return run('confirm', platform=platform)


def terminal_management(raw_args='',**context):
    from plugins.boltzmann.host import managed_command
    command=managed_command() or 'sci'
    return f'Open the owning profile with {command} --cli to use this interactive SCI command. No configuration was changed.'


def _render_surface_guidance(session_info):
    """Avoid suggesting CLI-only slash commands when chatting from a UI surface."""
    platform = str((session_info or {}).get('platform') or '').strip().lower()
    if platform not in {'web', 'desktop'}:
        return ''
    return (
        'You are running in the Agent Scientist dashboard, not the terminal CLI. '
        'Do not instruct the user to type CLI-only slash commands that cannot be '
        'invoked in dashboard chat (`/boltzmann_login`, `/boltzmann_logout`, '
        '`/create_profile`, `/profile_list`, `/activate`, `/deactivate`, '
        '`/update_profile`, `/create_subagent`, `/update_subagent`, `/subagent`, '
        '`/add_tool`, `/add_mcp`, `/add_skill`, `/export-chat`, `/research_depth`, '
        '`/curriculum`). Direct them to the matching Dashboard UI tab instead '
        '(Boltzmann tab for sign-in and credits; Profiles tab to create, switch, or '
        'update profiles; Specialists/Subagents tab for specialists; Tools/MCP/Skills '
        'tabs for capabilities), or fulfill their request directly when a tool '
        'supports it. Dashboard-supported commands (`/plan`, `/side`, `/compact`, '
        '`/goal`, `/explain_video`, `/new`, `/help`), natural-language requests, and '
        'explaining CLI commands when explicitly asked remain fine.'
    )


def account_status(raw_args='',**context):
    from plugins.boltzmann.auth import available,current_key
    if not available():return 'Boltzmann is not authorized for this profile. Use /boltzmann_login.'
    from plugins.boltzmann.nodeapi_helpers import authenticate_api_key
    return authenticate_api_key(current_key()).account_summary()


def _setup(parser):
    pass

def _clarify(args,callback=None,**context):
    from science_layer.clarification import handle
    return handle(args,callback=callback,**context)


def _login_cli(args):
    from plugins.boltzmann.onboarding import verify_and_save,finish_login
    try:
        result=verify_and_save()
    except (EOFError,KeyboardInterrupt):
        print('\nBoltzmann login cancelled.')
        return
    print(finish_login(result))
    if not result.authenticated:raise SystemExit(1)


def register(ctx):
    from plugins.boltzmann.profile_transactions import recover
    recover()
    from plugins.boltzmann.model_endpoints import migrate_saved_endpoints
    migrate_saved_endpoints()
    from plugins.boltzmann.profile_boltzmann import migrate_saved_selection
    migrate_saved_selection()
    from science_layer.subagent_package_legacy_workflow import retire_on_load
    retire_on_load()
    from science_layer.clarification import register as register_clarification
    register_clarification(ctx,_clarify)
    from plugins.boltzmann.specialists.runtime import register as register_specialists
    register_specialists(ctx)
    from science_layer.rpc import register as register_rpc
    register_rpc(ctx)
    from science_layer.side_runtime import side_rpc
    ctx.register_rpc("side", side_rpc)
    from plugins.boltzmann.profiles import list_command,create_command,capability_guard
    ctx.register_command('profile_list',list_command,description='Browse and select a profile')
    commands={'activate':'Resume a named profile; main opens a fresh chat',
        'deactivate':'Return to main in a fresh chat; saved chats remain available',
        'update_profile':'Review and update this profile’s scientific capabilities',
        'update_subagent':'Review and update a saved specialist',
        'create_subagent':'Create a specialist through the SCI terminal review',
        'subagent':'Run, inspect or manage saved specialists',
        'add_tool':'Queue a tool setup request for the ordinary agent',
        'add_mcp':'Queue an MCP setup request for the ordinary agent',
        'add_skill':'Add or draft reviewed skill instructions',
        'side':'Fork a temporary conversation from the current chat',
        'sides':'Browse open side conversations',
        'export-chat':'Export retained user and assistant messages as Markdown'}
    for name,description in commands.items():
        ctx.register_command(name,terminal_management,description='SCI terminal: '+description)
    ctx.register_command('explain_video', terminal_management,
                         description='Create a narrated research video from selected chat evidence or files',
                         args_hint='[optional direction]')
    ctx.register_command('research_depth', terminal_management,
                         description='Pursue one research question in depth until it is answered or falsified',
                         args_hint='[start|status|list|steer|resume|pause|stop|report|video]')
    ctx.register_command('curriculum', terminal_management,
                         description='Break one high-level goal into adaptive subgoals and accomplish it',
                         args_hint='[goal | status|list|steer|resume|pause|stop|report]')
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
    ctx.register_system_prompt_section('sci.surface', _render_surface_guidance, max_chars=1200)
    def _render_output_path_policy(_info=None):
        try:
            from plugins.boltzmann.host import get_home
            home = str(get_home())
        except Exception:
            home = '/home/<user>/.sci'
        sep = '\\' if '\\' in home else '/'
        sample_dl = f'{home}{sep}workspace{sep}downloads'
        return (
            'File path rule: whenever you reference any saved, downloaded, or generated file in your reply, '
            'write the COMPLETE, RESOLVED absolute filesystem path for EACH individual file so the dashboard can '
            'render clickable preview, download, and file-redirect chips:\n'
            f'- Always expand `~`, `$HOME`, and `%USERPROFILE%` to the actual root (for example `{home}`).\n'
            '- NEVER write a folder path once in a heading and then list bare filenames under it.\n'
            '- NEVER group multiple filenames on one line (such as `nodejs.png, python.png`) or use relative paths (`outputs/a.csv`, `./a.csv`).\n'
            f'- Wrong: `Files in ~/.sci/workspace/downloads/: titanic.csv` or `nodejs.png, python.png`\n'
            f'- Right: `{sample_dl}{sep}titanic.csv`, `{sample_dl}{sep}nodejs.png`, `{sample_dl}{sep}python.png` (each file written with its own full path).'
        )

    ctx.register_system_prompt_section('sci.output_paths', _render_output_path_policy, max_chars=1000)
    ctx.register_system_prompt_section('boltzmann.execution',lambda info:render_execution_policy(info)[:3500],max_chars=4000)
    ctx.register_system_prompt_section('boltzmann.execution.continued',lambda info:render_execution_policy(info)[3500:],max_chars=4000)
    # Instructions are static package metadata. Auth can change after discovery;
    # the tools' check_fn and execution gate remain profile-local and authoritative.
    register_skills(ctx)
    from plugins.boltzmann.presentation import before_turn,after_request,finish_reply
    ctx.register_hook('pre_llm_call',before_turn)
    ctx.register_hook('post_api_request',after_request)
    ctx.register_hook('transform_llm_output',finish_reply)
    ctx.register_command('boltzmann_login',partial(_login,ctx),description='Sign in to Boltzmann using a masked API-key prompt')
    ctx.register_command('boltzmann_logout',partial(_logout,ctx),description='Sign out of Boltzmann for this profile')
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
