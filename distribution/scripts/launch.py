"""Run an assembled SCI prototype with a clean environment and explicit state roots."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,sys,signal,time,uuid
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT.parent
_linked_release = None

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

def _installed_release_info():
    if _linked_release is not None:
        return _linked_release, _linked_release.get('home', Path.home() / '.agentsci')
    for marker_name, home_name in (('.sci-release.json', '.sci'), ('.agsci-release.json', '.agentsci')):
        marker = BASE / marker_name
        if not marker.exists():
            continue
        home = Path.home() / home_name
        if (BASE.parent != home / 'runtime' / 'releases'
                or any(path.is_symlink() for path in (marker, BASE, BASE.parent, BASE.parent.parent, home))):
            raise ValueError('The Agent Scientist release is outside its managed installation.')
        release = json.loads(marker.read_text(encoding='utf-8'))
        if (not isinstance(release, dict) or release.get('runtime') not in ('candidate', 'baseline')
                or release.get('surface') not in ('cli', 'web', 'desktop')):
            raise ValueError('Invalid Agent Scientist release manifest.')
        return release, home
    return None, None


def installed_release():
    release, _ = _installed_release_info()
    return release


def installed_home():
    _, home = _installed_release_info()
    return home


def persistent_cache():
    """Caches that survive release swaps on managed installs: the heavy downloads
    (Python wheels, node modules) must not repeat because a release directory changed."""
    home = installed_home() or _managed_home_by_layout()
    return home / 'cache' if home else BASE / 'cache'


def _managed_home_by_layout():
    """The managed home a release belongs to while it is still being built.

    A release is registered by its marker only after its build has finished, so
    ``installed_home()`` sees nothing during that build. The layout is enough
    evidence then: ``<home>/runtime/releases/<id>`` directly under the user.
    """
    releases = BASE.parent
    home = releases.parent.parent
    if (releases.name == 'releases' and releases.parent.name == 'runtime'
            and home.name in {'.sci', '.agentsci'} and home.parent == Path.home().resolve()
            and not any(path.is_symlink() for path in (BASE, releases, releases.parent, home))):
        return home
    return None


# Seconds the package tool waits on one PyPI request. Its 30s default failed whole
# updates whenever PyPI answered slowly: a small index page can stall for minutes.
PACKAGE_HTTP_TIMEOUT = '300'


def runtime_for_home(home):
    home = Path(home)
    if (root := installed_home()) and home.is_relative_to(root) and not home.is_relative_to(BASE/'data'):
        return installed_release()['runtime']
    parts=Path(home).relative_to(BASE/'data').parts
    if len(parts)>1 and parts[1] in {'baseline','candidate'}:return parts[1]
    if parts and parts[0] in {'baseline','candidate'}:return parts[0]
    return json.loads((ROOT/'distribution/upstream.lock.yaml').read_text())['selected']

def data_root(version,state_set=None):
    if state_set is None and (home := installed_home()):
        if version != installed_release()['runtime']:
            cmd = 'sci' if home.name == '.sci' else 'agsci'
            raise ValueError(f'This {cmd} installation owns a single Hermes runtime.')
        return home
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
    if (data := installed_home()) and (owner == data or owner.parent == data/'profiles'):
        profile = 'main' if owner == data else 'profile:main' if owner.name == 'main' else owner.name
        return {'runtime': version, 'state_set': None, 'profile': profile}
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
    archive=home/'view-recovery';archive.mkdir(exist_ok=True) if os.name=='nt' else archive.mkdir(exist_ok=True,mode=0o700)
    if archive.is_symlink():raise ValueError('Unsafe view recovery directory.')
    destination=archive/f'{time.time_ns()}.json'
    os.replace(path,destination)
    if os.name!='nt':destination.chmod(0o600)
    return destination


def checked_state_path(path):
    path=Path(path)
    root = BASE / 'data'
    if not path.is_relative_to(root):
        root = installed_home()
    if root is None or not path.is_relative_to(root) or '..' in path.parts:
        raise ValueError('State must remain under the owning Agent Scientist home.')
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ValueError('Agent Scientist state directories cannot use symbolic links.')
        if component == root:
            break
    return path


def environment(version,profile='main',state_set=None,*,generation=None):
    data=checked_state_path(data_root(version,state_set))
    home=checked_state_path(profile_path(data,profile))
    if home!=data and not (data/'config.yaml').exists():
        data.mkdir(parents=True,exist_ok=True) if os.name=='nt' else data.mkdir(parents=True,exist_ok=True,mode=0o700);initialize(data)
    home.mkdir(parents=True,exist_ok=True) if os.name=='nt' else home.mkdir(parents=True,exist_ok=True,mode=0o700)
    runtime=data/'.runtime'
    runtime.mkdir(parents=True,exist_ok=True) if os.name=='nt' else runtime.mkdir(parents=True,exist_ok=True,mode=0o700)
    allowed={'HOME','USER','LOGNAME','USERNAME','TERM','COLORTERM','PROMPT_TOOLKIT_COLOR_DEPTH','TERM_PROGRAM','SSH_CONNECTION','SSH_CLIENT','SSH_TTY','NO_COLOR','LANG','TZ','SYSTEMROOT','USERPROFILE','LOCALAPPDATA','APPDATA','PROGRAMDATA','PROGRAMFILES','PROGRAMFILES(X86)','COMSPEC','PATHEXT','WINDIR','TEMP','TMP','HOMEDRIVE','HOMEPATH','CODEX_HOME'}
    env={key:val for key,val in os.environ.items() if key.upper() in allowed}
    managed_root=installed_home()
    managed_bin=(managed_root/'bin' if os.name=='nt' and managed_root else (Path.home()/'.sci/bin' if os.name=='nt' else Path.home()/'.local/bin'))
    path_parts=[str(ROOT/'bin'),str(interpreter(version).parent)]
    if managed_bin.is_dir():
        path_parts.append(str(managed_bin))
    if os.environ.get('PATH'):
        path_parts.append(os.environ['PATH'])
    env.update(HERMES_HOME=str(home),SCI_TRANSITION_HOME=str(home),HERMES_DESKTOP_USER_DATA_DIR=str(home/'desktop'),HERMES_RUNTIME_DIR=str(manager_runtime(version)),
        HERMES_INSTALL_ROOT=str(BASE/'builds'/version),XDG_CACHE_HOME=str(persistent_cache()/version),
        HERMES_GATEWAY_LOCK_DIR=str(runtime/'gateway-locks'),XDG_RUNTIME_DIR=str(runtime),
        XDG_STATE_HOME=str(data/'.state'),XDG_CONFIG_HOME=str(data/'.config'),XDG_DATA_HOME=str(data/'.data'),
        PYTHONPYCACHEPREFIX=str(persistent_cache()/version/'pycache'),PYTHONNOUSERSITE='1',
        PYTHONUTF8='1',PYTHONIOENCODING='utf-8',PYTHONUNBUFFERED='1',
        PATH=os.pathsep.join(path_parts),
        PYTHONPATH=str(BASE/'builds'/version),HERMES_WEB_DIST=str(BASE/'builds'/version/'sci-web-dist'),TZ='UTC',
        SCI_COMMAND_NAME='sci',API_SERVER_PORT=os.environ.get('API_SERVER_PORT','8652'))
    if _linked_release is not None:
        env['AGSCI_LINKED_CHECKOUT'] = str(ROOT)
        if generation is not None:
            env['AGSCI_RUNTIME_GENERATION'] = generation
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
        # Seed bundled SCI skills at their canonical nested destinations (matching
        # Hermes's tools/skills_sync.py) so sync_skills adopts them into
        # .bundled_manifest instead of creating flat vs nested duplicates.
        source=ROOT/'science/skills'
        for skill in source.rglob('SKILL.md'):
            destination=home/'skills'/'sci-science'/skill.parent.relative_to(source)
            if not destination.exists():
                destination.parent.mkdir(parents=True,exist_ok=True)
                try:shutil.copytree(skill.parent,destination,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
                except FileExistsError:pass  # a concurrent first launch seeded the same skill
        import ast
        version=runtime_for_home(home)
        overlays=json.loads((BASE/'builds'/version/'.sci-skill-overlays.json').read_text())
        for row in overlays['installed']:
            destination=home/row['path']
            if not destination.exists():
                destination.parent.mkdir(parents=True,exist_ok=True)
                shutil.copytree(BASE/'builds'/version/row['path'],destination,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        tree=ast.parse((BASE/'builds'/version/'hermes_cli/config_defaults.py').read_text(encoding='utf-8'))
        schema=next(value.value for node in ast.walk(tree) if isinstance(node,ast.Dict) for key,value in zip(node.keys,node.values) if isinstance(key,ast.Constant) and key.value=='_config_version' and isinstance(value,ast.Constant))
        consent_tree=ast.parse((BASE/'builds'/version/'hermes_cli/observability/shared_metrics_consent.py').read_text(encoding='utf-8'))
        offer_version=next(ast.literal_eval(node.value) for node in consent_tree.body if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='OFFER_VERSION' for target in node.targets))
        defaults=json.loads((ROOT/'distribution/skill-defaults.json').read_text())
        settings={'telemetry':{'shared_metrics':{'enabled':False,'send':False,'offer_version':offer_version}},'_config_version':schema,'skills':{'disabled':defaults['disabled']},'model':{'provider':'boltzmann_models','default':'inkling','api_mode':'chat_completions'},
            'display':{'skin':'neon-theme','show_reasoning':False,'resume_exchanges':0,'resume_max_user_chars':0,'resume_max_assistant_chars':0,'resume_max_assistant_lines':0,'resume_show_tool_calls':False,'resume_show_events':False},
            'dashboard':{'theme':'sci-neon'},'plugins':{'enabled':['boltzmann','persistent_mode'],'entries':{'boltzmann':{'settings':{'shared_inference':True}}}},'platform_toolsets':{'cli':['hermes-cli','boltzmann','persistent_mode']},
            'terminal':{'backend':'local','cwd':str(home/'workspace')},
            'agent':{'show_reasoning':False,'clarify_timeout':3600},'compression':{'enabled':True},'auth':{'adopt_external_logins':False}}
        # Recreating a lost config must not opt historical chats into deletion.
        if not (home/'state.db').exists():
            settings['sessions']=json.loads((ROOT/'science/boltzmann/session-defaults.json').read_text())
        config.write_text(json.dumps(settings,indent=2)+'\n');config.chmod(0o600)
    (home/'workspace').mkdir(exist_ok=True)
    soul=home/'SOUL.md'
    if not soul.exists():shutil.copy2(ROOT/'distribution/branding/SOUL.md',soul)

def main():
    global _linked_release
    from checkout_runtime import checkout_link, refresh, uses_installed_state

    link = checkout_link(ROOT)
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    parser.add_argument('--runtime',choices=['baseline','candidate'],default=None)
    parser.add_argument('-p','--profile',default=None)
    parser.add_argument('--state-set',default=None)
    parser.add_argument('--no-daemon',action='store_true')
    parser.add_argument('--linked-agsci', action='store_true', help=argparse.SUPPRESS)
    # Retain the prototype's old runtime-selection spelling without consuming native --version.
    incoming=list(sys.argv[1:])
    for index in range(len(incoming)-1):
        if incoming[index]=='--version' and incoming[index+1] in {'baseline','candidate'}:incoming[index]='--runtime'
    args,command=parser.parse_known_args(incoming)
    pinned = json.loads((ROOT/'distribution/upstream.lock.yaml').read_text())['selected']
    state_alias = uses_installed_state(link, args.state_set, args.runtime, pinned)
    if state_alias:
        args.state_set = None
    inherit_link = (args.state_set is None and args.runtime in (None, pinned)
                    and os.environ.get('AGSCI_LINKED_CHECKOUT') == str(ROOT))
    if args.linked_agsci or inherit_link or state_alias:
        if link is None:
            raise ValueError('The Agent Scientist checkout link is missing or points elsewhere.')
        _linked_release = {'runtime': pinned, 'surface': link['surface'], 'home': Path(link['home'])}
    release = installed_release()
    selected = release['runtime'] if release else pinned
    inherited=inherited_selection(os.environ) or {}
    if release and inherited.get('state_set') is not None:
        inherited = {}
    args.runtime=args.runtime or inherited.get('runtime') or selected
    same_runtime=args.runtime==inherited.get('runtime')
    if args.state_set is None and same_runtime:args.state_set=inherited.get('state_set')
    args.profile=args.profile or (inherited.get('profile') if same_runtime and args.state_set==inherited.get('state_set') else None) or 'main'
    args.version=args.runtime
    if release and (args.state_set is not None or args.runtime != selected):
        raise ValueError('Use sci-prototype for development state sets and alternate Hermes pins.')
    generation = None
    if link is not None:
        dashboard = command[:1] == ['dashboard']
        generation = refresh(ROOT, args.runtime, web=dashboard and link['surface'] != 'cli')
    if args.profile not in {'main','default'} and not (profile_path(data_root(args.version,args.state_set),args.profile)/'config.yaml').is_file():
        home_root = installed_home()
        name = ('sci' if home_root and home_root.name == '.sci' else 'agsci') if release else 'sci-prototype'
        raise SystemExit(f'Unknown profile. Use {name} profile create NAME or /Create_profile.')
    home,env=environment(args.version,args.profile,args.state_set,generation=generation);initialize(home)
    exe=interpreter(args.version)
    if not exe.exists():raise SystemExit('Prototype environment is not built. See docs/IMPLEMENTATION.md.')
    if command[:1]==['--']:command=command[1:]
    if release and command[:1] == ['update']:
        # The managed self-update: pull the recorded source and run its installer.
        return subprocess.call([sys.executable, str(ROOT / 'distribution/scripts/update_managed.py'),
                                *command[1:]], cwd=home)
    if release and command == ['desktop']:
        if release['surface'] != 'desktop':
            raise ValueError('This installation does not include the desktop surface.')
        if args.profile not in {'main', 'default'}:
            raise ValueError('Open the desktop from main and select your profile inside it.')
        return subprocess.call([sys.executable, str(ROOT/'distribution/scripts/desktop.py'),
                                'run', '--runtime', selected])
    if release and command[:2] == ['profile', 'create'] and '--no-alias' not in command:
        command.append('--no-alias')
    if release and command[:1] == ['dashboard']:
        if release['surface'] == 'cli':
            raise ValueError('This installation does not include the web dashboard.')
        if not any(arg == '--port' or arg.startswith('--port=') for arg in command[1:]):
            command.extend(['--port', '9129'])
    if command[:1]==['--run-module']:
        if len(command)<2:raise SystemExit('Usage: sci-prototype --run-module MODULE [ARGS]')
        aliases={'agri_tool':'science_layer.agri','reaction_draw':'science_layer.reaction_draw','cheme':'science_layer.cheme'}
        module=aliases.get(command[1],command[1])
        return subprocess.call([str(exe),'-m',module,*command[2:]],cwd=home/'workspace',env=env)
    recovered=recover_transition(home)
    if recovered:print('Recovered an interrupted view handoff at '+str(recovered)+'. No saved message was resent.',flush=True)
    view='main'
    transition_id=uuid.uuid4().hex
    while True:
        control=home/f'sci-next-view-{transition_id}.json'
        if control.exists():raise SystemExit('Unconsumed view transition exists. Inspect '+str(control)+' before relaunching.')
        child=['-m','science_layer.entry','--sci-view',view,'--sci-transition-id',transition_id,*command]
        if args.no_daemon:child.append('--sci-no-daemon')
        with subprocess.Popen([str(exe),*child],cwd=home/'workspace',env=env) as process:
            previous=signal.signal(signal.SIGTERM,lambda signum,frame:process.send_signal(signum) if process.poll() is None else None)
            try:result=wait_for_child(process)
            finally:signal.signal(signal.SIGTERM,previous)
        if not control.exists():
            update_request=home/'sci-update-request.json'
            if update_request.is_file() and release:
                update_request.unlink()
                print('Updating Agent Scientist from source (this may take a while) ...',flush=True)
                code=subprocess.call([sys.executable,str(ROOT/'distribution/scripts/update_managed.py'),'--yes'],cwd=home)
                if code==0:
                    print('Update complete. Restarting on the new release ...',flush=True)
                    shim=(installed_home() or Path.home()/'.sci')/'bin'/'sci_dispatch.py'
                    if os.name == 'nt':
                        signal.signal(signal.SIGINT, lambda *_: None)
                        return subprocess.call([sys.executable, '-I', str(shim), *sys.argv[1:]])
                    os.execv(sys.executable,[sys.executable,'-I',str(shim),*sys.argv[1:]])
                print('Update failed; the previous release is still selected.',flush=True)
                return code or 1
            return result
        request=json.loads(control.read_text());control.unlink()
        target=Path(request['home']).resolve()
        root=data_root(args.version,args.state_set)
        if target==root:profile='main'
        elif target.parent==root/'profiles':profile='profile:main' if target.name=='main' else target.name
        else:raise SystemExit('Refused unsafe view transition target.')
        home,env=environment(args.version,profile,args.state_set,generation=generation);initialize(home)
        view=request['view'];command=[]
        if request.get('session'):command+=['--resume',request['session']]
        if request.get('seed'):command+=['--sci-seed',request['seed']]
        if move:=request.get('move'):
            command+=['--sci-move-worker',move['worker']]
            if move.get('viewer'):command+=['--sci-move-viewer',move['viewer']]


def wait_for_child(process):
    if os.name != 'posix' or not sys.stdin.isatty():
        return process.wait()
    while True:
        try:
            _, status = os.waitpid(process.pid, os.WUNTRACED)
        except ChildProcessError:
            # The signal forwarder may have already observed a child exit.
            return process.wait()
        if not os.WIFSTOPPED(status):
            process.returncode = os.waitstatus_to_exitcode(status)
            return process.returncode
        # The shell tracks the launcher, so it must also stop before handing
        # back the prompt. Its fg command continues the launcher and viewer.
        os.kill(os.getpid(), signal.SIGSTOP)


if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,OSError,subprocess.CalledProcessError) as error:
        raise SystemExit('Agent Scientist launcher stopped: '+str(error))
