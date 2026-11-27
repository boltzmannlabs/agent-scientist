"""Scientific names come from the same contract registry execution validates."""
import json
from pathlib import Path
import shlex
from .auth import available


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
        searchable = " ".join([*row.values(), *tool.get("aliases", [])]).casefold()
        if domain.casefold() not in (row["domain"] + " " + row["module"]).casefold():
            continue
        if query.casefold() not in searchable:
            continue
        rows.append(row)
    return sorted(rows, key=lambda r: (r["status"] != "active", r["domain"], r["module"], r["name"]))
