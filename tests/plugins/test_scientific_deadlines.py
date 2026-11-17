"""Transport-owned polling waits remain serial and outlive generic tool deadlines."""
from types import SimpleNamespace
import json
from plugins.boltzmann import auth


def test_status_registration_owns_direct_and_bridged_deadline(science_home):
    from hermes_cli.plugins import discover_plugins,get_plugin_manager
    from tools.registry import registry
    from agent.tool_dispatch_helpers import _extend_tool_timeout,_peel_bridge_call,_plan_tool_batch_segments
    discover_plugins(force=True)
    manager=get_plugin_manager()
    entry=registry.get_entry('boltzmann_status',scope=manager.scope_key)
    assert entry.execution_timeout==0
    assert _extend_tool_timeout('boltzmann_status',420) is None
    assert _extend_tool_timeout('boltzmann_submit',420)==420
    name,args=_peel_bridge_call('tool_call',{'name':'boltzmann_status','arguments':{'job_name':'fixture','doc_id':'fixture'}})
    assert name=='boltzmann_status' and _extend_tool_timeout(name,420) is None
    call=SimpleNamespace(id='fixture',type='function',function=SimpleNamespace(name='tool_call',arguments=json.dumps({'name':name,'arguments':args})))
    assert all(kind=='sequential' for kind,_ in _plan_tool_batch_segments([call]))
