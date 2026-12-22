"""Profile service selections over Hermes plugin discovery and MCP handshakes."""
from copy import deepcopy
from pathlib import Path
import hashlib,json,re,secrets,shutil,time
from .host import get_home,read_config,profile_scope
from . import research_provider_defaults, tooluniverse_research

DEFAULTS={
 'tooluniverse':{'command':'tooluniverse','args':[],'enabled':False,
   'tools':{'include':list(tooluniverse_research.OPERATIONS),'resources':False,'prompts':False},'sampling':{'enabled':False},'elicitation':{'enabled':False}},
 'pubmed':{'url':'https://pubmed.caseyjhand.com/mcp','transport':'http','enabled':False,
   'tools':{'include':['pubmed_search_articles','pubmed_fetch_articles','pubmed_fetch_fulltext','pubmed_format_citations'],'resources':False,'prompts':False},'sampling':{'enabled':False},'elicitation':{'enabled':False}},
 **research_provider_defaults.DEFAULTS}
_discoveries={}

def fingerprint(value):return hashlib.sha256(json.dumps(value,sort_keys=True,default=str).encode()).hexdigest()


def catalog():
    from hermes_cli.plugins_discovery import collect_directory_manifests,resolve_manifest_winners
    config=read_config();options={}
    for name,raw in {**DEFAULTS,**config.get('mcp_servers',{})}.items():
        if not isinstance(raw,dict) or 'boltzmann' in name.lower():continue
        options['mcp:'+name]={'name':name,'kind':'mcp','config':deepcopy(raw),'tools':[],
           'ready':True,'reason':'Setup and explicit tool selection required.',
           'description':research_provider_defaults.DETAILS.get(name, 'Managed scientific MCP') if name in DEFAULTS else 'Configured MCP connection',
           'transport':'local' if raw.get('command') else 'remote',
           'destination':raw.get('command') or raw.get('url',''),'auth':raw.get('auth','none')}
    from tools.registry import registry
    from hermes_cli.plugins import get_plugin_manager
    loaded=get_plugin_manager()._plugins
    for name,manifest in resolve_manifest_winners(collect_directory_manifests()).items():
        if not manifest.provides_tools:continue
        options['plugin:'+name]={'name':name,'kind':'plugin','manifest':manifest,
            'config':deepcopy(config.get('plugins',{}).get('entries',{}).get(name,{})),
            'description':manifest.description,'tools':[{'name':t,'description':'Plugin-provided tool'} for t in manifest.provides_tools],
            'toolsets':sorted({entry.toolset for tool in getattr(loaded.get(name),'tools_registered',[]) if (entry:=registry.get_entry(tool)) is not None}),'capabilities':list(manifest.capabilities),'ready':True,'reason':'Plugin-wide permissions; service credentials may be required.'}
    priority={'tooluniverse':0,'boltzmann':1}
    return dict(sorted(options.items(),key=lambda item:(priority.get(item[1]['name'],2),item[0])))


def required_secrets(row):
    from tools.mcp_tool_config import _ENV_VAR_PATTERN,_CONTEXT_VAR_RESOLVERS
    from tools.mcp_tool_common import _env_ref_name
    values={_env_ref_name(value) for value in _ENV_VAR_PATTERN.findall(json.dumps(row['config']))
            if value.strip() not in _CONTEXT_VAR_RESOLVERS}
    if row['kind']=='plugin':
        for entry in row['manifest'].requires_env:
            name=entry if isinstance(entry,str) else entry.get('name')
            if name:values.add(name)
    if any(not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',name) for name in values):
        raise ValueError('This integration uses a credential slot not supported by profile .env storage; review it through native setup.')
    return sorted(values)


def _is_stale_managed_venv(command):
    """Return True if a managed venv executable or its pyvenv.cfg base Python home is missing."""
    if not isinstance(command, str) or not command.strip():
        return True
    exe = Path(command)
    if not exe.is_file():
        return True
    cfg = exe.parent.parent / 'pyvenv.cfg'
    if not cfg.is_file():
        return False
    try:
        for line in cfg.read_text(encoding='utf-8', errors='replace').splitlines():
            if line.strip().lower().startswith('home'):
                _, _, value = line.partition('=')
                home_dir = value.strip()
                if home_dir and not Path(home_dir).is_dir():
                    return True
    except OSError:
        return True
    return False


def _remove_stale_venv(command, marker_dir):
    """Remove a stale managed venv directory so ensure_environment/ensure_python_tool rebuilds it."""
    if not isinstance(command, str) or not command.strip():
        return
    exe = Path(command)
    if marker_dir not in exe.parts:
        return
    venv_dir = exe.parent.parent
    if venv_dir.name == 'venv' and venv_dir.is_dir():
        shutil.rmtree(venv_dir, ignore_errors=True)


def prepare_mcp(name,config,*,approve_network,approve_local_execution):
    if not approve_network:raise ValueError('Approve the MCP connection and handshake first.')
    raw=deepcopy(config)
    if raw.get('command') and not approve_local_execution:raise ValueError('Approve running this local MCP server first.')
    if name=='tooluniverse' and (
        tooluniverse_research.needs_managed_setup(raw)
        or (tooluniverse_research.is_reviewed_config(raw) and _is_stale_managed_venv(raw.get('command')))
    ):
        _remove_stale_venv(raw.get('command'), 'science-tooluniverse')
        from pm import ensure_environment
        raw['command']=str(ensure_environment('science-tooluniverse',
            [f'tooluniverse=={tooluniverse_research.VERSION}'], explicit=True, timeout=600))
        raw['tools']={'include':list(tooluniverse_research.OPERATIONS),'resources':False,'prompts':False}
        raw['args']=tooluniverse_research.launch_args()
    elif name=='tooluniverse' and tooluniverse_research.is_reviewed_config(raw):
        raw['args']=tooluniverse_research.launch_args()
    elif name=='biomcp' and research_provider_defaults.is_managed(name,raw):
        if _is_stale_managed_venv(raw.get('command')):
            _remove_stale_venv(raw.get('command'), research_provider_defaults.BIOMCP_ENV)
        from pm import ensure_python_tool
        from .profiles import root_home
        environment=research_provider_defaults.BIOMCP_ENV
        raw['command']=str(ensure_python_tool(environment,
            [f'biomcp-cli=={research_provider_defaults.BIOMCP_VERSION}'], 'biomcp',
            root=root_home()/'environments'/environment, explicit=True, timeout=180))
    elif name in research_provider_defaults.LOCAL_ADAPTERS and research_provider_defaults.is_managed(name,raw):
        raw.update(research_provider_defaults.local_launch(name))
    raw['enabled']=True
    return raw


def discover(name,*,approve_network=False,approve_local_execution=False):
    row=catalog().get('mcp:'+name)
    if not row:raise ValueError('MCP connection not found.')
    raw=prepare_mcp(name,row['config'],approve_network=approve_network,approve_local_execution=approve_local_execution)
    from hermes_cli.mcp_config import _probe_single_server
    if research_provider_defaults.is_managed(name,raw) and raw.get('auth')=='oauth':
        from tools.mcp_oauth import login_connect_timeout
        tools=_probe_single_server(name,raw,connect_timeout=login_connect_timeout(raw))
    else:
        tools=_probe_single_server(name,raw)
    if name=='tooluniverse' and tooluniverse_research.is_reviewed_config(raw):
        tools=[(key,description) for key,description in tools if key in tooluniverse_research.OPERATIONS]
    allowed=research_provider_defaults.reviewed_tools(name,raw)
    if allowed is not None:
        tools=[(key,description) for key,description in tools if key in allowed]
    token=secrets.token_hex(24)
    _discoveries[(str(get_home()),token)]={'name':name,'raw':raw,'fingerprint':fingerprint(row['config']),
        'tools':{key:description for key,description in tools},'until':time.monotonic()+600}
    return {'token':token,'tools':[{'name':key,'description':description} for key,description in tools],
            'message':'Connection verified. No scientific tool was executed.'}


def reviewed_mcp(name,token,selected):
    entry=_discoveries.get((str(get_home()),token))
    if not entry or entry['until']<time.monotonic() or entry['name']!=name:
        raise ValueError('Tool discovery expired or belongs to another profile; reconnect and review.')
    current=catalog().get('mcp:'+name)
    if not current or fingerprint(current['config'])!=entry['fingerprint']:
        raise ValueError('MCP configuration changed during review.')
    if not selected or set(selected)-set(entry['tools']):raise ValueError('Choose an explicit, nonempty discovered tool allowlist.')
    raw=deepcopy(entry['raw']);raw['tools']={'include':sorted(set(selected)),'resources':False,'prompts':False}
    return raw


def environment(seed,destination):
    terminal=deepcopy(seed.get('terminal',{}));backend=terminal.get('backend','local')
    if backend not in {'local','docker'}:raise ValueError('Review this remote backend’s workspace and credentials through native setup; no local fallback.')
    for key in ('docker_volumes','docker_extra_args','env_passthrough','docker_forward_env','credential_files'):
        terminal[key]=[]
    terminal['docker_env']={};terminal['docker_shared_container_key']='';terminal['temp_dir']=''
    terminal['docker_mount_cwd_to_workspace']=False
    terminal['cwd']=str(destination/'workspace')
    if backend=='docker':
        terminal['cwd']='/workspace';terminal['docker_volumes']=[f'{destination / "workspace"}:/workspace:rw']
        terminal['container_persistent']=False
    return terminal


def capability_overview(query='',*,conversation_tools=None):
    from tools.registry import registry
    from .auth import available
    rows=[];config=read_config();enabled=set(config.get('platform_toolsets',{}).get('cli',[]))
    actual=set(conversation_tools) if conversation_tools is not None else None
    installed=catalog()
    provided={tool['name'] for row in installed.values() if row['kind']=='plugin' for tool in row.get('tools',[]) }
    for key,row in installed.items():
        selected=(bool(config.get('mcp_servers',{}).get(row['name'],{}).get('enabled',True))
            and row['name'] in config.get('mcp_servers',{})) if row['kind']=='mcp' else row['name'] in config.get('plugins',{}).get('enabled',[])
        state='enabled for new conversations; dependencies/connection not probed' if selected else 'installed/configured; not selected'
        if row['name']=='boltzmann' and not available():state='missing profile authorization; /boltzmann_login'
        rows.append(f'{key}: {state}')
    for name in sorted(set(registry.get_all_tool_names())|provided|(actual or set())):
        entry=registry.get_entry(name)
        selected=entry is not None and entry.toolset in enabled
        if actual is not None and name in actual:state='available in this conversation'
        elif actual is not None and selected:state='selected; pending a new conversation or prerequisite setup'
        else:state='registered; not available in this conversation' if actual is not None else 'registered; conversation availability not inspected'
        if name.startswith('boltzmann_') and not available():state='missing profile authorization; execution blocked'
        rows.append('tool:'+name+' · '+state)
    from .profiles import scientific_skills
    disabled=set(config.get('skills',{}).get('disabled',[]))
    rows.extend('skill:'+name+' · '+('disabled' if name in disabled else 'enabled for new conversations') for name in scientific_skills())
    return '\n'.join(row for row in rows if query.casefold() in row.casefold())+'\nInspection does not execute tools or grant access. Saved changes apply to new conversations.'
