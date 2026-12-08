"""Profile-local specialist browsing through the same review editor as creation."""
import shlex

from plugins.boltzmann.specialists import store
from science_layer.specialist_wizard import edit, review_text


def browse(cli, ui, query='', *, edit_only=False, view_only=False):
    page = 0
    while True:
        items, errors = store.inventory()
        for error in errors:
            ui.show('Unavailable definition: ' + error)
        if view_only and not items:
            ui.show('No saved specialists in this profile. Use /Create_subagent to create one.')
            return
        if edit_only and not items:
            ui.show('No saved specialists in this profile. Create one to get started.')
            ui.choose('Create a specialist?', ['Create specialist', 'Cancel'])
            return edit(cli, ui)
        matches = [s for s in items.values() if query.casefold() in (s.name + ' ' + s.purpose).casefold()]
        pages = max(1, (len(matches) + 5) // 6)
        page = min(page, pages - 1)
        from science_layer.subagent_package_view import installed_title
        labels = {}
        for item in matches[page * 6:(page + 1) * 6]:
            state = 'setup needed' if item.package_info.get('state') == 'setup_required' else 'enabled' if item.enabled else 'disabled'
            label = f'{installed_title(item)} [{state}] — {item.purpose[:90]}'
            labels[label if label not in labels else label + ' · ' + item.name] = item
        actions = ([*labels, 'Search', 'Done'] if view_only else
                   [*labels, 'Search', 'Create specialist', 'Cancel'] if edit_only else
                   ['Done', 'Create specialist', *labels, 'Search', 'Import definition', 'Running tasks', 'Previous runs'])
        if page + 1 < pages:
            actions.append('Next page')
        if page:
            actions.append('Previous page')
        title = 'Saved specialists'
        if edit_only or view_only:
            from science_layer.profile_label import profile_label
            title = f'Choose a specialist to {"view" if view_only else "edit"} — profile: {profile_label()}'
        choice = ui.choose(f'{title}: {len(matches)}; page {page + 1}/{pages}', actions)
        if choice == 'Done':
            return
        if choice in labels:
            item = labels[choice]
            if view_only:
                ui.show(review_text(item, cli)+f'\nEnabled: {item.enabled}; needs review: {item.needs_review}')
                return
            if edit_only:
                return edit(cli, ui, existing=item)
            ui.show(review_text(item, cli))
            action = ui.choose(item.name, ['Run', 'Edit', 'Duplicate', 'Copy to profile', 'Export definition',
                                          'Disable', 'Delete', 'Back', 'Cancel'])
            if action == 'Back':
                continue
            if action == 'Edit':
                saved = edit(cli, ui, existing=item)
                if saved:
                    from science_layer.specialist_capabilities import enable_dispatch
                    enable_dispatch()
                continue
            args = [action.lower(), item.name]
            if action == 'Run':
                args.append(ui.ask(f'Task for {item.name}:'))
            elif action == 'Copy to profile':
                from plugins.boltzmann.profiles import list_profiles
                args = ['copy', item.name, ui.choose('Destination profile',
                        [r['name'] for r in list_profiles()] + ['Cancel'])]
            elif action == 'Duplicate':
                args.append(ui.ask('Name for the copy:'))
            elif action == 'Export definition':
                args = ['export', item.name, ui.ask('Destination JSON file path:')]
            _dispatch(cli, ui, args)
            if action == 'Run':
                return
        elif choice == 'Create specialist':
            saved = edit(cli, ui)
            if edit_only:
                return saved
            if saved:
                from science_layer.specialist_capabilities import enable_dispatch
                enable_dispatch()
        elif choice == 'Import definition':
            _dispatch(cli, ui, ['import', ui.ask('Local definition JSON path:')])
        elif choice == 'Search':
            query, page = ui.ask('Search name or purpose (use * for all):'), 0
            query = '' if query == '*' else query
        elif choice in ('Running tasks', 'Previous runs'):
            from science_layer.specialist_commands import _history
            _history(cli, ui, [], running_only=choice == 'Running tasks', detail=choice == 'Running tasks')
        else:
            page += 1 if choice == 'Next page' else -1


def _dispatch(cli, ui, args):
    from science_layer.specialist_commands import dispatch
    return dispatch(cli, '/subagent ' + shlex.join(args), ui=ui)
