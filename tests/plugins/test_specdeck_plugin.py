"""Tests for the SpecDeck analytical chemistry plugin."""
import json
from types import SimpleNamespace

try:
    from plugins.specdeck.tools import register, specdeck_mcp_config, specdeck_status
except ModuleNotFoundError:
    from science.specdeck.tools import register, specdeck_mcp_config, specdeck_status


def test_specdeck_status_and_mcp_config():
    status = specdeck_status()
    assert status["status"] == "ready"
    assert status["mcp_launch_exists"] is True
    assert status["license"] == "BSD-3-Clause"
    assert "experimental-analysis" in status["skills"]
    assert "specdeck" in status["skills"]

    cfg = specdeck_mcp_config()
    assert cfg["server_name"] == "specdeck"
    assert cfg["type"] == "stdio"
    assert cfg["args"][0].endswith("mcp-launch.mjs")


def test_specdeck_register_tools():
    registered = []
    ctx = SimpleNamespace(register_tool=lambda **kw: registered.append(kw))
    register(ctx)
    names = {item["name"] for item in registered}
    assert names == {"specdeck_status", "specdeck_mcp_config"}
    for item in registered:
        payload = json.loads(item["handler"]())
        assert isinstance(payload, dict)
