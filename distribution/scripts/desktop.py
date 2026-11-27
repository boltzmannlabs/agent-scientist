"""Prepare, build, test and launch a pinned native desktop with SCI extensions."""
from pathlib import Path
import argparse,importlib.util,json,os,shutil,subprocess,sys
from desktop_branding import apply as apply_branding
from desktop_paths import electron_executable,link_dependencies
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT.parent
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py')
launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('action',choices=['prepare','install','build','check','test','run'])
parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate')
parser.add_argument('--state-set')
parser.add_argument('--test-display',help='Use an isolated Xvfb display for qualification, never the normal desktop sandbox.')
parser.add_argument('--debug-port',type=int)
args=parser.parse_args()
build=BASE/'builds'/args.runtime;prepared=ROOT/'ui'/('native' if args.runtime=='candidate' else 'native-baseline');out=build/'sci-desktop'
metadata=json.loads((build/'.sci-build.json').read_text())
frontend_manager='pnpm' if (build/'pnpm-lock.yaml').exists() else 'npm'
if args.action=='prepare':
    for part in ['apps/desktop','apps/shared','scripts/build','tests/fixtures']:
        shutil.copytree(build/part,prepared/part,dirs_exist_ok=True,ignore=shutil.ignore_patterns('node_modules','dist','__pycache__'))
    shutil.copy2(build/'README.md',prepared/'README.md')
    (prepared/'pm').mkdir(exist_ok=True)
    shutil.copy2(build/'pm/lock.json',prepared/'pm/lock.json')
    for name in ('package.json','pnpm-lock.yaml' if (build/'pnpm-lock.yaml').exists() else 'package-lock.json'):shutil.copy2(build/name,prepared/name)
    if (build/'pnpm-workspace.yaml').is_file():
        # Keep native supply-chain rules, overrides and the no-auto-install policy.
        _,parse_env=launch.environment(args.runtime,state_set='desktop-bootstrap')
        code=('import hermes_yaml as yaml;from pathlib import Path;'
            'data=yaml.safe_load(Path('+repr(str(build/'pnpm-workspace.yaml'))+').read_text());'
            'data["packages"]=["apps/desktop","apps/shared"];'
            'data["storeDir"]="../../../cache/pnpm-store";print(yaml.safe_dump(data,sort_keys=False))')
        workspace=subprocess.check_output([str(launch.interpreter(args.runtime)),'-c',code],cwd=build,env=parse_env,text=True)
    else:
        workspace='packages:\n  - apps/desktop\n  - apps/shared\n\nstoreDir: ../../../cache/pnpm-store\n'
    (prepared/'pnpm-workspace.yaml').write_text(workspace)

    (prepared/'.sci-native.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print('Prepared complete native desktop from '+metadata['commit'])
    raise SystemExit(0)
source=prepared/'apps/desktop'
if not source.exists():raise SystemExit('Prepare the selected native workspace first.')
stamp=prepared/'.sci-native.json'
if stamp.exists() and json.loads(stamp.read_text())['commit']!=metadata['commit']:
    raise SystemExit('The prepared native workspace belongs to another pin. Archive it and prepare this pin before building.')
apply_branding(ROOT,build,prepared)
scientific=source/'src/plugins/boltzmann';scientific.mkdir(parents=True,exist_ok=True)
for name in ('plugin.js','plugin.test.tsx','plugin.d.ts'):
    shutil.copy2(ROOT/'science/integrations/hermes/desktop'/name,scientific/name)
for path,target in [(build/'apps/desktop/node_modules',source/'node_modules'),(build/'node_modules',prepared/'node_modules')]:
    link_dependencies(path,target)
home,env=launch.environment(args.runtime,state_set=args.state_set)
env.update(HERMES_RUNTIME_DIR=str(launch.manager_runtime('candidate')),XDG_CACHE_HOME=str(BASE/'cache'),
    electron_config_cache=str(BASE/'cache/electron'),npm_config_devdir=str(BASE/'cache/electron-headers'),npm_config_cache=str(BASE/'cache/npm'))
if args.action=='run':
    launch.initialize(home)
    executable=electron_executable(source if frontend_manager=='pnpm' else prepared,sys.platform)
    if not executable.exists() or not (out/'dist/index.html').exists():
        raise SystemExit('Run desktop.py install, check and build before launching.')
    env.update(HERMES_DESKTOP_USER_DATA_DIR=str(home/'desktop'),HERMES_DESKTOP_HERMES_ROOT=str(build),
        HERMES_DESKTOP_PYTHON=str(launch.interpreter(args.runtime)),HERMES_DESKTOP_IGNORE_EXISTING='1')
    for name in ('DISPLAY','WAYLAND_DISPLAY','XAUTHORITY','DBUS_SESSION_BUS_ADDRESS','XDG_SESSION_TYPE'):
        if name in os.environ:env[name]=os.environ[name]
    if env.get('WAYLAND_DISPLAY') and not env['WAYLAND_DISPLAY'].startswith('/') and os.environ.get('XDG_RUNTIME_DIR'):
        env['WAYLAND_DISPLAY']=str(Path(os.environ['XDG_RUNTIME_DIR'])/env['WAYLAND_DISPLAY'])
    command=[str(executable)]
    if args.test_display:
        if sys.platform!='linux':raise SystemExit('The Xvfb qualification display is supported only on Linux.')
        if not args.state_set:raise SystemExit('Qualification display requires a dedicated --state-set.')
        env['DISPLAY']=args.test_display
        command+=['--no-sandbox','--ozone-platform=x11','--disable-gpu']
    else:
        from desktop_sandbox import launch_flags
        command+=launch_flags(executable,out,env)
    if args.debug_port:command+=['--remote-debugging-address=127.0.0.1','--remote-debugging-port='+str(args.debug_port)]
    command.append(str(out))
    print('Agent Scientist desktop · prototype home: '+str(home),flush=True)
    raise SystemExit(subprocess.run(command,cwd=out,env=env).returncode)
manifest=json.loads((source/'package.json').read_text())
commands={
    'install':[(['pnpm','install','--no-frozen-lockfile','--ignore-scripts'] if frontend_manager=='pnpm' else ['npm','ci','--workspace','apps/desktop','--workspace','apps/shared','--include-workspace-root','--ignore-scripts','--no-audit','--no-fund']),
        ['node',str((source if frontend_manager=='pnpm' else prepared)/'node_modules/electron/install.js')],
        ['pnpm','--filter','hermes','exec','electron-rebuild','--force','--only','node-pty','--version',manifest['devDependencies']['electron']]],
    'build':[['pnpm','--filter','hermes','exec','vite','build','--outDir',str(out/'dist')],
        ['node',str(source/'scripts/bundle-electron-main.mjs'),'--source',str(prepared),'--out',str(out/'dist'),'--dev']],
    'check':[['pnpm','--filter','hermes','exec','tsc','-p','tsconfig.json','--noEmit']],
    'test':[['pnpm','--filter','hermes','exec','vitest','run','src/plugins/boltzmann/plugin.test.tsx',
        'src/components/onboarding/skip-gate.test.tsx','src/themes/backend-sync.test.ts']]}
code='import pm\nr=pm.ensure("pnpm",explicit=True)\n'
for command in commands[args.action]:
    if frontend_manager=='npm' and command[:4]==['pnpm','--filter','hermes','exec']:
        command=['npm','exec','--workspace','apps/desktop','--',*command[4:]]
    code+=f'r.run({command!r},cwd={str(prepared)!r},check=True)\n'
report=BASE/'evidence'/f'{args.runtime}-desktop-{args.action}.log'
with report.open('w') as log:
    # Build tooling is owned by the candidate PM; the older runtime did not register pnpm.
    tool_env=dict(env, PYTHONPATH=str(BASE/'builds/candidate'))
    result=subprocess.run([str(launch.interpreter('candidate')),'-c',code],cwd=BASE/'builds/candidate',env=tool_env,stdout=log,stderr=subprocess.STDOUT)
print(report.read_text()[-6000:])
if result.returncode:raise SystemExit(result.returncode)
if args.action=='build':
    shutil.copy2(ROOT/'distribution/branding/desktop-product.cjs',out/'product-identity.cjs')
    shutil.copytree(ROOT/'distribution/branding/desktop-icons',out/'assets',dirs_exist_ok=True)
    link_dependencies(out/'node_modules',(source if frontend_manager=='pnpm' else prepared)/'node_modules')
    (out/'package.json').write_text(json.dumps({'name':'agent-scientist-prototype','version':metadata['distribution_version'],
        'productName':'Agent Scientist','author':'Boltzmann Labs','type':'module','main':'dist/electron-main.mjs'},indent=2)+'\n')
    print('SCI desktop assembled at '+str(out))
