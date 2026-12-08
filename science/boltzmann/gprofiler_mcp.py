"""Managed MCP operation for g:Profiler's hosted human gene-set enrichment."""

import asyncio
import json

import httpx
from jsonschema import ValidationError, validate
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

if __package__:
    from .research_provider_defaults import GPROFILER_TOOL
else:
    from research_provider_defaults import GPROFILER_TOOL


URL = "https://biit.cs.ut.ee/gprofiler/api/gost/profile/"
SOURCES = ["GO:BP", "GO:MF", "GO:CC", "REAC"]
GENE = {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}(?![\\s\\S])"}
SCHEMA = {
    "type": "object",
    "properties": {
        "genes": {"type": "array", "minItems": 2, "maxItems": 1000, "uniqueItems": True, "items": GENE},
        "background": {"type": "array", "minItems": 2, "maxItems": 20000, "uniqueItems": True, "items": GENE},
        "sources": {"type": "array", "minItems": 1, "uniqueItems": True, "items": {"enum": SOURCES}},
        "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 25},
    },
    "required": ["genes"],
    "additionalProperties": False,
}
TERM_FIELDS = ("source", "native", "name", "p_value", "significant", "term_size", "query_size",
               "intersection_size", "effective_domain_size", "precision", "recall")


class ProviderError(ValueError):
    """A provider failure that is safe to display without the request or response body."""


async def enrich(transport, args):
    validate(args, SCHEMA)
    query = args["genes"]
    background = args.get("background")
    if background and not set(query).issubset(background):
        raise ProviderError("The background must include all query identifiers.")
    request = {"organism": "hsapiens", "query": query, "sources": args.get("sources", SOURCES),
               "significance_threshold_method": "g_SCS", "user_threshold": 0.05}
    if background:
        request.update(domain_scope="custom", background=background)
    try:
        response = await transport.post(URL, json=request)
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 429:
            raise ProviderError("g:Profiler rate limit reached. Try again later.") from None
        raise ProviderError(f"g:Profiler returned HTTP {error.response.status_code}.") from None
    except httpx.RequestError:
        raise ProviderError("g:Profiler could not be reached.") from None
    try:
        result = response.json()
        terms, meta = result["result"], result["meta"]
        if not isinstance(terms, list) or not isinstance(meta, dict) or any(not isinstance(row, dict) for row in terms):
            raise ValueError
        terms = [{field: row[field] for field in TERM_FIELDS if field in row}
                 for row in terms[:args.get("limit", 25)]]
        identifiers = meta.get("genes_metadata", {})
        invalid = identifiers.get("failed", [])
        ambiguous = identifiers.get("ambiguous", {})
    except (TypeError, ValueError, KeyError, AttributeError):
        raise ProviderError("g:Profiler returned an unexpected result.") from None
    return {
        "provider": "g:Profiler", "source_url": "https://biit.cs.ut.ee/gprofiler/",
        "data_version": meta.get("version"), "organism": "hsapiens",
        "sources": request["sources"], "background": "custom" if background else "provider default",
        "adjustment_method": "g:SCS", "adjusted_p_value_field": "p_value", "threshold": 0.05,
        "unmapped_genes": invalid, "ambiguous_genes": ambiguous, "terms": terms,
        "total_terms": len(result["result"]),
    }


def server_for(transport):
    tool = types.Tool(
        name=GPROFILER_TOOL,
        description="Compute functional enrichment for an approved public human gene set using g:Profiler. "
                    "Sends gene identifiers and optional reference background to the University of Tartu.",
        input_schema=SCHEMA,
        annotations=types.ToolAnnotations(read_only_hint=True, destructive_hint=False),
    )

    async def list_tools(ctx, params):
        return types.ListToolsResult(tools=[tool])

    async def call_tool(ctx, params):
        try:
            if params.name != GPROFILER_TOOL:
                raise ProviderError("This operation is unavailable.")
            result = await enrich(transport, params.arguments or {})
        except ValidationError:
            return types.CallToolResult(is_error=True, content=[
                types.TextContent(type="text", text="Invalid gene-set input. Check the tool schema.")
            ])
        except ProviderError as error:
            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text=str(error))])
        return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(result))])

    return Server("sci-gprofiler", on_list_tools=list_tools, on_call_tool=call_tool)


async def main():
    async with httpx.AsyncClient(timeout=20, follow_redirects=False) as transport:
        server = server_for(transport)
        async with stdio_server() as (reader, writer):
            await server.run(reader, writer, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
