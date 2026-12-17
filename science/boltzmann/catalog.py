"""Scientific names come from the same contract registry execution validates."""
import json
from pathlib import Path
import re
import shlex
from .auth import available


def _compact(text):
    return re.sub(r"[^a-z0-9]+", "", str(text or "").casefold())


_QUERY_STOPWORDS = frozenset({
    "a", "an", "and", "boltzmann", "by", "can", "csv", "do", "execute", "file",
    "for", "from", "help", "i", "in", "input", "is", "it", "job", "me", "my",
    "of", "on", "or", "path", "please", "run", "running", "start", "submit",
    "that", "the", "this", "to", "tool", "tools", "use", "using", "want",
    "with", "workflow",
})


def _strip_paths(text):
    """Remove filesystem path tokens so folder/file names do not skew tool matching."""
    kept = []
    for raw in str(text or "").split():
        cleaned = raw.strip(",;:()[]{}'\"")
        if cleaned.startswith(("/", "~/", "file:")) or ("/" in cleaned and "." in cleaned.rsplit("/", 1)[-1]):
            continue
        kept.append(raw)
    return " ".join(kept)


def _tokens(text):
    return re.findall(r"[a-z0-9]+", str(text or "").casefold())


def _meaningful_tokens(text):
    toks = _tokens(_strip_paths(text))
    filtered = [t for t in toks if t not in _QUERY_STOPWORDS]
    return filtered or toks


def _tool_summary(tool, modules):
    module = modules.get(tool.get("module_id"), {})
    schema = tool.get("request_schema", {})
    props = schema.get("properties", {}) if isinstance(schema, dict) else {}
    return {
        "job_name": tool["job_name"],
        "display_name": tool["display_name"],
        "domain": module.get("domain", "Unassigned"),
        "module": module.get("title", "Unassigned"),
        "description": tool.get("description", ""),
        "aliases": tool.get("aliases", []),
        "required_fields": schema.get("required", []),
        "input_kinds": {k: v.get("x-input-kind", "value") for k, v in props.items()},
        "source": tool.get("source", ""),
    }


def _tool_detail(tool, modules, files_map, limits_map):
    summary = _tool_summary(tool, modules)
    job = tool["job_name"]
    return {
        **summary,
        "request_schema": tool.get("request_schema", {}),
        "file_rules": files_map.get(job, {}).get("files", {}),
        "input_limits": limits_map.get(job, {}),
        "review_notes": tool.get("review_notes", []),
    }


def resolve_boltzmann_tools(query="", job_name="", *, path=None, retired_names=None):
    """Resolve a Boltzmann tool query or exact job_name against canonical contracts.

    Pure local read-only lookup; never calls remote services or hardcodes tool names.
    """
    from .contracts import ContractStore

    refs_root = Path(path).parent if path else None
    store = ContractStore(refs_root)
    data = store.catalog
    modules = {m["id"]: m for m in data.get("modules", [])}
    active_tools = {
        k: v for k, v in store.tools.items()
        if v.get("status") == "active" and not v.get("execution_blocked")
    }
    unavailable = [
        entry for entry in data.get("unavailable_entries", [])
        if entry.get("status") not in {"removed", "ignored"}
    ]
    retired_set = set(retired_names or ())

    raw_job = str(job_name or "").strip()
    raw_query = str(query or "").strip()

    def _find_retired(needle):
        nc = _compact(needle)
        if not nc:
            return None
        for rname in sorted(retired_set):
            if _compact(rname) == nc:
                return rname
        return None

    def _find_unavailable(needle):
        nc = _compact(needle)
        if not nc:
            return None
        for entry in unavailable:
            names = [entry.get("job_name", ""), entry.get("display_name", ""), *entry.get("aliases", [])]
            if any(_compact(n) == nc for n in names if n):
                return entry
        return None

    # 1. Explicit job_name lookup
    if raw_job:
        if raw_job in active_tools:
            detail = _tool_detail(active_tools[raw_job], modules, store.files, store.limits)
            return {
                "exact_match": detail,
                "match_kind": "exact_job_name",
                "other_candidates": [],
                "guidance": "Use exact_match.job_name and its exact request_schema/file_rules.",
            }
        jc = _compact(raw_job)
        for tool in active_tools.values():
            names = [tool["job_name"], tool["display_name"], *tool.get("aliases", [])]
            if any(_compact(n) == jc for n in names if n):
                detail = _tool_detail(tool, modules, store.files, store.limits)
                return {
                    "exact_match": detail,
                    "match_kind": "exact_name_or_alias",
                    "other_candidates": [],
                    "guidance": "Use exact_match.job_name and its exact request_schema/file_rules.",
                }
        retired = _find_retired(raw_job)
        if retired:
            return {
                "exact_match": None,
                "retired": True,
                "job_name": retired,
                "candidates": [],
                "guidance": f"The tool `{retired}` is permanently retired. Report that it is unavailable; do not silently substitute another tool.",
            }
        unavail = _find_unavailable(raw_job)
        if unavail:
            return {
                "exact_match": None,
                "unavailable": {
                    "job_name": unavail.get("job_name", ""),
                    "display_name": unavail.get("display_name", ""),
                    "status": unavail.get("status", "unavailable"),
                    "description": unavail.get("description", ""),
                },
                "candidates": [],
                "guidance": "This tool is currently unavailable. Report the gap; do not silently substitute another tool.",
            }
        if not raw_query:
            raw_query = raw_job

    # 2. Full catalog inventory when no query/job_name provided
    if not raw_query:
        grouped = {}
        for tool in active_tools.values():
            mod = modules.get(tool.get("module_id"), {})
            key = (mod.get("domain", "Unassigned"), mod.get("title", "Unassigned"))
            grouped.setdefault(key, []).append({
                "job_name": tool["job_name"],
                "display_name": tool["display_name"],
                "description": tool.get("description", ""),
            })
        return {
            "exact_match": None,
            "active_count": len(active_tools),
            "unavailable_count": len(unavailable),
            "modules": [
                {
                    "domain": domain,
                    "module": module,
                    "tools": sorted(items, key=lambda item: item["display_name"]),
                }
                for (domain, module), items in sorted(grouped.items())
            ],
            "guidance": "Call boltzmann_find_tool(job_name=...) to inspect a tool's full schema before uploading or submitting.",
        }

    # 3. Check if the query directly names a retired or unavailable tool
    cleaned_query = _strip_paths(raw_query)
    q_compact = _compact(cleaned_query) or _compact(raw_query)
    q_all_tokens = _tokens(cleaned_query) or _tokens(raw_query)
    q_padded = " " + " ".join(q_all_tokens) + " "
    q_token_set = set(q_all_tokens)
    q_meaningful = _meaningful_tokens(cleaned_query)
    q_meaningful_set = set(q_meaningful)

    retired_direct = _find_retired(cleaned_query)
    if retired_direct:
        return {
            "exact_match": None,
            "retired": True,
            "job_name": retired_direct,
            "candidates": [],
            "guidance": f"The requested tool `{retired_direct}` is permanently retired. Report that it is unavailable; do not silently substitute another tool.",
        }
    unavail_direct = _find_unavailable(cleaned_query)
    if unavail_direct:
        return {
            "exact_match": None,
            "unavailable": {
                "job_name": unavail_direct.get("job_name", ""),
                "display_name": unavail_direct.get("display_name", ""),
                "status": unavail_direct.get("status", "unavailable"),
                "description": unavail_direct.get("description", ""),
            },
            "candidates": [],
            "guidance": "The requested tool is currently unavailable. Report this; do not silently substitute another tool.",
        }

    # 4. General multi-tier ranking across all active tools
    scored = []
    for tool in active_tools.values():
        mod = modules.get(tool.get("module_id"), {})
        names = [tool["job_name"], tool["display_name"], *tool.get("aliases", [])]
        name_compacts = [_compact(n) for n in names if n]
        name_token_seqs = [_tokens(n) for n in names if n]
        name_token_union = set().union(*name_token_seqs) if name_token_seqs else set()

        meta_parts = [
            *names,
            mod.get("domain", ""),
            mod.get("title", ""),
            tool.get("description", ""),
        ]
        props = tool.get("request_schema", {}).get("properties", {})
        if isinstance(props, dict):
            for pname, pspec in props.items():
                meta_parts.append(pname)
                if isinstance(pspec, dict) and pspec.get("description"):
                    meta_parts.append(pspec["description"])
        meta_tokens = set(_tokens(" ".join(str(p) for p in meta_parts)))

        rank = None
        specificity = 0
        match_kind = ""

        if q_compact and q_compact == _compact(tool["job_name"]):
            rank, specificity, match_kind = 0, len(q_compact), "exact_job_name"
        elif q_compact and q_compact == _compact(tool["display_name"]):
            rank, specificity, match_kind = 1, len(q_compact), "exact_display_name"
        elif q_compact and any(q_compact == _compact(a) for a in tool.get("aliases", []) if a):
            rank, specificity, match_kind = 2, len(q_compact), "exact_alias"
        else:
            # Check if any distinctive tool name/alias appears verbatim in the query
            best_phrase = 0
            for seq, nc in zip(name_token_seqs, name_compacts):
                if not seq:
                    continue
                if len(seq) >= 2 and (" " + " ".join(seq) + " ") in q_padded:
                    best_phrase = max(best_phrase, len(nc) + len(seq) * 10)
                elif len(nc) >= 4 and nc in q_token_set:
                    best_phrase = max(best_phrase, len(nc))
            if best_phrase:
                rank, specificity, match_kind = 3, best_phrase, "named_in_query"
            elif q_meaningful_set and q_meaningful_set <= name_token_union:
                rank, specificity, match_kind = 4, len(q_meaningful_set) * 10, "all_tokens_in_name"
            elif q_compact and len(q_compact) >= 3 and any(q_compact in nc for nc in name_compacts if nc):
                rank, specificity, match_kind = 5, len(q_compact), "substring_in_name"
            elif q_meaningful_set and q_meaningful_set <= meta_tokens:
                name_hits = len(q_meaningful_set & name_token_union)
                rank, specificity, match_kind = 6, name_hits * 10 + len(q_meaningful_set), "all_tokens_in_metadata"
            else:
                overlap = q_meaningful_set & meta_tokens
                if overlap:
                    name_hits = len(q_meaningful_set & name_token_union)
                    rank, specificity, match_kind = 7, name_hits * 10 + len(overlap), "token_overlap"

        if rank is not None:
            scored.append((rank, -specificity, tool["display_name"], match_kind, tool))

    scored.sort(key=lambda item: (item[0], item[1], item[2]))

    if not scored:
        return {
            "exact_match": None,
            "candidates": [],
            "guidance": "No matching active Boltzmann tool found. Try broader keywords, call boltzmann_find_tool() with no arguments to browse modules, or ask clarify.",
        }

    top_rank, top_neg_spec, _, top_kind, top_tool = scored[0]
    tied_at_top = sum(1 for item in scored if item[0] == top_rank and item[1] == top_neg_spec)

    if top_rank in {0, 1, 2, 3} and tied_at_top == 1:
        detail = _tool_detail(top_tool, modules, store.files, store.limits)
        others = [
            {**_tool_summary(item[4], modules), "match_kind": item[3]}
            for item in scored[1:9]
        ]
        return {
            "exact_match": detail,
            "match_kind": top_kind,
            "other_candidates": others,
            "guidance": (
                "An exact named tool matched. Use exact_match.job_name and its exact request_schema/file_rules; "
                "do not silently substitute another tool. If the user's parameters conflict with this contract, ask clarify."
            ),
        }

    candidates = [
        {**_tool_summary(item[4], modules), "match_kind": item[3]}
        for item in scored[:15]
    ]
    return {
        "exact_match": None,
        "candidates": candidates,
        "guidance": (
            "Multiple or partial matches found. Call boltzmann_find_tool(job_name=...) on the matching tool "
            "to load its full schema, or ask clarify if the user's request is ambiguous across candidates."
        ),
    }


def render_catalog(query='',page_size=30):
    words=shlex.split(query);page=1
    if '--page' in words:
        i=words.index('--page')
        if i+1>=len(words):return 'Usage: /boltzmann_tools [search text] [--page N]'
        try:page=int(words[i+1])
        except ValueError:return 'Page must be a positive integer.'
        del words[i:i+2]
    if page<1:return 'Page must be a positive integer.'
    if words and words[0]=='search':words.pop(0)
    needle=' '.join(words).casefold()
    registry=json.loads((Path(__file__).parent/'skills/boltzmann-tools/references/tool-contracts.v1.json').read_text())
    rows=[f"{r['domain']} → {r['module']} → {r['name']} [{r['status']}]" for r in catalog_rows(query=needle)]
    rows.sort();start=(page-1)*page_size
    header=f'Boltzmann scientific catalog — {len(rows)} matches; page {page}/{max(1,(len(rows)+page_size-1)//page_size)}\nAuthorization: '+('configured for this profile' if available() else 'locked; run /boltzmann_login')
    return header+'\n'+'\n'.join(rows[start:start+page_size])+'\nCatalog visibility does not grant execution permission.'


def registry_path():
    from hermes_cli.plugins_discovery import collect_directory_manifests, resolve_manifest_winners
    manifests = resolve_manifest_winners(collect_directory_manifests())
    manifest = manifests.get("boltzmann")
    root = Path(manifest.path) if manifest else Path(__file__).resolve().parent
    refs = root / "skills/boltzmann-tools/references"
    canonical = refs / "tool-contracts.v1.json"
    # Older separately installed plugins have not necessarily been migrated yet.
    if canonical.is_file() and json.loads(canonical.read_text(encoding="utf-8-sig")).get("status") == "canonical":
        return canonical
    return refs / "module-registry.v1.json"


def catalog_rows(path=None, *, domain="", query=""):
    data = json.loads((path or registry_path()).read_text(encoding="utf-8-sig"))
    modules = {m["id"]: m for m in data["modules"]}
    rows = []
    tools = list(data["tools"].values()) if isinstance(data["tools"], dict) else data["tools"]
    for tool in [*tools, *data.get("unavailable_entries", [])]:
        if tool.get("status") in {"removed", "ignored"}:
            continue
        module = modules.get(tool.get("module_id"), {})
        row = {"domain": module.get("domain", "Unassigned"),
               "module": module.get("title", "Unassigned"), "name": tool["display_name"],
               "status": tool.get("status", "unknown")}
        fields = [*row.values(), tool.get("job_name", ""), *tool.get("aliases", [])]
        searchable = " ".join(str(v) for v in fields).casefold()
        if domain.casefold() not in (row["domain"] + " " + row["module"]).casefold():
            continue
        q_low = query.casefold()
        q_compact = _compact(query)
        if q_low and q_low not in searchable and not (q_compact and any(q_compact in _compact(v) for v in fields)):
            continue
        rows.append(row)
    return sorted(rows, key=lambda r: (r["status"] != "active", r["domain"], r["module"], r["name"]))
