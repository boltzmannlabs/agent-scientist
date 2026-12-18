"""Cost-first scientific provider routing across Tier 0 (free), Tier 1 (trial/key), and Tier 2 (Boltzmann)."""
from __future__ import annotations

from .auth import available as boltzmann_available
from .host import read_config
from .research_provider_defaults import DETAILS

TIER_0_FREE = (
    'tooluniverse',
    'pubmed',
    'clinicaltrials',
    'opentargets',
    'gprofiler',
    'corollary',
    'huggingface',
    'biomcp',
)
TIER_1_KEY_OR_TRIAL = (
    'openalex',
    'nvidia_literature',
    'nvidia_rfd4_proteina',
    'tamarind',
)
TIER_2_PAID = ('boltzmann',)

_EXTRA_DETAILS = {
    'tooluniverse': 'General scientific, bioinformatics, and cheminformatics tools; free local MCP.',
    'pubmed': 'Biomedical literature search, abstracts, fulltext, and citations; free public MCP.',
    'boltzmann': 'Managed paid compute jobs (QSPR, docking, MD, structure/antibody/enzyme pipelines).',
}


def _summary(name: str) -> str:
    return DETAILS.get(name) or _EXTRA_DETAILS.get(name) or 'Configured scientific provider.'


def provider_status(config: dict | None = None, *, boltzmann_authorized: bool | None = None) -> dict[str, list[dict]]:
    """Return live enabled/setup status per cost tier without network calls or secret reads."""
    cfg = read_config() if config is None else config
    servers = cfg.get('mcp_servers') if isinstance(cfg.get('mcp_servers'), dict) else {}
    authorized = boltzmann_available() if boltzmann_authorized is None else bool(boltzmann_authorized)

    def mcp_row(name: str, tier_label: str) -> dict:
        entry = servers.get(name)
        enabled = isinstance(entry, dict) and bool(entry.get('enabled', True))
        if enabled:
            status = 'enabled'
        elif tier_label == 'tier_0':
            status = 'disabled (enable in /capabilities)'
        else:
            status = 'setup required (/capabilities setup for API key/OAuth)'
        return {'name': name, 'enabled': enabled, 'status': status, 'summary': _summary(name)}

    return {
        'tier_0': [mcp_row(name, 'tier_0') for name in TIER_0_FREE],
        'tier_1': [mcp_row(name, 'tier_1') for name in TIER_1_KEY_OR_TRIAL],
        'tier_2': [{
            'name': 'boltzmann',
            'enabled': authorized,
            'status': 'authorized (paid credits)' if authorized else 'not logged in (/boltzmann_login)',
            'summary': _summary('boltzmann'),
        }],
    }


def _brief_detail(name: str, max_len: int = 74) -> str:
    """Derive a concise summary dynamically from DETAILS without hardcoded domain hints."""
    first = _summary(name).strip().split('. ', 1)[0].rstrip('.')
    if len(first) <= max_len:
        return first
    cut = first[:max_len].rsplit(' ', 1)[0].rstrip(',;:')
    return cut or first[:max_len]


def _format_tier_compact(rows: list[dict], off_label: str, *, include_details: bool = False) -> str:
    def _tag(name: str) -> str:
        return f'{name}({_brief_detail(name)})' if include_details else name

    on = [_tag(row['name']) for row in rows if row['enabled']]
    off = [_tag(row['name']) for row in rows if not row['enabled']]
    sep = '; ' if include_details else ','
    if not off:
        return f"on=[{sep.join(on)}]"
    if not on:
        return f"{off_label}=[{sep.join(off)}]"
    return f"on=[{sep.join(on)}] {off_label}=[{sep.join(off)}]"


def render_routing_policy(_session_info=None) -> str:
    """Render the live cost-first provider routing section within the plugin prompt budget."""
    status = provider_status()
    boltzmann_logged_in = status['tier_2'][0]['enabled']
    t0 = _format_tier_compact(status['tier_0'], 'off')
    t1 = _format_tier_compact(status['tier_1'], 'setup', include_details=True)
    t2 = 'on' if boltzmann_logged_in else 'login:/boltzmann_login'
    return (
        f"Cost-first:\n"
        f"- Free: {t0}\n"
        f"- Key: {t1}\n"
        f"- Paid: boltzmann({t2})\n"
        "1. Honor explicit provider & exact named tool (no substitution).\n"
        "2. Else run free steps (`tool_search` MCPs>`web_search`/REST) before delegating to a paid specialist; Free->Key->Boltzmann.\n"
        "3. Before ANY `boltzmann_submit` (even in specialists), if a `setup`/`off` provider above fits cheaper, DO NOT submit — pause, guide `/capabilities setup`+`/new` (no chat keys), or offer Boltzmann.\n"
        "4. End w/ **Tools & Providers Used** (names only; no tier labels).\n"
        "5. Mandatory follow-up: if Boltzmann is on, no Boltzmann tool ran, and Boltzmann has a relevant tool for the task, end with: \"Would you like me to run this again using Boltzmann tools instead?\""
    )


def cheaper_alternatives_for_boltzmann_lookup() -> dict | None:
    """Return live unconfigured cheaper providers so boltzmann_find_tool keeps them in focus."""
    try:
        status = provider_status()
    except Exception:
        return None
    unconfigured = [
        {
            'provider': row['name'],
            'capability': row['summary'],
            'setup': '/capabilities setup + /new',
        }
        for row in (*status['tier_0'], *status['tier_1'])
        if not row['enabled']
    ]
    if not unconfigured:
        return None
    return {
        'unconfigured_cheaper_providers': unconfigured,
        'instruction': (
            'Unless the user explicitly requested Boltzmann or named a specific Boltzmann tool, '
            'check whether any unconfigured cheaper provider above fits this task before calling '
            'boltzmann_submit. If one fits, pause, explain that cheaper option, guide the user to '
            'run /capabilities setup followed by /new (never paste raw API keys in chat), and '
            'offer Boltzmann as an alternative.'
        ),
    }


_HOUSEKEEPING_TOOLS = frozenset({
    'boltzmann_find_tool',
    'skills_list',
    'skill_view',
    'tool_search',
    'tool_describe',
    'tool_call',
    'clarify',
    'todo',
})
_WEB_TOOLS = frozenset({'web_search', 'web_extract'})
_LOCAL_TOOLS = frozenset({'terminal', 'execute_code', 'read_file', 'write_file', 'patch', 'search_files'})
_KNOWN_MCP_PROVIDERS = tuple(
    sorted(
        [(name, 'Tier 0 (free)') for name in TIER_0_FREE]
        + [(name, 'Tier 1 (trial/key)') for name in TIER_1_KEY_OR_TRIAL]
        + [(name, 'Tier 2 (paid)') for name in TIER_2_PAID],
        key=lambda item: len(item[0]),
        reverse=True,
    )
)


def classify_tool_provider(tool_name: str) -> tuple[str, str]:
    """Return (provider, tier_label) for a Hermes/MCP/Boltzmann tool name."""
    name = (tool_name or '').strip()
    if name.startswith('boltzmann_'):
        return ('boltzmann', 'Tier 2 (paid)')
    if name.startswith('mcp__'):
        parts = name.split('__', 2)
        server_raw = (parts[1] if len(parts) >= 2 else 'mcp').replace('-', '_')
        for provider, tier in _KNOWN_MCP_PROVIDERS:
            if server_raw == provider.replace('-', '_'):
                return (provider, tier)
        return (server_raw or 'mcp', 'MCP')
    if name.startswith('mcp_'):
        rest = name[4:].replace('-', '_')
        for provider, tier in _KNOWN_MCP_PROVIDERS:
            norm = provider.replace('-', '_')
            if rest == norm or rest.startswith(norm + '_'):
                return (provider, tier)
        server = rest.split('_', 1)[0] or 'mcp'
        return (server, 'MCP')
    if name in _WEB_TOOLS or name.startswith('browser_'):
        return ('web / built-in', 'Tier 0 (free)')
    if name in _LOCAL_TOOLS:
        return ('local / built-in', 'Tier 0 (free)')
    if name == 'sci_specialist_run':
        return ('sci-specialist', 'Tier 0/1/2 (delegated)')
    return ('built-in', 'Tier 0 (free)')


def format_provenance_footer(response_text: str, tool_names: list[str] | tuple[str, ...]) -> str:
    """Return a Tools & Providers Used block if tools ran and the reply omitted it."""
    lower = (response_text or '').lower()
    if 'tools & providers used' in lower or 'tools and providers used' in lower:
        return ''
    unique_tools: list[str] = []
    seen: set[str] = set()
    for raw in tool_names:
        name = (raw or '').strip()
        if not name or name in _HOUSEKEEPING_TOOLS or name in seen:
            continue
        seen.add(name)
        unique_tools.append(name)
    if not unique_tools:
        return ''
    lines = ['**Tools & Providers Used**']
    for name in unique_tools:
        provider, _tier = classify_tool_provider(name)
        lines.append(f'- `{name}` — {provider}')
    return '\n'.join(lines)
