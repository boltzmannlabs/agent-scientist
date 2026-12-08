"""Rerank supplied public paper records without changing their citation metadata."""

import asyncio
import json
import math
import os

import httpx
from jsonschema import ValidationError, validate
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

if __package__:
    from .research_provider_defaults import NVIDIA_KEY, NVIDIA_LITERATURE_TOOL, is_nvidia_build_key
else:
    from research_provider_defaults import NVIDIA_KEY, NVIDIA_LITERATURE_TOOL, is_nvidia_build_key


MODEL = "nvidia/nemotron-3.5-rerank-8b"
URL = "https://ai.api.nvidia.com/v1/retrieval/nvidia/nemotron-3.5-rerank-8b/reranking"
SCHEMA = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "minLength": 1, "maxLength": 500, "pattern": r"\S"},
        "papers": {
            "type": "array",
            "minItems": 2,
            "maxItems": 20,
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "minLength": 1, "maxLength": 240, "pattern": r"\S"},
                    "title": {"type": "string", "minLength": 1, "maxLength": 500, "pattern": r"\S"},
                    "abstract": {"type": "string", "maxLength": 4000},
                    "doi": {"type": "string", "minLength": 1, "maxLength": 240},
                    "pmid": {"type": "string", "pattern": r"^[0-9]{1,16}(?![\s\S])"},
                    "url": {"type": "string", "pattern": "^https?://", "maxLength": 500},
                },
                "required": ["id", "title"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["query", "papers"],
    "additionalProperties": False,
}


class RerankError(ValueError):
    """An error safe to show without exposing headers or provider response text."""


def _ordered_papers(payload, papers):
    try:
        rankings = payload["rankings"]
        if not isinstance(rankings, list) or len(rankings) != len(papers):
            raise ValueError
        scores = {}
        for row in rankings:
            index, score = row["index"], row["logit"]
            if (type(index) is not int or not 0 <= index < len(papers) or index in scores
                    or type(score) not in (int, float) or not math.isfinite(score)):
                raise ValueError
            scores[index] = score
    except (KeyError, TypeError, ValueError, OverflowError):
        raise RerankError("NVIDIA returned rankings that could not be matched to the supplied papers.") from None

    indices = sorted(scores, key=lambda index: (-scores[index], index))
    return [{"rank": rank, "relevance_logit": scores[index],
             "paper": {key: value for key, value in papers[index].items() if key != "abstract"}}
            for rank, index in enumerate(indices, 1)]


async def rerank(transport, api_key, args):
    validate(args, SCHEMA)
    papers = args["papers"]
    if len({paper["id"].strip() for paper in papers}) != len(papers):
        raise RerankError("Give each public paper a distinct ID.")
    if not is_nvidia_build_key(api_key):
        raise RerankError("Configure an NVIDIA Build API key in /login for this profile, then reopen SCI.")

    passages = [
        {"text": paper["title"] + ("\n\n" + paper["abstract"] if paper.get("abstract") else "")}
        for paper in papers
    ]
    body = {"model": MODEL, "query": {"text": args["query"].strip()}, "passages": passages}
    try:
        response = await transport.post(URL, json=body, headers={"Authorization": f"Bearer {api_key}"})
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        if status in (401, 403):
            raise RerankError("NVIDIA rejected the key or this account's access to the hosted reranker.") from None
        if status == 429:
            raise RerankError("NVIDIA's hosted reranker rate limit or trial allowance was reached.") from None
        raise RerankError(f"NVIDIA reranking returned HTTP {status}.") from None
    except httpx.RequestError:
        raise RerankError("SCI could not reach NVIDIA's hosted reranker.") from None
    try:
        payload = response.json()
    except ValueError:
        raise RerankError("NVIDIA returned an invalid JSON response.") from None
    return {"model": MODEL, "ranked_papers": _ordered_papers(payload, papers)}


def server_for(transport, api_key):
    tool = types.Tool(
        name=NVIDIA_LITERATURE_TOOL,
        description="Rerank public literature search results with NVIDIA and preserve their citation IDs. "
                    "Sends the query and supplied public titles and abstracts to NVIDIA's hosted trial API. "
                    "Obtain candidates from a literature source first. Relevance scores do not measure evidence quality.",
        input_schema=SCHEMA,
        annotations=types.ToolAnnotations(read_only_hint=True, destructive_hint=False, open_world_hint=True),
    )

    async def list_tools(ctx, params):
        return types.ListToolsResult(tools=[tool])

    async def call_tool(ctx, params):
        try:
            if params.name != NVIDIA_LITERATURE_TOOL:
                raise RerankError("This operation is unavailable.")
            result = await rerank(transport, api_key, params.arguments or {})
        except ValidationError:
            return types.CallToolResult(is_error=True, content=[
                types.TextContent(type="text", text="Invalid paper or query input. Check the tool schema.")
            ])
        except RerankError as error:
            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text=str(error))])
        return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(result))])

    return Server("sci-nvidia-literature", on_list_tools=list_tools, on_call_tool=call_tool)


async def main():
    async with httpx.AsyncClient(timeout=20, follow_redirects=False) as transport:
        server = server_for(transport, os.environ.get(NVIDIA_KEY))
        async with stdio_server() as (reader, writer):
            await server.run(reader, writer, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
