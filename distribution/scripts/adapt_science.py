"""One-time extraction transform, restricted to owned scientific files."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
replacements={
 'SCI_SESSION_':'HERMES_SESSION_', 'SCI_UI_SESSION_ID':'HERMES_UI_SESSION_ID',
 'from sci_constants import get_sci_home, profile_name_for_home, sci_home_key':'from .host import get_home, profile_name_for_home, home_key',
 'from sci_constants import get_sci_home, mkdir_under_sci_home':'from .host import get_home, mkdir_private',
 'from sci_constants import mkdir_under_sci_home':'from .host import mkdir_private',
 'from sci_constants import sci_home_key':'from .host import home_key',
 'from sci_constants import get_sci_home':'from .host import get_home',
 'from sci_cli.plugins_state import PluginState, _locked_plugin_state':'from .host import PluginState, storage_lock',
 'from sci_cli.plugins_state import PluginState':'from .host import PluginState',
 'get_sci_home()':'get_home()', 'sci_home_key()':'home_key()',
 'mkdir_under_sci_home(':'mkdir_private(', '_locked_plugin_state(':'storage_lock(',
 'from sci_state import SessionDB':'from hermes_state import SessionDB',
 'from sci_cli import _launchers':'from hermes_cli import _launchers',
 'from sci_cli.config import load_config':'from hermes_cli.config import load_config',
}
for path in (ROOT/'science/boltzmann').glob('*.py'):
 if path.name in {'onboarding.py','model_gateway.py','model_context.py','model_client.py','__init__.py'}:continue
 text=path.read_text()
 for old,new in replacements.items():text=text.replace(old,new)
 if path.name=='job_continuation.py':text=text.replace('from agent.specialist_policy import current_policy','from .specialists.policy import current_policy')
 if path.name=='model_response.py':text=text.replace('from agent.account_usage import AccountUsageSnapshot','from .account_snapshot import AccountUsageSnapshot')
 path.write_text(text)
(ROOT/'science/boltzmann/__init__.py').write_text('"""Boltzmann scientific integration; host registration is supplied by the runtime adapter."""\n')
