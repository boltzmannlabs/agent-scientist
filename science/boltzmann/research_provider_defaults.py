"""Built-in research connections offered during profile setup."""

from pathlib import Path
import sys


GPROFILER_TOOL = "enrich_human_gene_set"
OPENALEX_URL = "https://mcp.openalex.org/mcp"
OPEN_TARGETS_URL = "https://mcp.platform.opentargets.org/mcp"
COROLLARY_URL = "https://corollary-labs.com/mcp"
HF_HUB_URL = "https://huggingface.co/mcp"
TAMARIND_URL = "https://mcp.tamarind.bio/mcp"
BIOMCP_VERSION = "0.9.3"
BIOMCP_ENV = "science-biomcp"
CLINICAL_TRIAL_TOOLS = ("search_studies", "get_study")
NVIDIA_LITERATURE_TOOL = "rerank_public_papers"
NVIDIA_RFD4_PROTEINA_TOOL = "validate_rfd4_proteina_config"
NVIDIA_RFD4_PROTEINA_GENERATE_TOOL = "generate_rfd4_proteina_designs"
NVIDIA_RFD4_PROTEINA_TOOLS = (NVIDIA_RFD4_PROTEINA_TOOL, NVIDIA_RFD4_PROTEINA_GENERATE_TOOL)
NVIDIA_KEY = "NVIDIA_API_KEY"
NVIDIA_KEY_REF = "${NVIDIA_API_KEY}"
LOCAL_ADAPTERS = {
    "gprofiler": "gprofiler_mcp.py",
    "clinicaltrials": "clinicaltrials_mcp.py",
    "nvidia_literature": "nvidia_literature_mcp.py",
    "nvidia_rfd4_proteina": "nvidia_rfd4_proteina_mcp.py",
}

DETAILS = {
    "gprofiler": "Free hosted enrichment for public human gene sets. No account required.",
    "openalex": "Literature and citation metadata. Browser sign-in required. OpenAlex applies the signed-in account’s API allowance and billing settings.",
    "opentargets": "Public disease–target evidence and drug annotations. Uses the official Open Targets MCP. No account required.",
    "clinicaltrials": "Public study records from ClinicalTrials.gov. Searches and NCT ID lookup run through a bundled read-only adapter. No account required.",
    "corollary": "Public scientific model and license discovery from Corollary Labs. No account or compute credits required.",
    "huggingface": "Public Hugging Face Hub repository details for models and datasets. No hosted inference or account needed.",
    "tamarind": "Read-only Tamarind Bio catalog search, modalities, and function tags. "
                "Get an API key from https://app.tamarind.bio/api-docs/api-key.",
    "biomcp": "Read-only public ClinGen lookups. Setup downloads pinned BioMCP "
              f"{BIOMCP_VERSION} into an isolated managed environment.",
    "nvidia_literature": "Rank public paper titles and abstracts by relevance. Setup asks for an NVIDIA "
                         "Build API key or reuses this profile's saved one, for NVIDIA's hosted trial service.",
    "nvidia_rfd4_proteina": "Validate configs and submit protein, enzyme, binder, and antibody designs "
                            "to NVIDIA's hosted RFD4-Proteina trial API. Setup asks for an NVIDIA Build "
                            "API key or reuses this profile's saved one; generated mmCIF files save to workspace outputs.",
}


def _config(tools, **connection):
    return {
        **connection,
        "enabled": False,
        "tools": {"include": tools, "resources": False, "prompts": False},
        "sampling": {"enabled": False},
        "elicitation": {"enabled": False},
    }


def local_launch(name):
    script = Path(__file__).with_name(LOCAL_ADAPTERS[name]).resolve()
    return {"command": sys.executable, "args": ["-E", "-s", str(script)]}


DEFAULTS = {
    "gprofiler": _config([GPROFILER_TOOL], **local_launch("gprofiler")),
    "openalex": _config(["search_works", "get_work"], url=OPENALEX_URL, transport="http", auth="oauth"),
    "opentargets": _config(
        ["search_entities", "get_open_targets_graphql_schema", "get_type_dependencies", "query_open_targets_graphql"],
        url=OPEN_TARGETS_URL, transport="http",
    ),
    "clinicaltrials": _config(list(CLINICAL_TRIAL_TOOLS), **local_launch("clinicaltrials")),
    "corollary": _config(["search_scientific_ai", "list_scientific_ai_tasks"],
                         url=COROLLARY_URL, transport="http"),
    "huggingface": _config(["hub_repo_details"], url=HF_HUB_URL, transport="http"),
    "tamarind": _config(["getAvailableTools", "listModalities", "listTags"],
                        url=TAMARIND_URL, transport="http", strict_redirect_headers=True,
                        headers={"x-api-key": "${TAMARIND_API_KEY}"}),
    "biomcp": _config(["gene_cspec", "variant_erepo"], command="biomcp", args=["serve"]),
    "nvidia_literature": _config([NVIDIA_LITERATURE_TOOL], **local_launch("nvidia_literature"),
                                env={NVIDIA_KEY: NVIDIA_KEY_REF}),
    "nvidia_rfd4_proteina": _config(list(NVIDIA_RFD4_PROTEINA_TOOLS), **local_launch("nvidia_rfd4_proteina"),
                                    env={NVIDIA_KEY: NVIDIA_KEY_REF}, timeout=660),
}


def needs_biomcp_setup(name, config):
    return name == "biomcp" and config == DEFAULTS[name]


def is_managed(name, config):
    expected = DEFAULTS.get(name, {})
    if "url" in expected:
        return (config.get("url") or "").rstrip("/") == expected["url"] and not config.get("command")
    script = LOCAL_ADAPTERS.get(name)
    args = config.get("args")
    if name == "biomcp":
        command = Path(config.get("command") or "")
        return needs_biomcp_setup(name, config) or (
            command.is_absolute() and BIOMCP_ENV in command.parts
            and command.name.lower() in {"biomcp", "biomcp.exe"} and args == ["serve"]
            and not config.get("url")
        )
    return (
        bool(script) and isinstance(args, list) and len(args) == 3
        and args[:2] == ["-E", "-s"] and isinstance(args[2], str)
        and Path(args[2]).parts[-2:] == ("boltzmann", script)
    )


def reviewed_tools(name, config):
    """Cap built-in connections to the catalog operations, including on reconnect."""
    if is_managed(name, config):
        return DEFAULTS[name]["tools"]["include"]
    return None


def is_nvidia_build_key(value):
    return isinstance(value, str) and value.startswith("nvapi-") and len(value) > len("nvapi-") and all(
        "!" <= char <= "~" for char in value
    )
