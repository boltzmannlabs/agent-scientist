"""Confirm workflow registration in the owning execution process after login."""
import json


def workflow_status():
    from tools.skills_tool import skill_view
    from .auth import available
    result=json.loads(skill_view('boltzmann:tools',preprocess=False))
    return {'authorized_locally':available(),'skill_available':result.get('success') is True,
            'error':result.get('error')}


def _gateway_workflow():
    from hermes_cli.gateway_connection import GatewayConnection
    connection=GatewayConnection()
    try:return connection.call('plugin.boltzmann.workflow.get')
    finally:connection.close()


def refresh_workflow():
    """Use native reload, leaving existing conversation prompts/toolsets frozen.

    The gateway already re-discovers locally during credential publication. It
    must not synchronously ask its own control socket to re-enter that loop.
    """
    from gateway.runtime_ownership import canonical_home,process_ownership
    from hermes_cli.gateway_runtime import discover_gateway_endpoint
    from hermes_cli.plugins_activation import reload_running_gateway
    from hermes_cli.gateway_client import GatewayClientError
    from .host import get_home
    home=get_home()
    if canonical_home(home) in process_ownership.homes:
        status=workflow_status()
    else:
        reply=reload_running_gateway()
        if reply is None and discover_gateway_endpoint(home).state=='absent':
            return ''  # No execution process yet; normal startup registers it.
        if not reply or not reply.get('reloaded'):
            return ('Your Boltzmann key is saved and authorized. The running gateway did not confirm '
                    'its workflow reload. Restart the SCI gateway when idle, then start /new; '
                    'do not enter the key again.')
        try:status=_gateway_workflow()
        except (GatewayClientError,OSError,ValueError):
            return ('Your Boltzmann key is saved and authorized. The running gateway cannot confirm '
                    'the workflow skill. Restart the SCI gateway when idle, then start /new; '
                    'reopening a terminal alone does not restart its gateway. No new key is needed.')
    if status.get('skill_available'):
        return ''
    reason=status.get('error') or 'workflow instructions are unavailable'
    return ('Boltzmann authentication succeeded, but workflow setup needs attention: '+str(reason)+
            '. Credentials are retained. Review the plugin/skill settings and reload the gateway; '
            'do not replace a working key to repair skill registration.')
