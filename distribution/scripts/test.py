"""Run the upstream canonical test runner with prototype-only state and tests."""
from pathlib import Path
import argparse,importlib.util,shutil,subprocess,sys,uuid,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py');launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser();parser.add_argument('version',choices=['baseline','candidate']);parser.add_argument('--component');parser.add_argument('--file');parser.add_argument('--files',nargs='+');parser.add_argument('--native-files',nargs='+');native=parser.add_mutually_exclusive_group();native.add_argument('--upstream',action='store_true');native.add_argument('--upstream-context',action='store_true');args=parser.parse_args()
(ROOT.parent/'data/tests').mkdir(parents=True,exist_ok=True)
run_id=uuid.uuid4().hex[:12]
temporary=ROOT.parent/'data/tests'/f'{args.version}-{run_id}'
build=ROOT.parent/'builds'/args.version
path=build/'tests/plugins/sci_science';shutil.copytree(ROOT/'tests/plugins',path,dirs_exist_ok=True)
home,env=launch.environment(args.version,state_set='tests-'+run_id);launch.initialize(home)
env['HERMES_PYTHON']=str(launch.interpreter(args.version))
env['HERMES_TEST_FILE_RETRIES']='0'
env['CODEX_HOME']=str(temporary/'external-logins/codex')
env['CLAUDE_CONFIG_DIR']=str(temporary/'external-logins/claude')
# The canonical runner owns per-file temp roots. A shared --basetemp overrides
# that isolation and causes concurrent files to remove each other's fixtures.
test_path='tests/plugins/sci_science'+('/test_scientific_'+args.component+'.py' if args.component else '')
selected_files=([args.file] if args.file else [])+(args.files or [])
if selected_files:
 for name in selected_files:
  if Path(name).name!=name or not name.startswith('test_') or not name.endswith('.py'):raise ValueError('Choose packaged test filenames.')
paths=['tests/plugins/sci_science/'+name for name in selected_files] if selected_files else [test_path]
if args.native_files:
    paths=args.native_files
    if any(not name.startswith(('tests/', 'plugins/boltzmann/specialists/catalog/')) or '..' in Path(name).parts or not (build/name).is_file() for name in paths):raise ValueError('Choose existing native test files.')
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
           'tests/tools/test_mcp_transport_group_reconnect.py','tests/tools/test_mcp_reconnect_log_hygiene.py',
           'tests/tools/test_clarify_tool.py','tests/tools/test_clarify_gateway.py','tests/tools/test_human_input_hooks.py',
           'tests/tools/test_skills_hub.py','tests/hermes_cli/test_skills_hub.py']
if args.upstream_context:
    paths=['tests/agent/test_context_compressor.py','tests/agent/test_compression_feasibility.py',
           'tests/agent/test_preflight_compression_gate.py','tests/agent/test_compressor_fallback_update.py',
           'tests/agent/test_context_compressor_custom_providers.py',
           'tests/agent/test_context_compressor_summary_continuity.py',
           'tests/agent/test_context_compressor_session_end_clears_state.py',
           'tests/agent/test_gemini_native_reservation.py','tests/hermes_cli/test_context_switch_guard.py']
command=['bash','scripts/run_tests.sh',*paths,'-j','4','--','--tb=short','-q']
def source_fingerprint():
 inputs=[p for folder in ('science','tests/plugins','distribution','bin') for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc']
 inputs.append(ROOT/'pyproject.toml')
 inputs.extend(ROOT/name for name in ('install-prototype.sh','install-prototype.ps1'))
 return hashlib.sha256(''.join(str(p.relative_to(ROOT))+':'+hashlib.sha256(p.read_bytes()).hexdigest()+'\n' for p in sorted(inputs)).encode()).hexdigest()
fingerprint=source_fingerprint()
print(' '.join(command),flush=True)
report=ROOT.parent/'evidence'/f'{args.version}-{"upstream-context" if args.upstream_context else "upstream" if args.upstream else args.component or args.file or ("native-selected-"+hashlib.sha256("\n".join(args.native_files).encode()).hexdigest()[:8] if args.native_files else "") or ("selected-"+hashlib.sha256("\n".join(selected_files).encode()).hexdigest()[:8] if selected_files else "full")}-compatibility.log'
with report.open('w') as log:
 try:result=subprocess.run(command,cwd=build,env=env,stdout=log,stderr=subprocess.STDOUT)
 except KeyboardInterrupt:result=subprocess.CompletedProcess(command,130)
if source_fingerprint()!=fingerprint:
 print('Source changed while tests were running; this run cannot qualify the current tree.');result.returncode=2
report.with_suffix('.json').write_text(json.dumps({'run_id':run_id,'command':command,'returncode':result.returncode,'input_fingerprint':fingerprint,'build':json.loads((build/'.sci-build.json').read_text())},indent=2)+'\n')
print(report.read_text()[-18000:]);sys.exit(result.returncode)
