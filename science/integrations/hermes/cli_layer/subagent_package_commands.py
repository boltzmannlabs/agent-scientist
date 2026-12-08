"""Package/catalog commands at the CLI edge; the current agent snapshot is never rebuilt."""
from pathlib import Path

from science_layer.subagent_package_io import open_package

USAGE = ('/subagent package install <path|catalog:id> [--profile main|name] [--name local-name]\n'
         '/subagent package update <local-name> [path|catalog:id]\n'
         '/subagent package resume <local-name>\n/subagent package updates\n/subagent catalog [search text]')


def _destination(ui, name):
    from hermes_constants import get_hermes_home
    from hermes_cli.profiles import list_profile_names, get_profile_dir, profile_exists
    if name is None:
        names = ['main' if n == 'default' else n for n in list_profile_names()]
        labels = {'Current owning profile': get_hermes_home(), **{n: get_profile_dir('default' if n == 'main' else n) for n in names}}
        return labels[ui.choose('Install into which profile? Existing conversations stay unchanged.', [*labels, 'Cancel'])]
    key = 'default' if name == 'main' else name
    if not profile_exists(key):
        raise ValueError('Destination profile does not exist. Use /profile_list.')
    return get_profile_dir(key)


def _install(cli, ui, args, *, local_name=None):
    import argparse
    parser = argparse.ArgumentParser(add_help=False, exit_on_error=False)
    parser.add_argument('source')
    parser.add_argument('--profile')
    parser.add_argument('--name', default=local_name)
    try:
        options, unknown = parser.parse_known_args(args)
    except (argparse.ArgumentError, SystemExit) as exc:
        raise ValueError(USAGE) from exc
    if unknown:
        raise ValueError(USAGE)
    owner = _destination(ui, options.profile)
    from science_layer.subagent_package_install import install
    if options.source.startswith('catalog:'):
        from science_layer.subagent_package_catalog import install as install_catalog
        return install_catalog(options.source[8:], owner, cli, ui, name=options.name)
    with open_package(options.source) as root:
        return install(root, owner, cli, ui, name=options.name, source=str(Path(options.source).expanduser().absolute()))


def browse(cli, ui, args):
    from science_layer.subagent_package_catalog import catalog
    from science_layer.subagent_package_graph import resolve_graph
    from science_layer.subagent_package_view import entrypoints, title, overview
    from science_layer.subagent_package_pending import inventory
    from plugins.boltzmann.host import get_home
    query, page, show_all = ' '.join(args).casefold(), 0, False
    while True:
        rows = catalog()
        visible = rows if show_all else entrypoints(rows)
        matches = {key: row for key, row in visible.items() if query in
                   (title(row['manifest']) + ' ' + key + ' ' + row['manifest']['description']).casefold()}
        labels = {}
        for key, row in list(matches.items())[page * 6:page * 6 + 6]:
            count = len(resolve_graph(rows, [key]))
            label = f"{title(row['manifest'])} — " + (f'Team · {count} agents' if count > 1 else 'Single agent')
            labels[label if label not in labels else label + ' (' + key + ')'] = key
        pending = {'Complete setup: ' + data['name']: data['name'] for data in inventory(get_home())}
        actions = [*pending, *labels, 'Search', 'Entry points only' if show_all else 'Show all packages', 'Done']
        if (page + 1) * 6 < len(matches):
            actions.append('Next page')
        if page:
            actions.append('Previous page')
        choice = ui.choose(f'Subagent catalog: {len(matches)} entries; page {page + 1}. Choose a specialist or team.', actions)
        if choice == 'Done':
            return
        if choice in pending:
            return resume(cli, ui, [pending[choice]])
        if choice == 'Search':
            query, page = (ui.ask('Search package name or purpose:') or '').casefold(), 0
        elif choice in {'Show all packages', 'Entry points only'}:
            show_all, page = not show_all, 0
        elif choice in labels:
            key = labels[choice]
            while True:
                action = ui.choose(title(rows[key]['manifest']), ['View team' if rows[key]['manifest'].get('children') else 'View details', 'Install', 'Back', 'Cancel'])
                if action == 'Install':
                    return _install(cli, ui, ['catalog:' + key])
                if action in {'Back', 'Cancel'}:
                    break
                ui.show(overview(rows, key))
        else:
            page += 1 if choice == 'Next page' else -1


def resume(cli, ui, args):
    if len(args) != 1:
        raise ValueError(USAGE)
    from plugins.boltzmann.host import get_home
    from plugins.boltzmann.specialists.store import load
    from science_layer.subagent_package_pending import read
    from science_layer.subagent_package_install import install
    owner = get_home()
    progress = read(owner, args[0])
    if progress:
        root = Path(progress['sources']) / progress['root_id']
        source = str(root)
    else:
        item = load(args[0])
        from science_layer.subagent_package_view import team_roots
        roots = team_roots(item)
        if roots:
            name = roots[0] if len(roots) == 1 else ui.choose('Complete setup for which owning team?', [*roots, 'Cancel'])
            return resume(cli, ui, [name])
        from science_layer.subagent_package_graph import installed_problem
        if item.enabled and item.package_info.get('state') == 'ready' and not installed_problem(item):
            ui.show('This team is already ready. Use /new to load saved changes.')
            return item
        from science_layer.subagent_package_view import installed_rows
        from science_layer.subagent_package_pending import begin
        root_id, rows = installed_rows(item, owner)
        progress = begin(owner, item.name, root_id, rows, item.package_info.get('source', 'installed package'))
        root = Path(progress['sources']) / root_id
        source = str(root)
    return install(root, owner, cli, ui, name=args[0], source=source)


def view_installed(ui, item):
    from science_layer.subagent_package_view import overview, installed_rows
    root_id, rows = installed_rows(item)
    ui.show(overview(rows, root_id))


def dispatch(cli, ui, args):
    if not args:
        action = ui.choose('Install or manage catalog specialists', ['Catalog', 'Install', 'Complete setup', 'Updates', 'Cancel']).lower()
        if action == 'complete setup':
            from science_layer.subagent_package_pending import inventory
            from plugins.boltzmann.host import get_home
            names = [data['name'] for data in inventory(get_home())]
            if not names:
                ui.show('No unfinished package setup in this profile.'); return
            args = ['resume', ui.choose('Complete setup for which team?', [*names, 'Cancel'])]
        else:
            args = [action, ui.ask('Package folder/ZIP path or catalog:id:')] if action == 'install' else [action]
    action, rest = args[0].lower(), args[1:]
    from science_layer.subagent_package_catalog import updates
    handlers = {'install': _install, 'catalog': browse, 'update': _update, 'resume': resume,
                'updates': lambda c, u, a: updates(u) if not a else _usage()}
    if action in {'export', 'seal', 'validate'}:
        raise ValueError('Contributor preparation is documented in science/subagent-catalog/README.md; '
                         'prepare the package files and test evidence, then open a PR to dev. '
                         'These preparation slash commands are not provided.\n' + USAGE)
    return handlers.get(action, lambda c, u, a: _usage())(cli, ui, rest)


def _usage():
    raise ValueError(USAGE)


def _update(cli, ui, args):
    if not 1 <= len(args) <= 2:
        return _usage()
    from plugins.boltzmann.specialists.store import load
    from hermes_constants import get_hermes_home
    item = load(args[0])
    if not item.package_info:
        raise ValueError('This is not a managed package installation. Install a package under a new name.')
    source = args[1] if len(args) == 2 else 'catalog:' + item.package_info['id']
    # An update always stays in the active owning profile; it never redirects to main.
    from science_layer.subagent_package_install import install
    if source.startswith('catalog:'):
        from science_layer.subagent_package_catalog import package
        with package(source[8:]) as root:
            return install(root, get_hermes_home(), cli, ui, name=item.name, source=source)
    with open_package(source) as root:
        return install(root, get_hermes_home(), cli, ui, name=item.name, source=str(Path(source).absolute()))
