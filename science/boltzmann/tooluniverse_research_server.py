"""Expose the reviewed ToolUniverse research operations over MCP stdio."""

import asyncio
from contextlib import redirect_stdout
from io import TextIOWrapper
import json
import os
import sys
from tempfile import TemporaryDirectory

import anyio
import jsonschema
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

if __package__:
    from .tooluniverse_research import OPERATIONS
else:
    from tooluniverse_research import OPERATIONS


class ResearchTools:
    """Present and dispatch exactly the reviewed schemas supplied by the SDK."""

    def __init__(self, backend):
        self.backend = backend
        self.definitions = {
            config["name"]: config
            for config in backend.return_all_loaded_tools(copy_tools=False)
            if config["name"] in OPERATIONS
        }

    async def list_tools(self):
        return [
            types.Tool(
                name=name,
                description=config["description"],
                inputSchema=config["parameter"],
                annotations=types.ToolAnnotations(readOnlyHint=True, destructiveHint=False),
            )
            for name, config in sorted(self.definitions.items())
        ]

    async def call_tool(self, name, arguments):
        if name not in self.definitions:
            raise ValueError("This operation is unavailable in the managed ToolUniverse research connection.")
        try:
            jsonschema.validate(arguments, self.definitions[name]["parameter"])
        except jsonschema.ValidationError as error:
            raise ValueError(f"Input validation error: {error.message}") from None
        result = await asyncio.to_thread(
            self.backend.run_one_function, {"name": name, "arguments": arguments},
        )
        failed = isinstance(result, dict) and (
            result.get("status") == "error" or result.get("success") is False or bool(result.get("error"))
        )
        return types.CallToolResult(
            isError=failed,
            content=[types.TextContent(type="text", text=json.dumps(result, ensure_ascii=False, default=str))],
        )

async def main():
    # Reserve stdout for MCP frames, even when an upstream tool prints diagnostics.
    output = anyio.wrap_file(TextIOWrapper(sys.stdout.buffer, encoding="utf-8"))
    os.environ["TOOLUNIVERSE_STDIO_MODE"] = "1"
    with redirect_stdout(sys.stderr), TemporaryDirectory(prefix="sci-tooluniverse-") as workspace:
        from tooluniverse import ToolUniverse

        # ToolUniverse's workspace scanner also runs during load_tools. Keep it
        # away from the checkout and user workspaces as well as their credentials.
        backend = ToolUniverse(workspace=workspace, load_workspace=False, log_level="WARNING")
        backend.load_tools(include_tools=list(OPERATIONS))
        tools = ResearchTools(backend)
        server = Server("sci-tooluniverse-research")
        server.list_tools()(tools.list_tools)
        server.call_tool(validate_input=False)(tools.call_tool)
        async with stdio_server(stdout=output) as (reader, writer):
            await server.run(reader, writer, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
