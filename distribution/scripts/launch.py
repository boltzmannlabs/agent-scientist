"""Run an assembled SCI prototype with a clean environment and explicit state roots."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,sys,signal,time
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT.parent

def venv_python(directory):
    # This bootstrap runs before Hermes/PM can be imported on a fresh machine.
    return Path(directory)/('Scripts/python.exe' if os.name=='nt' else 'bin/python')

def manager_runtime(version):
    # Different Hermes pins may require incompatible Node/npm and PM runtime versions.
    return BASE/'environments'/('pm-'+version)

def interpreter(version):
    state=BASE/'environments'/f'{version}.json'
    record=json.loads(state.read_text()) if state.exists() else {}
    path=Path(record['python']) if record else venv_python(BASE/'environments'/version)
    if not path.absolute().is_relative_to(BASE/'environments') or (path.exists() and not path.resolve().is_relative_to(BASE/'environments')):
        raise ValueError('Managed interpreter belongs to another installation. Rebuild this independent copy; no external runtime was used.')
    if record.get('source_commit'):
        build=BASE/'builds'/version
        if json.loads((build/'.sci-build.json').read_text())['commit']!=record['source_commit']:
            raise ValueError('Managed environment belongs to another upstream pin. Archive its stopped generated environment and rebuild.')
        if record.get('source_lock_sha256') and hashlib.sha256((build/'uv.lock').read_bytes()).hexdigest()!=record['source_lock_sha256']:
            raise ValueError('Managed dependency lock differs from the assembled runtime. Archive its stopped generated environment and rebuild.')
    return path

def runtime_for_home(home):
    parts=Path(home).relative_to(BASE/'data').parts
    if len(parts)>1 and parts[1] in {'baseline','candidate'}:return parts[1]
    if parts and parts[0] in {'baseline','candidate'}:return parts[0]
    return json.loads((ROOT/'distribution/upstream.lock.yaml').read_text())['selected']

def data_root(version,state_set=None):
    generation=state_set or json.loads((ROOT/'distribution/product.yaml').read_text()).get('data_generation','')
    if generation and any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789_-' for c in generation):raise ValueError('Invalid state-set name.')
    return BASE/'data'/generation/version if generation else BASE/'data'/version

def profile_path(data,profile):
    if profile in {'main','default'}:return data
    name='main' if profile=='profile:main' else profile
    if not name or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789_-' for c in name):
        raise ValueError('Invalid profile name.')
    return data/'profiles'/name


def inherited_selection(environment):
    """Nested CLI commands keep an explicitly owned prototype scope, never a live SCI home."""
    install=environment.get('HERMES_INSTALL_ROOT')
    home=environment.get('HERMES_HOME')
    if not install or not home:return None
    version=next((name for name in ('baseline','candidate') if Path(install).resolve()==BASE/'builds'/name),None)
    if version is None:return None
    owner=Path(home).resolve()
    if not owner.is_relative_to(BASE/'data'):return None
    parts=owner.relative_to(BASE/'data').parts
    if len(parts)==2 and parts[1]==version:return {'runtime':version,'state_set':parts[0],'profile':'main'}
    if len(parts)==4 and parts[1]==version and parts[2]=='profiles':
        return {'runtime':version,'state_set':parts[0],'profile':'profile:main' if parts[3]=='main' else parts[3]}
    raise ValueError('This private or legacy prototype home has no direct CLI profile route. Select its reviewed destination explicitly; no main fallback was used.')


def recover_transition(home):
    """Archive an interrupted launch handoff; never replay its possibly submitted seed."""
    path=home/'sci-next-view.json'
    if not path.exists():return None
    if path.is_symlink() or not path.is_file():raise ValueError('Unsafe pending view transition.')
    archive=home/'view-recovery';archive.mkdir(exist_ok=True,mode=0o700)
    if archive.is_symlink():raise ValueError('Unsafe view recovery directory.')
    destination=archive/f'{time.time_ns()}.json'
    os.replace(path,destination);destination.chmod(0o600)
    return destination


def checked_state_path(path):
    path=Path(path)
    if not path.is_relative_to(BASE/'data'):raise ValueError('State must remain under the independent prototype data directory.')
    for component in (path,*path.parents):
        if component==BASE:break
        if component.is_symlink():raise ValueError('Prototype state directories cannot use symbolic links.')
    return path


def environment(version,profile='main',state_set=None):
    data=checked_state_path(data_root(version,state_set))
    home=checked_state_path(profile_path(data,profile))
    if home!=data and not (data/'config.yaml').exists():
        data.mkdir(parents=True,exist_ok=True,mode=0o700);initialize(data)
    home.mkdir(parents=True,exist_ok=True,mode=0o700)
    runtime=data/'.runtime';runtime.mkdir(parents=True,exist_ok=True,mode=0o700)
    env={key:os.environ[key] for key in ('HOME','USER','LOGNAME','USERNAME','TERM','COLORTERM','LANG','TZ','SYSTEMROOT','USERPROFILE','LOCALAPPDATA','APPDATA','PROGRAMDATA','PROGRAMFILES','PROGRAMFILES(X86)','ComSpec','PATHEXT','WINDIR','TEMP','TMP','HOMEDRIVE','HOMEPATH','CODEX_HOME') if key in os.environ}
    env.update(HERMES_HOME=str(home),HERMES_DESKTOP_USER_DATA_DIR=str(home/'desktop'),HERMES_RUNTIME_DIR=str(manager_runtime(version)),
        HERMES_INSTALL_ROOT=str(BASE/'builds'/version),XDG_CACHE_HOME=str(BASE/'cache'/version),
        HERMES_GATEWAY_LOCK_DIR=str(runtime/'gateway-locks'),XDG_RUNTIME_DIR=str(runtime),
        XDG_STATE_HOME=str(data/'.state'),XDG_CONFIG_HOME=str(data/'.config'),XDG_DATA_HOME=str(data/'.data'),
        PYTHONPYCACHEPREFIX=str(BASE/'cache'/version/'pycache'),PYTHONNOUSERSITE='1',
        PATH=os.pathsep.join([str(ROOT/'bin'),str(interpreter(version).parent),os.environ.get('PATH','')]),
        PYTHONPATH=str(BASE/'builds'/version),HERMES_WEB_DIST=str(BASE/'builds'/version/'sci-web-dist'),TZ='UTC')
    return home,env

def initialize(home):
    import shutil
    # Check every managed destination before the first write, including dangling
    # links. A linked SOUL/theme must never redirect installation into a live home.
    for relative in ('skins/neon-theme.yaml','dashboard-themes/sci-neon.yaml','skills','config.yaml','workspace','desktop','SOUL.md'):
        checked_state_path(Path(home)/relative)
    skin=home/'skins/neon-theme.yaml';skin.parent.mkdir(parents=True,exist_ok=True)
    if not skin.exists():shutil.copy2(ROOT/'distribution/branding/neon-theme.yaml',skin)
    dashboard_theme=home/'dashboard-themes/sci-neon.yaml'
    dashboard_theme.parent.mkdir(parents=True,exist_ok=True)
    if not dashboard_theme.exists():shutil.copy2(ROOT/'distribution/branding/dashboard-theme.yaml',dashboard_theme)
    config=home/'config.yaml'
    if not config.exists():
        source=ROOT/'science/skills'
        for skill in source.rglob('SKILL.md'):
            destination=home/'skills'/skill.parent.name
            if not destination.exists():shutil.copytree(skill.parent,destination)
        import ast
        version=runtime_for_home(home)
        overlays=json.loads((BASE/'builds'/version/'.sci-skill-overlays.json').read_text())
        for row in overlays['installed']:
            destination=home/'skills'/row['name']
            if not destination.exists():shutil.copytree(BASE/'builds'/version/row['path'],destination,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        tree=ast.parse((BASE/'builds'/version/'hermes_cli/config_defaults.py').read_text())
        schema=next(value.value for node in ast.walk(tree) if isinstance(node,ast.Dict) for key,value in zip(node.keys,node.values) if isinstance(key,ast.Constant) and key.value=='_config_version' and isinstance(value,ast.Constant))
        consent_tree=ast.parse((BASE/'builds'/version/'hermes_cli/observability/shared_metrics_consent.py').read_text())
        offer_version=next(ast.literal_eval(node.value) for node in consent_tree.body if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='OFFER_VERSION' for target in node.targets))
        defaults=json.loads((ROOT/'distribution/skill-defaults.json').read_text())
        settings={'telemetry':{'shared_metrics':{'enabled':False,'send':False,'offer_version':offer_version}},'_config_version':schema,'skills':{'disabled':defaults['disabled']},'model':{'provider':'boltzmann_models','default':'qwen','api_mode':'chat_completions'},
            'display':{'skin':'neon-theme','show_reasoning':False,'resume_exchanges':0,'resume_max_user_chars':0,'resume_max_assistant_chars':0,'resume_max_assistant_lines':0,'resume_show_tool_calls':False,'resume_show_events':False},
            'dashboard':{'theme':'sci-neon'},'plugins':{'enabled':['boltzmann'],'entries':{'boltzmann':{'settings':{'shared_inference':True}}}},'platform_toolsets':{'cli':['hermes-cli','boltzmann']},
            'terminal':{'backend':'local','cwd':str(home/'workspace')},
            'agent':{'show_reasoning':False},'compression':{'enabled':True},'auth':{'adopt_external_logins':False}}
        config.write_text(json.dumps(settings,indent=2)+'\n');config.chmod(0o600)
    (home/'workspace').mkdir(exist_ok=True)
    soul=home/'SOUL.md'
    if not soul.exists():shutil.copy2(ROOT/'distribution/branding/SOUL.md',soul)

def main():
    selected=json.loads((ROOT/'distribution/upstream.lock.yaml').read_text())['selected']
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    parser.add_argument('--runtime',choices=['baseline','candidate'],default=None)
    parser.add_argument('-p','--profile',default=None)
    parser.add_argument('--state-set',default=None)
    # Retain the prototype's old runtime-selection spelling without consuming native --version.
    incoming=list(sys.argv[1:])
    for index in range(len(incoming)-1):
        if incoming[index]=='--version' and incoming[index+1] in {'baseline','candidate'}:incoming[index]='--runtime'
    args,command=parser.parse_known_args(incoming)
    inherited=inherited_selection(os.environ) or {}
    args.runtime=args.runtime or inherited.get('runtime') or selected
    same_runtime=args.runtime==inherited.get('runtime')
    if args.state_set is None and same_runtime:args.state_set=inherited.get('state_set')
    args.profile=args.profile or (inherited.get('profile') if same_runtime and args.state_set==inherited.get('state_set') else None) or 'main'
    args.version=args.runtime
    if args.profile not in {'main','default'} and not (profile_path(data_root(args.version,args.state_set),args.profile)/'config.yaml').is_file():
        raise SystemExit('Unknown prototype profile. Use sci-prototype profile create NAME or /Create_profile.')
    home,env=environment(args.version,args.profile,args.state_set);initialize(home)
    exe=interpreter(args.version)
    if not exe.exists():raise SystemExit('Prototype environment is not built. See docs/IMPLEMENTATION.md.')
    if command[:1]==['--']:command=command[1:]
    if command[:1]==['--run-module']:
        if len(command)<2:raise SystemExit('Usage: sci-prototype --run-module MODULE [ARGS]')
        return subprocess.call([str(exe),'-m',*command[1:]],cwd=home/'workspace',env=env)
    recovered=recover_transition(home)
    if recovered:print('Recovered an interrupted view handoff at '+str(recovered)+'. No saved message was resent.',flush=True)
    view='main'
    while True:
        control=home/'sci-next-view.json'
        if control.exists():raise SystemExit('Unconsumed view transition exists. Inspect '+str(control)+' before relaunching.')
        child=['-m','science_layer.entry','--sci-view',view,*command]
        with subprocess.Popen([str(exe),*child],cwd=home/'workspace',env=env) as process:
            previous=signal.signal(signal.SIGTERM,lambda signum,frame:process.send_signal(signum) if process.poll() is None else None)
            try:result=process.wait()
            finally:signal.signal(signal.SIGTERM,previous)
        if not control.exists():return result
        request=json.loads(control.read_text());control.unlink()
        target=Path(request['home']).resolve()
        root=data_root(args.version,args.state_set)
        if target==root:profile='main'
        elif target.parent==root/'profiles':profile='profile:main' if target.name=='main' else target.name
        else:raise SystemExit('Refused unsafe view transition target.')
        home,env=environment(args.version,profile,args.state_set);initialize(home)
        view=request['view'];command=[]
        if request.get('session'):command+=['--resume',request['session']]
        if request.get('seed'):command+=['--sci-seed',request['seed']]

if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,OSError) as error:raise SystemExit('SCI prototype launcher stopped: '+str(error))
