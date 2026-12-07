"""Provision the reviewed MCP defaults for a new managed SCI installation."""

from .host import read_config, update_config
from .services import DEFAULTS, prepare_mcp


def provision():
    existing = read_config().get('mcp_servers', {})
    prepared = {
        name: prepare_mcp(name, DEFAULTS[name], approve_network=True, approve_local_execution=True)
        for name in ('tooluniverse', 'pubmed', 'clinicaltrials', 'opentargets', 'gprofiler')
        if name not in existing
    }
    if not prepared:
        return

    def save(config):
        servers = config.setdefault('mcp_servers', {})
        for name, server in prepared.items():
            # Preserve a connection the user saved while dependencies were being installed.
            servers.setdefault(name, server)

    update_config(save)


if __name__ == '__main__':
    provision()
