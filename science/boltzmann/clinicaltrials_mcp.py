"""Read-only access to public study metadata from ClinicalTrials.gov."""

import asyncio
import json
import re

import httpx
from jsonschema import ValidationError, validate
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

if __package__:
    from .research_provider_defaults import CLINICAL_TRIAL_TOOLS
else:
    from research_provider_defaults import CLINICAL_TRIAL_TOOLS

BASE = "https://clinicaltrials.gov"
STUDIES = f"{BASE}/api/v2/studies"
SEARCH, GET = CLINICAL_TRIAL_TOOLS
NCT_PATTERN = r"^NCT[0-9]{8}(?![\s\S])"
SEARCH_FIELDS = (
    "NCTId", "BriefTitle", "OverallStatus", "Phase", "StudyType", "Condition",
    "InterventionName", "LeadSponsorName", "LastUpdatePostDate",
)
DETAIL_FIELDS = (
    *SEARCH_FIELDS, "BriefSummary", "EnrollmentCount", "EligibilityCriteria",
    "PrimaryOutcomeMeasure", "PrimaryOutcomeTimeFrame", "StartDate", "CompletionDate",
)
SCHEMAS = {
    SEARCH: {
        "type": "object",
        "properties": {
            "condition": {"type": "string", "minLength": 1, "maxLength": 200, "pattern": r"\S"},
            "status": {"enum": ["RECRUITING", "NOT_YET_RECRUITING", "ACTIVE_NOT_RECRUITING",
                               "ENROLLING_BY_INVITATION", "COMPLETED", "SUSPENDED",
                               "TERMINATED", "WITHDRAWN", "UNKNOWN"]},
            "phase": {"enum": ["EARLY_PHASE1", "PHASE1", "PHASE2", "PHASE3", "PHASE4", "NA"]},
            "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5},
            "page_token": {"type": "string", "minLength": 1, "maxLength": 1024},
        },
        "required": ["condition"],
        "additionalProperties": False,
    },
    GET: {
        "type": "object",
        "properties": {"nct_id": {"type": "string", "pattern": NCT_PATTERN}},
        "required": ["nct_id"],
        "additionalProperties": False,
    },
}
DESCRIPTIONS = {
    SEARCH: "Search public study records by condition, with optional phase and recruitment status. "
            "Use public research terms. The condition is sent to ClinicalTrials.gov.",
    GET: "Retrieve protocol metadata for a public study by its NCT identifier, including "
         "eligibility criteria and planned primary outcome measures.",
}


class ProviderError(ValueError):
    """A provider error that can be displayed without remote response content."""


async def _fetch(transport, url, params):
    try:
        response = await transport.get(url, params=params)
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 404:
            raise ProviderError("ClinicalTrials.gov did not find this study.") from None
        if error.response.status_code == 429:
            raise ProviderError("ClinicalTrials.gov rate limit reached. Try again later.") from None
        raise ProviderError(f"ClinicalTrials.gov returned HTTP {error.response.status_code}.") from None
    except httpx.RequestError:
        raise ProviderError("ClinicalTrials.gov could not be reached.") from None
    try:
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError
    except ValueError:
        raise ProviderError("ClinicalTrials.gov returned an unexpected response.") from None
    return payload


def _study(record):
    try:
        protocol = record["protocolSection"]
        nct_id = protocol["identificationModule"]["nctId"]
        if not re.fullmatch(NCT_PATTERN, nct_id):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ProviderError("ClinicalTrials.gov returned a record without a valid NCT identifier.") from None
    return {"nct_id": nct_id, "url": f"{BASE}/study/{nct_id}", "protocol": protocol}


async def lookup(transport, name, args):
    if name not in SCHEMAS:
        raise ProviderError("This operation is unavailable.")
    validate(args, SCHEMAS[name])
    if name == GET:
        nct_id = args["nct_id"]
        record = _study(await _fetch(transport, f"{STUDIES}/{nct_id}", {"fields": ",".join(DETAIL_FIELDS)}))
        if record["nct_id"] != nct_id:
            raise ProviderError("ClinicalTrials.gov returned a different NCT identifier.")
        return {"provider": "ClinicalTrials.gov", "study": record}

    params = {"query.cond": args["condition"].strip(), "pageSize": args.get("limit", 5),
              "fields": ",".join(SEARCH_FIELDS), "countTotal": "true"}
    if "status" in args:
        params["filter.overallStatus"] = args["status"]
    if "phase" in args:
        params["filter.advanced"] = f"AREA[Phase]{args['phase']}"
    if "page_token" in args:
        params["pageToken"] = args["page_token"]
    payload = await _fetch(transport, STUDIES, params)
    records = payload.get("studies")
    if not isinstance(records, list):
        raise ProviderError("ClinicalTrials.gov returned an unexpected list of studies.")
    return {"provider": "ClinicalTrials.gov", "studies": [_study(record) for record in records],
            "total_count": payload.get("totalCount"), "next_page_token": payload.get("nextPageToken")}


def server_for(transport):
    tools = [
        types.Tool(name=name, description=DESCRIPTIONS[name], input_schema=schema,
                   annotations=types.ToolAnnotations(read_only_hint=True, destructive_hint=False))
        for name, schema in SCHEMAS.items()
    ]

    async def list_tools(ctx, params):
        return types.ListToolsResult(tools=tools)

    async def call_tool(ctx, params):
        try:
            result = await lookup(transport, params.name, params.arguments or {})
            message = json.dumps(result)
        except ValidationError:
            return types.CallToolResult(is_error=True, content=[
                types.TextContent(type="text", text="Invalid study query. Check the tool's inputs.")
            ])
        except ProviderError as error:
            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text=str(error))])
        return types.CallToolResult(content=[types.TextContent(type="text", text=message)])

    return Server("sci-clinicaltrials", on_list_tools=list_tools, on_call_tool=call_tool)


async def main():
    async with httpx.AsyncClient(timeout=15, follow_redirects=False) as transport:
        server = server_for(transport)
        async with stdio_server() as (reader, writer):
            await server.run(reader, writer, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
