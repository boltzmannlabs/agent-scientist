"""Stdio MCP adapter for Boltzmann platform-tools mode only."""

import sys
from pathlib import Path
from typing import Any

PLUGIN_DIR = Path(__file__).resolve().parent
# Import this plugin as a package; its tools.py must not shadow Sci tools/.
sys.path = [entry for entry in sys.path if Path(entry).resolve() != PLUGIN_DIR]
sys.path.insert(0, str(PLUGIN_DIR.parent))

from mcp.server import MCPServer

from boltzmann.tools import (
    handle_boltzmann_download,
    handle_boltzmann_find_tool,
    handle_boltzmann_status,
    handle_boltzmann_submit,
    handle_boltzmann_upload,
)
from boltzmann.auth import require_authorized
from boltzmann.authentication import VerificationUnavailable

mcp = MCPServer(
    "boltzmann",
    description="Authenticated Boltzmann scientific platform tools",
)


@mcp.tool()
def boltzmann_find_tool(query: str = "", job_name: str = "") -> str:
    """Search the Boltzmann catalog and return exact contracts (job_name, schema, file_rules, limits)."""
    return handle_boltzmann_find_tool(query=query, job_name=job_name)


@mcp.tool()
def boltzmann_submit(
    job_name: str,
    experiment_data: dict[str, Any],
    experiment_name: str = "",
    allow_partial_validation: bool | None = None,
) -> str:
    """Submit one specified job; omit experiment_name for a generated platform label."""
    result = handle_boltzmann_submit(
        job_name=job_name,
        experiment_data=experiment_data,
        experiment_name=experiment_name,
        allow_partial_validation=allow_partial_validation,
    )
    return result


@mcp.tool()
def boltzmann_status(
    job_name: str,
    doc_id: str,
    output_folder: str | None = None,
) -> str:
    """Poll the existing Boltzmann job identified by job_name and doc_id."""
    result = handle_boltzmann_status(
        job_name=job_name,
        doc_id=doc_id,
        output_folder=output_folder,
    )
    return result


@mcp.tool()
def boltzmann_download(download_url: str, output_folder: str | None = None) -> str:
    """Download one signed output artifact from a completed Boltzmann job."""
    return handle_boltzmann_download(
        download_url=download_url,
        output_folder=output_folder,
    )


@mcp.tool()
def boltzmann_upload(local_path: str, job_name: str, input_field: str,
                     experiment_data: dict[str, Any] | None = None,
                     allow_partial_validation: bool | None = None) -> str:
    """Upload one validated local input file to Boltzmann platform storage."""
    return handle_boltzmann_upload(local_path=local_path, job_name=job_name,
                                  input_field=input_field, experiment_data=experiment_data,
                                  allow_partial_validation=allow_partial_validation)


def main() -> None:
    try:
        require_authorized()
    except (PermissionError, VerificationUnavailable) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
