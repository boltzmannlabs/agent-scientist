"""Tools and registration for the SpecDeck analytical chemistry plugin."""
from __future__ import annotations

import json
import shutil
from pathlib import Path


def _resolve_vendor_root() -> Path:
    here = Path(__file__).resolve()
    candidates = [
        here.parent / "vendor",
        here.parent.parent / "vendor" / "specdeck",
        here.parent.parent.parent / "science_layer" / "vendor" / "specdeck",
    ]
    for cand in candidates:
        if cand.is_dir() and (cand / "src" / "mcp-launch.mjs").is_file():
            return cand
    return candidates[1]


def specdeck_status() -> dict:
    """Return installation status, vendored path, Node.js availability, and skills."""
    vendor_root = _resolve_vendor_root()
    node_path = shutil.which("node")
    skills_dir = vendor_root / "skills"
    skills = sorted(p.name for p in skills_dir.iterdir() if p.is_dir()) if skills_dir.is_dir() else []
    mcp_launch = vendor_root / "src" / "mcp-launch.mjs"
    return {
        "status": "ready" if (vendor_root.is_dir() and mcp_launch.is_file()) else "missing",
        "vendor_root": str(vendor_root),
        "mcp_launch_exists": mcp_launch.is_file(),
        "node_available": bool(node_path),
        "node_path": node_path,
        "skills": skills,
        "license": "BSD-3-Clause",
    }


def specdeck_mcp_config() -> dict:
    """Return the resolved stdio MCP server configuration for SpecDeck."""
    vendor_root = _resolve_vendor_root()
    mcp_launch = vendor_root / "src" / "mcp-launch.mjs"
    launch_node = vendor_root / "scripts" / "launch-node"
    command = str(launch_node) if launch_node.is_file() else (shutil.which("node") or "node")
    return {
        "server_name": "specdeck",
        "type": "stdio",
        "command": command,
        "args": [str(mcp_launch)],
        "cwd": str(vendor_root),
    }


def register(ctx) -> None:
    """Register SpecDeck tools with the Agent-Scientist plugin context."""
    ctx.register_tool(
        name="specdeck_status",
        toolset="specdeck",
        schema={
            "name": "specdeck_status",
            "description": "Check SpecDeck analytical chemistry plugin status, Node.js availability, and available NMR/MS/IR/XRD skills.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        handler=lambda _args=None: json.dumps(specdeck_status()),
        description="Check SpecDeck analytical chemistry plugin status and available skills.",
    )
    ctx.register_tool(
        name="specdeck_mcp_config",
        toolset="specdeck",
        schema={
            "name": "specdeck_mcp_config",
            "description": "Return the resolved stdio MCP server configuration for launching SpecDeck.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        handler=lambda _args=None: json.dumps(specdeck_mcp_config()),
        description="Return the resolved stdio MCP server configuration for SpecDeck.",
    )
