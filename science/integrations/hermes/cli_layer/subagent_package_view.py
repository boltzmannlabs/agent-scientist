"""Readable entry points, requirement reviews and owning-profile availability."""
from collections import defaultdict

from science_layer.subagent_package_graph import child_requirements, resolve_graph


def title(manifest):
    return manifest.get('display_name') or manifest['name'].replace('-', ' ').replace('_', ' ').capitalize()


def entrypoints(rows):
    internal = {c['package'] for row in rows.values() for c in child_requirements(row['manifest'])}
    return {key: row for key, row in rows.items() if row['manifest'].get('entrypoint', key not in internal)}


def owner_tools(owner):
    from hermes_cli.config import read_user_config_raw
    from hermes_cli.tools_config import _get_platform_tools
    from tools.delegate_tool_results import _CHILD_CONSTRUCTION_LOCK
    import model_tools
    cfg = read_user_config_raw(owner / 'config.yaml')
    with _CHILD_CONSTRUCTION_LOCK:
        previous = list(model_tools._last_resolved_tool_names)
        try:
            return {row['function']['name'] for row in model_tools.get_tool_definitions(
                sorted(_get_platform_tools(cfg, 'cli', include_default_mcp_servers=False)),
                disabled_toolsets=cfg.get('agent', {}).get('disabled_toolsets', []),
                quiet_mode=True, skip_tool_search_assembly=True)}
        finally:
            model_tools._last_resolved_tool_names = previous


def overview(rows, root, available=None):
    order = resolve_graph(rows, [root])
    lines, seen = [], set()
    def walk(key, role='', indent=''):
        manifest = rows[key]['manifest']
        reused = key in seen
        lines.append(f'{indent}{role + ": " if role else ""}{title(manifest)} ({manifest["version"]})'
                     + (' — shared agent' if reused else '') + '\n' + indent + '  ' + manifest['description'])
        if reused:
            return
        seen.add(key)
        for child in child_requirements(manifest):
            walk(child['package'], child['role'].replace('-', ' '), indent + '  ')
    walk(root)
    tools, skills, services = defaultdict(list), defaultdict(list), defaultdict(list)
    for key in order:
        manifest = rows[key]['manifest']
        label = title(manifest)
        for tool in manifest['tools']:
            tools[tool].append(label)
        for skill in manifest['skills']:
            skills[skill['id'] + (' (included)' if skill['kind'] == 'package' else ' (owning profile)')].append(label)
        for dep in manifest['dependencies']:
            services[f'{dep["kind"]}: {dep["id"]} (private setup/review)'].append(label)
    available_skills = set()
    if available is not None:
        from tools.skills_tool import find_all_skills, _is_skill_disabled
        from hermes_cli.plugins import get_plugin_manager
        available_skills = {row['name'] for row in find_all_skills() + get_plugin_manager().list_plugin_skill_metadata()
                            if not _is_skill_disabled(row['name'])}
    lines.append(f'\n{len(order)} agent(s). Requirements are reviewed together; grants remain individual.')
    for heading, grouped in (('Tools', tools), ('Skills', skills), ('Services / programs', services)):
        if grouped:
            lines.append(heading + ':')
        for requirement, members in grouped.items():
            state = ''
            if heading == 'Tools' and available is not None:
                state = ' — available' if requirement in available else ' — setup needed'
                if requirement == 'sci_specialist_run':
                    state = ' — supplied by the reviewed team'
            if heading == 'Skills' and available is not None and requirement.endswith('(owning profile)'):
                state = ' — available' if requirement.rsplit(' (', 1)[0] in available_skills else ' — setup needed'
            lines.append(f'  {requirement}{state}: {", ".join(members)}')
    lines.append('Uses the destination profile. Private connections still require their own review. '
                 'Current conversations keep their existing tools and prompt.')
    return '\n'.join(lines)


def missing_summary(items):
    grouped = defaultdict(list)
    for item in items:
        for problem in item.package_info.get('missing', []):
            if problem.startswith('Child role needs setup/review:'):
                continue
            grouped[problem].append(item.name)
    lines = []
    for problem, names in grouped.items():
        lines.append(f'{problem}\n  Affects {len(names)} agent(s): {", ".join(names)}')
    if any('web_search' in problem or 'web_extract' in problem for problem in grouped):
        lines.append('Complete web search/extraction setup once in the owning profile using /capabilities, '
                     'then choose Complete setup for this team. Explicit tool disables are respected.')
    return '\n'.join(lines) or 'Required child setup or review is unfinished. Choose Complete setup for the team.'


def team_roots(item, items=None):
    from plugins.boltzmann.specialists.store import inventory
    items = inventory()[0] if items is None else items
    found = set()
    def ascend(name, seen):
        parents = [p.name for p in items.values() if p.package_info and name in p.children]
        if not parents:
            found.add(name)
        for parent in parents:
            if parent not in seen:
                ascend(parent, seen | {parent})
    ascend(item.name, {item.name})
    return sorted(found - {item.name})


def installed_title(item):
    from plugins.boltzmann.specialists.extensions import extension_home
    if not item.package_info:
        return item.name
    home = extension_home(item)
    if home is not None:
        path = home / 'package/manifest.yaml'
        if path.is_file():
            import hermes_yaml
            manifest = hermes_yaml.safe_load(path.read_text(encoding='utf-8-sig'))
            if isinstance(manifest, dict) and manifest.get('id') == item.package_info.get('id'):
                return title(manifest)
    return item.package_info['id'].replace('-', ' ').replace('_', ' ').capitalize()


def installed_rows(lead, owner=None):
    """Inspect exact installed bindings even when the original ZIP/folder is gone."""
    from plugins.boltzmann.specialists.store import load
    from plugins.boltzmann.specialists.extensions import extension_home
    from science_layer.subagent_package_schema import validate
    from science_layer.subagent_package_graph import CHILDREN
    rows = {}
    def visit(item):
        root = extension_home(item, owner=owner) / 'package'
        manifest, files, digest = validate(root, require_lock=True)
        key = manifest['id']
        if key in rows:
            if rows[key]['digest'] != digest:
                raise ValueError('Installed team contains conflicting versions of ' + key)
            return
        rows[key] = {'manifest': manifest, 'files': files, 'digest': digest, 'path': str(root)}
        for binding in item.package_info.get('resolved', {}).get(CHILDREN, {}).values():
            if binding['name'] not in item.children:
                raise ValueError('Installed child grants changed; review the team before setup.')
            child = load(binding['name'], owner)
            if child.package_info.get('id') != binding['package']:
                raise ValueError('Installed child was replaced; review the team before setup.')
            visit(child)
    visit(lead)
    resolve_graph(rows, [lead.package_info['id']])
    return lead.package_info['id'], rows
