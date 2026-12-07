"""Prepare package graphs with the existing installer; publish parents after their children."""
from pathlib import Path
from contextlib import nullcontext

from plugins.boltzmann.specialists.store import inventory, load, save, validate_name
from science_layer.subagent_package_graph import CHILDREN, bindings, child_requirements, installed_problem, resolve_graph
from science_layer.subagent_package_schema import validate


def _sources(root, source):
    """Resolve only declared sibling packages or the current reviewed catalog."""
    from science_layer.subagent_package_catalog import catalog
    root = Path(root)
    manifest, files, digest = validate(root)
    rows = {manifest['id']: {'manifest': manifest, 'digest': digest, 'path': str(root), 'files': files}}
    pending, release = [manifest['id']], None
    while pending:
        key = pending.pop()
        for child in child_requirements(rows[key]['manifest']):
            package_id = child['package']
            if package_id in rows:
                continue
            sibling = root.parent / package_id
            if not source.startswith('catalog:') and (sibling / 'manifest.yaml').exists():
                value, _, digest = validate(sibling)
                rows[package_id] = {'manifest': value, 'digest': digest, 'path': str(sibling)}
            else:
                release = catalog() if release is None else release
                if package_id not in release:
                    raise ValueError(f"{key}/{child['role']}: missing child package {package_id}; provide its sibling folder or release catalog entry")
                rows[package_id] = release[package_id]
            pending.append(package_id)
    return manifest['id'], rows


def _unused_name(base, occupied):
    base = base[:64]
    name, number = base, 2
    while name in occupied:
        suffix = '-' + str(number)
        name = base[:64 - len(suffix)] + suffix
        number += 1
    return name


def _candidate(items, row, children, owner):
    from plugins.boltzmann.specialists.extensions import extension_home, fingerprint
    from science_layer.subagent_package_install import definition_digest
    expected = bindings(row['manifest'], children)
    for item in items.values():
        info = item.package_info
        if (info.get('id') != row['manifest']['id'] or info.get('version') != row['manifest']['version'] or
                info.get('digest') != row['digest'] or info.get('definition_digest') != definition_digest(item)):
            continue
        if info.get('resolved', {}).get(CHILDREN, {}) != expected:
            continue
        home = extension_home(item, owner=owner)
        if home is None or fingerprint(home) != item.extension_revision:
            continue
        if item.enabled and not item.needs_review and info.get('state') == 'ready':
            return item, False
        if info.get('state') == 'setup_required':
            return item, True
    return None, False


def _unchanged_parent(item, row, owner):
    from plugins.boltzmann.specialists.extensions import extension_home
    from science_layer.subagent_package_io import execution_digest
    info = item.package_info
    if info.get('id') != row['manifest']['id'] or info.get('version') != row['manifest']['version']:
        return False
    if info.get('digest') == row['digest']:
        return True
    private = extension_home(item, owner=owner)
    if private is None:
        return False
    _, files, _ = validate(private / 'package', require_lock=True)
    return execution_digest(files) == execution_digest(row['files'])


def install_hierarchy(root, owner, cli, ui, *, name, source):
    from science_layer.subagent_package_install import _existing, _install_locked, check_compatibility, definition_digest
    from science_layer.specialist_children import apply_limits, review_limits
    from science_layer.subagent_package_view import overview, owner_tools, missing_summary, title
    from science_layer import subagent_package_pending as pending
    package_id, rows = _sources(root, source)
    order = resolve_graph(rows, [package_id])
    rows = {key: rows[key] for key in order}
    for row in rows.values():
        check_compatibility(row['manifest'])
    items = inventory()[0]
    name = name or rows[package_id]['manifest']['name']
    validate_name(name)
    current = items.get(name)
    changed = bool(current and _unchanged_parent(current, rows[package_id], owner) and
                   installed_problem(current, owner=owner, rows=rows))
    selection = _existing(ui, items, name, rows[package_id]['manifest'], rows[package_id]['digest'],
                          hierarchy_changed=changed)
    name, previous, _ = selection
    available = owner_tools(owner)
    ui.show(overview(rows, package_id, available))
    ui.choose('Prepare this package/team in the selected profile?', ['Prepare team', 'Cancel'])
    progress = pending.begin(owner, name, package_id, rows, source)
    owner_workflow = next((dep for dep in rows[package_id]['manifest']['dependencies'] if dep.get('owner_workflow')), None)
    if owner_workflow and not progress.get('owner_reviewed'):
        if len(rows) != 1:
            raise ValueError('The reviewed combined route workflow is installed through its standalone entry point.')
        from science_layer.subagent_package_owner_workflow import review
        review(owner, name, ui)
        progress['owner_reviewed'] = True
        pending.write(owner, progress)
    selected, staged, occupied = {}, [], set(items) | {name}
    occupied.update(item.name for item in progress['prepared'].values())
    for key in order:
        row = rows[key]
        child_bindings = {c['role']: selected[c['package']] for c in child_requirements(row['manifest'])}
        retained = progress['prepared'].get(key)
        if retained is not None:
            live = items.get(retained.name)
            if live and live.extension_id == retained.extension_id:
                if live.package_info.get('definition_digest') != definition_digest(live):
                    raise ValueError('Local capability edits are preserved; review them or install the package under a new name: ' + live.name)
                retained = live
            from plugins.boltzmann.specialists.extensions import extension_home, fingerprint
            if (retained.package_info.get('definition_digest') != definition_digest(retained)
                    or fingerprint(extension_home(retained)) != retained.extension_revision):
                raise ValueError('Retained setup changed. Review its private files before resuming: ' + retained.name)
            expected_children = bindings(row['manifest'], child_bindings)
            same_children = retained.package_info['resolved'].get(CHILDREN, {}) == expected_children
            inherited = {tool for tool in row['manifest']['tools'] if not tool.startswith('mcp:')} - {'sci_specialist_run'}
            if retained.enabled and same_children and inherited <= available | set(retained.private_tools):
                selected[key] = retained
                if retained.name not in items:
                    staged.append((retained, None))
                elif items[retained.name].revision != retained.revision:
                    # The working lead may be an older revision during an update.
                    if key == package_id and previous:
                        staged.append((retained, previous))
                    else:
                        raise ValueError('A retained specialist was edited; saved definitions are unchanged.')
                ui.show('Reusing completed preparation: ' + title(row['manifest']))
                continue
            choice = (retained.name, retained, True)
            original = items.get(retained.name)
        elif key == package_id:
            choice, original = selection, previous
        else:
            candidate, resume = _candidate(items, row, child_bindings, owner)
            inherited = {tool for tool in row['manifest']['tools'] if not tool.startswith('mcp:')} - {'sci_specialist_run'}
            if candidate and not resume and not inherited <= available | set(candidate.private_tools):
                candidate = None
            if candidate and not resume:
                selected[key] = candidate
                ui.show('Reusing reviewed child: ' + title(row['manifest']))
                continue
            local = candidate.name if candidate else _unused_name(name + '-' + row['manifest']['name'], occupied)
            choice, original = (local, candidate, resume), candidate
        def checkpoint(item, key=key):
            progress['prepared'][key] = item
            pending.write(owner, progress)
        source_root = Path(progress['sources']) / key
        child_source = 'catalog:' + key if source.startswith('catalog:') else str(source_root)
        item = _install_locked(source_root, owner, cli, ui, name=choice[0],
                               source=source if key == package_id else child_source, selection=choice,
                               child_bindings=child_bindings, publish=False, expected_digest=row['digest'],
                               reviewed=True, checkpoint=checkpoint)
        selected[key] = item
        occupied.add(item.name)
        staged.append((item, original))
    lead = selected[package_id]
    if not lead.enabled:
        ui.show('Setup needed — ' + title(rows[package_id]['manifest']) + '\n' + missing_summary(selected.values())
                + '\nUse /subagent package resume ' + name + ' after completing the missing setup.')
    if previous and previous.enabled and previous.package_info.get('state') == 'ready' and not lead.enabled:
        raise ValueError('New team setup is incomplete. The existing working hierarchy was preserved; '
                         'use /subagent package resume ' + name + ' to continue retained preparation.')
    prepared = {**items, **{item.name: item for item, _ in staged}}
    depth = review_limits(ui, lead, items=prepared) if lead.enabled else None
    ui.choose('Finish team installation',
              ['Enable complete team for the next conversation' if lead.enabled else 'Save setup progress', 'Cancel'])
    staged_names = {item.name for item, _ in staged}
    for item in selected.values():
        if item.name not in staged_names and load(item.name, owner).revision != item.revision:
            raise ValueError('Child specialist changed during team review; existing hierarchy preserved.')
    if depth is not None:
        apply_limits(depth)
    from science_layer.subagent_package_owner_workflow import activate
    from plugins.boltzmann.specialists.extensions import extension_home
    activation = activate(owner, extension_home(lead), lead, owner_workflow) if owner_workflow and lead.enabled else nullcontext()
    with activation:
        published = {}
        for item, original in staged:
            published[item.name] = save(item, expected_revision=original.revision if original else None)
            key = next(key for key, member in selected.items() if member.name == item.name)
            progress['prepared'][key] = published[item.name]
            pending.write(owner, progress)
    lead = published.get(lead.name, lead)
    if lead.enabled:
        from .specialist_capabilities import enable_dispatch
        enable_dispatch()
        pending.finish(owner, name)
    ui.show('Installed ' + title(rows[package_id]['manifest']) + ': ' +
            ('ready; use /new, then /subagent run ' + lead.name + ' <task>.' if lead.enabled else
             'setup needed; choose Complete setup for the team.') +
            '\n' + str(len(selected)) + ' agent(s); individual permissions preserved.')
    return lead
