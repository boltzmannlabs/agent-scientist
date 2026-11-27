"""MCP credential/reconnect recovery over the native read-only handshake."""
from copy import deepcopy
from contextlib import contextmanager
from plugins.boltzmann import services
from plugins.boltzmann.host import get_home,profile_scope
from tools.mcp_tool_common import mcp_server_enabled


@contextmanager
def credential_scope(values):
    from agent.secret_scope import build_profile_secret_scope,set_secret_scope,reset_secret_scope
    token=set_secret_scope({**build_profile_secret_scope(get_home()),**values},profile_home=str(get_home()))
    try:yield
    finally:reset_secret_scope(token)


def credentials(ui,row,existing):
    values={}
    for secret in services.required_secrets(row):
        choices=(['Use existing key'] if existing.get(secret) else [])+['Enter new profile key','Remove service','Cancel']
        action=ui.choose(f'{row["name"]}: {secret} (hidden; private copy from this connection’s owning profile)',choices)
        if action=='Remove service':return None
        values[secret]=existing[secret] if action=='Use existing key' else ui.secret(secret,'New '+row['name']+' credential')
    return values


def _discover(ui,row,owner,values,old):
    name=row['name']
    ui.show(name+': '+row.get('destination','')+'. Connecting lists tools; selection grants only named tools. A local server runs executable code. ToolUniverse may download a shared managed runtime; it remains installed if later setup is cancelled.')
    ui.choose('Approve this connection/installation and read-only discovery?', ['Connect and discover','Cancel'])
    with profile_scope(owner),credential_scope(values):
        result=services.discover(name,approve_network=True,approve_local_execution=True)
    tools={t['name']:t['description'] for t in result['tools']}
    if not tools:raise ValueError('The connection returned no tools to select.')
    allowed=(old or {}).get('tools',{}).get('include',[])
    defaults=set(allowed) if isinstance(allowed,list) else set()
    while True:
        selected=ui.many(name+' individual tools',tools,defaults&set(tools))
        if selected:
            with profile_scope(owner):return services.reviewed_mcp(name,result['token'],selected)
        action=ui.choose('No MCP tools selected. Keep the draft or remove this connection?', ['Select tools','Remove service','Cancel'])
        if action=='Remove service':return None


def configure_mcp(ui, row, owner, old, *, reviewed=None):
    from agent.secret_scope import build_profile_secret_scope
    from hermes_cli.mcp_config import probe_failure_class
    from .skill_add import Cancelled
    existing=build_profile_secret_scope(owner)
    if reviewed is not None:
        existing = {**existing, **reviewed.get('secrets', {})}
    values=credentials(ui,row,existing)
    if values is None:return None
    # Keeping an unchanged connection is a configuration review, not a new
    # authentication claim. Replacement keys and disabled connections always probe.
    can_keep=(reviewed is None and old is not None and mcp_server_enabled(old)
              and all(existing.get(k)==v for k,v in values.items()))
    if can_keep and ui.choose(row['name']+': keep the current saved connection and permissions? This does not probe connectivity.',
        ['Keep current selection','Reconnect and edit tools','Cancel'])=='Keep current selection':
        raw=deepcopy(old);verification='Saved configuration retained; connection not probed'
    else:
        while True:
            try:raw=_discover(ui,row,owner,values,reviewed['config'] if reviewed is not None else old);break
            except Cancelled:raise
            except Exception as error:
                failure=probe_failure_class(error)
                # Probe errors may contain remote text or credentials. Classify
                # them using native exception metadata, never echo raw text.
                ui.show(f'{row["name"]}: MCP setup failed ({failure}). Reviewed selections are retained. No replacement credential/configuration was saved. Any approved managed software already installed remains available.')
                choices=['Retry connection']+(['Choose another credential'] if services.required_secrets(row) else [])+['Remove service','Cancel']
                action=ui.choose(row['name']+': setup failed. How should this draft continue?',choices)
                if action=='Remove service':return None
                if action=='Choose another credential':
                    values=credentials(ui,row,existing)
                    if values is None:return None
        if raw is None:return None
        verification='Connection verified; explicit discovered tool selection'
    return {'kind':'mcp','name':row['name'],'config':raw,'secrets':values,'verified':True,
            'verification':verification,'toolsets':['mcp-'+row['name']]}
