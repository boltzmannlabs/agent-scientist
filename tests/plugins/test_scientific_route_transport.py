"""The pinned MCP 2.0 backend discovers the actual MCP 2.3 Boltzmann server over stdio."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from plugins.boltzmann.host import prototype_root


@pytest.mark.platforms("linux")
def test_isolated_backend_talks_to_native_public_server_without_remote_actions(
    science_home,
):
    source = (
        Path(__import__("plugins.boltzmann.host", fromlist=["x"]).__file__)
        .resolve()
        .parents[2]
    )
    distribution = (prototype_root() / "distribution").resolve()
    backend_file = distribution.parent / "cache/subagent-support/backend-python.txt"
    assert backend_file.is_file(), (
        "Prepare the reviewed backend with distribution/scripts/prepare_subagent_checks.py --backend."
    )
    backend = Path(backend_file.read_text())
    server = science_home / "server"
    directory = server / "plugins/boltzmann"
    directory.mkdir(parents=True)
    (server / "plugins/__init__.py").write_text(
        "__path__.append(" + repr(str(source / "plugins")) + ")"
    )
    (directory / "__init__.py").write_text(
        "__path__.append(" + repr(str(source / "plugins/boltzmann")) + ")"
    )
    actual = source / "plugins/boltzmann/boltzmann_mcp_server.py"
    # Only startup authorization is controlled; transport, public definitions and SDKs are real.
    wrapper = """import sys,importlib.util
sys.path.insert(0,BUILD)
import requests,httpx
def blocked(*a,**k):raise AssertionError('No remote operations in the stdio fixture')
requests.adapters.HTTPAdapter.send=blocked
httpx.HTTPTransport.handle_request=blocked
spec=importlib.util.spec_from_file_location('migration_actual_server',ACTUAL)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
module.require_authorized=lambda:None
module.main()
""".replace("BUILD", repr(str(source))).replace("ACTUAL", repr(str(actual)))
    (directory / "boltzmann_mcp_server.py").write_text(wrapper)
    client = science_home / "client.py"
    code = """import asyncio,json,sys
from importlib.metadata import version
from pathlib import Path
sys.path.insert(0,PLUGIN)
from retro_specialists.science import MCPTransport
async def check():
 config={'server_python':HOST,'source_path':SOURCE,'sci_home':HOME,'runtime_dir':HOME}
 async with MCPTransport(config,Path(HOME)/'transport',timeout_seconds=20) as transport:
  rows=await transport.session.list_tools()
  print(json.dumps({'backend_mcp':version('mcp'),'tools':[tool.name for tool in rows.tools]}))
asyncio.run(check())
"""
    from test_scientific_migrated_route import adapted

    cache, _ = adapted(science_home / "transport-plugin")
    # Use the exact adapted source, including its owning-profile subprocess environment.
    for key, value in {
        "PLUGIN": str(cache),
        "HOST": sys.executable,
        "SOURCE": str(server),
        "HOME": str(science_home),
    }.items():
        code = code.replace(key, repr(value))
    client.write_text(code)
    result = subprocess.run(
        [str(backend), "-I", str(client)], capture_output=True, text=True, timeout=45
    )
    assert result.returncode == 0, (
        result.stderr + (science_home / "transport/mcp-server.log").read_text()
    )
    observed = json.loads(result.stdout)
    assert observed["backend_mcp"] == "2.0.0"
    assert {"boltzmann_submit", "boltzmann_status", "boltzmann_download"} <= set(
        observed["tools"]
    )
