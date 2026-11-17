"""Run the upstream canonical test runner with prototype-only state and tests."""
from pathlib import Path
import argparse,importlib.util,shutil,subprocess,sys,uuid,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py');launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser();parser.add_argument('version',choices=['baseline','candidate']);parser.add_argument('--component');parser.add_argument('--file');parser.add_argument('--upstream',action='store_true');args=parser.parse_args()
(ROOT.parent/'data/tests').mkdir(parents=True,exist_ok=True)
run_id=uuid.uuid4().hex[:12]
temporary=ROOT.parent/'data/tests'/f'{args.version}-{run_id}'
build=ROOT.parent/'builds'/args.version
path=build/'tests/plugins/sci_science';shutil.copytree(ROOT/'tests/plugins',path,dirs_exist_ok=True)
home,env=launch.environment(args.version);launch.initialize(home)
env['HERMES_PYTHON']=str(launch.interpreter(args.version))
env['HERMES_TEST_FILE_RETRIES']='0';env['PYTEST_ADDOPTS']='--basetemp='+str(temporary)
env['CODEX_HOME']=str(ROOT.parent/'data/tests/external-logins/codex')
env['CLAUDE_CONFIG_DIR']=str(ROOT.parent/'data/tests/external-logins/claude')
# The canonical runner clears PYTEST_ADDOPTS; pass the base temp as an explicit flag.
test_path='tests/plugins/sci_science'+('/test_scientific_'+args.component+'.py' if args.component else '')
if args.file:
 if Path(args.file).name!=args.file or not args.file.startswith('test_') or not args.file.endswith('.py'):raise ValueError('Choose a packaged test filename.')
 test_path='tests/plugins/sci_science/'+args.file
paths=[test_path]
if args.upstream:
    paths=['tests/hermes_cli/test_resume_display.py','tests/hermes_cli/test_banner.py',
           'tests/agent/test_sequential_tool_timeout.py','tests/agent/test_tool_dispatch_helpers.py',
           'tests/hermes_cli/test_gateway_session_store.py',
           'tests/hermes_cli/test_runtime_provider_resolution.py','tests/hermes_cli/test_runtime_provider_late_binding.py',
           'tests/hermes_cli/test_auth_codex_provider.py','tests/hermes_cli/test_auth_commands.py',
           'tests/hermes_cli/test_inventory.py','tests/agent/test_auxiliary_client_cache_follows_credential.py',
           'tests/hermes_cli/test_config_effective.py','tests/hermes_cli/test_config_env_expansion.py',
           'tests/hermes_cli/test_gateway_connection_reconnect.py','tests/hermes_cli/test_gateway_connection_command_socket.py',
           'tests/gateway/test_session_plugin_rpc.py','tests/hermes_cli/test_plugin_host_session_rpc.py',
           'tests/tools/test_registry.py','tests/tools/test_tool_search.py',
           'tests/hermes_cli/test_gui_uninstall.py','tests/hermes_cli/test_data_uninstall.py',
           'tests/hermes_cli/test_steward_detection.py','tests/hermes_cli/test_uninstall_gui_userdata.py',
           'tests/hermes_cli/test_mcp_config.py','tests/hermes_cli/test_mcp_probe_redaction.py',
           'tests/hermes_cli/test_mcp_login_window.py','tests/tools/test_mcp_probe.py',
           'tests/tools/test_mcp_config_change_rebind.py','tests/tools/test_mcp_reconnect_retry_reset.py',
           'tests/tools/test_mcp_transport_group_reconnect.py','tests/tools/test_mcp_reconnect_log_hygiene.py']
command=['bash','scripts/run_tests.sh',*paths,'-j','1','--','--basetemp='+str(temporary),'--tb=short','-q']
def source_fingerprint():
 inputs=[p for folder in ('science','tests/plugins','distribution','bin') for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc']
 inputs.append(ROOT/'pyproject.toml')
 inputs.extend(ROOT/name for name in ('install-prototype.sh','install-prototype.ps1'))
 return hashlib.sha256(''.join(str(p.relative_to(ROOT))+':'+hashlib.sha256(p.read_bytes()).hexdigest()+'\n' for p in sorted(inputs)).encode()).hexdigest()
fingerprint=source_fingerprint()
print(' '.join(command),flush=True)
report=ROOT.parent/'evidence'/f'{args.version}-{"upstream" if args.upstream else args.component or args.file or "full"}-compatibility.log'
with report.open('w') as log:
 result=subprocess.run(command,cwd=build,env=env,stdout=log,stderr=subprocess.STDOUT)
if source_fingerprint()!=fingerprint:
 print('Source changed while tests were running; this run cannot qualify the current tree.');result.returncode=2
report.with_suffix('.json').write_text(json.dumps({'run_id':run_id,'command':command,'returncode':result.returncode,'input_fingerprint':fingerprint,'build':json.loads((build/'.sci-build.json').read_text())},indent=2)+'\n')
print(report.read_text()[-18000:]);sys.exit(result.returncode)
