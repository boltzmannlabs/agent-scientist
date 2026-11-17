"""A standalone native setup probe must not validate another saved configuration."""
from types import SimpleNamespace
from plugins.boltzmann.host import update_config


def test_probe_claim_freezes_configuration_before_connecting(science_home,monkeypatch):
    from hermes_cli.mcp_config import _probe_single_server
    from tools import mcp_tool,mcp_tool_discovery
    raw={'url':'https://fixture.example/reviewed','enabled':True}
    saved={'url':'https://fixture.example/saved','enabled':True}
    update_config(lambda cfg:cfg.update(mcp_servers={'controlled':saved}))
    observed=[]
    async def connect(name,config):
        task=mcp_tool.MCPServerTask(name)
        task._config=config
        mcp_tool._connect_server_claim.get()(task)
        observed.append(task._refresh_remote_config(config))
        task._tools=[SimpleNamespace(name='approved',description='Reviewed tool')]
        return task
    monkeypatch.setattr(mcp_tool_discovery,'_connect_server',connect)
    assert _probe_single_server('controlled',raw,connect_timeout=1)==[('approved','Reviewed tool')]
    assert len(observed)==1 and observed[0]['url']==raw['url'],'A probe must not adopt a saved key/URL while checking a replacement.'


def test_long_lived_native_connection_still_refreshes_saved_configuration(science_home):
    from tools.mcp_tool import MCPServerTask
    old={'url':'https://fixture.example/old','enabled':True}
    new={'url':'https://fixture.example/new','enabled':True}
    update_config(lambda cfg:cfg.update(mcp_servers={'controlled':new}))
    server=MCPServerTask('controlled');server._config=old
    assert server._refresh_remote_config(old)['url']==new['url']
