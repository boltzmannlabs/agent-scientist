"""Searchable selection and explicit scientific helper dependencies."""
BOLTZMANN_WORKFLOW_TOOLS=("boltzmann_submit","boltzmann_status","boltzmann_download","boltzmann_upload","boltzmann_fetch_tool_log")

def select_science_items(ui, title, options, *, selected=None, filtered_controls=False,
                         groups=None, checkboxes=False):
    """Bounded toggle picker: Done is first even when there are thousands of tools."""
    if not options:
        ui.show(f"{title}: none available here. You can still create the profile.")
        return []
    selected, query, page = list(dict.fromkeys(selected or [])), "", 0
    members = {key: set(groups[key]) if groups is not None else {key} for key in options}
    while True:
        matches = [key for key, desc in options.items() if query in (key + " " + desc).lower()]
        pages = max(1, (len(matches) + 3) // 4)
        page = min(page, pages - 1)
        rows = matches[page * 4:page * 4 + 4]
        selected_set = set(selected)
        labels = {}
        for key in rows:
            names = members[key]
            count = len(names & selected_set)
            marker = '[selected] ' if count else ''
            if groups is not None:
                state, box = ('all', 'x') if count == len(names) else ('partial', '~') if count else ('none', ' ')
                marker = f'[{box}] [{state} {count}/{len(names)}] '
            elif checkboxes:
                marker = '[x] ' if count else '[ ] '
            labels[f"{marker}{key} — {options[key][:100]}".strip()] = key
        select_label = "Select matching" if filtered_controls and query else "Select all"
        clear_label = "Clear matching" if filtered_controls and query else "Clear selection"
        controls = ["Done", *labels, select_label, clear_label, "Search"]
        if groups is not None:
            controls.append("Edit individual tools")
        if query:
            controls.append("Clear search")
        if page + 1 < pages:
            controls.append("Next page")
        if page:
            controls.append("Previous page")
        controls.append("Cancel")
        unit = " tools" if groups is not None else ""
        choice = ui.choose(f"{title}: {len(selected)}{unit} selected; page {page + 1}/{pages}. " +
                           ("Selection controls apply to the search results." if filtered_controls and query else
                            "Select all/Clear selection apply to the entire section, including hidden search results."), controls)
        if choice == "Done":
            return selected
        if choice == select_label:
            keys = matches if filtered_controls and query else options
            selected = list(dict.fromkeys([*selected, *(name for key in keys for name in sorted(members[key]))]))
            continue
        if choice == clear_label:
            if filtered_controls and query:
                removed = set().union(*(members[key] for key in matches))
                selected = [name for name in selected if name not in removed]
            else:
                selected = []
            continue
        if groups is not None and choice == "Edit individual tools":
            individual = {name: f"{key}: {description}" for key, group in groups.items()
                          for name, description in group.items()}
            selected = select_science_items(ui, "Individual MCP tools", individual, selected=selected,
                                            filtered_controls=filtered_controls, checkboxes=True)
            continue
        if choice in labels:
            key = labels[choice]
            names = members[key]
            if names <= selected_set:
                selected = [name for name in selected if name not in names]
                if not (groups is not None or checkboxes):
                    ui.show(f"Removed: {key}")
            else:
                selected.extend(sorted(names - selected_set))
                if not (groups is not None or checkboxes):
                    ui.show(f"Selected: {key}\n{options[key]}\nChoose Done to continue.")
            continue
        actions = {"Search": lambda: (ui.ask("Search by name or description:").lower(), 0),
                   "Clear search": lambda: ("", 0), "Next page": lambda: (query, page + 1),
                   "Previous page": lambda: (query, page - 1)}
        query, page = actions[choice]()

