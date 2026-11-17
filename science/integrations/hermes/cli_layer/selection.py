"""Searchable selection and explicit scientific helper dependencies."""
BOLTZMANN_WORKFLOW_TOOLS=("boltzmann_submit","boltzmann_status","boltzmann_download","boltzmann_upload","boltzmann_fetch_tool_log")

def select_science_items(ui, title, options, *, selected=None, filtered_controls=False):
    """Bounded toggle picker: Done is first even when there are thousands of tools."""
    if not options:
        ui.show(f"{title}: none available here. You can still create the profile.")
        return []
    selected, query, page = list(dict.fromkeys(selected or [])), "", 0
    while True:
        matches = [key for key, desc in options.items() if query in (key + " " + desc).lower()]
        pages = max(1, (len(matches) + 3) // 4)
        page = min(page, pages - 1)
        rows = matches[page * 4:page * 4 + 4]
        labels = {f"{'[selected] ' if key in selected else ''}{key} — {options[key][:100]}".strip(): key for key in rows}
        select_label = "Select matching" if filtered_controls and query else "Select all"
        clear_label = "Clear matching" if filtered_controls and query else "Clear selection"
        controls = ["Done", *labels, select_label, clear_label, "Search"]
        if query:
            controls.append("Clear search")
        if page + 1 < pages:
            controls.append("Next page")
        if page:
            controls.append("Previous page")
        controls.append("Cancel")
        choice = ui.choose(f"{title}: {len(selected)} selected; page {page + 1}/{pages}. " +
                           ("Selection controls apply to the search results." if filtered_controls and query else
                            "Select all/Clear selection apply to the entire section, including hidden search results."), controls)
        if choice == "Done":
            return selected
        if choice == select_label:
            selected = list(dict.fromkeys([*selected, *(matches if filtered_controls and query else options)]))
            continue
        if choice == clear_label:
            selected = [key for key in selected if key not in matches] if filtered_controls and query else []
            continue
        if choice in labels:
            key = labels[choice]
            if key in selected:
                selected.remove(key)
                ui.show(f"Removed: {key}")
            else:
                selected.append(key)
                ui.show(f"Selected: {key}\n{options[key]}\nChoose Done to continue.")
            continue
        actions = {"Search": lambda: (ui.ask("Search by name or description:").lower(), 0),
                   "Clear search": lambda: ("", 0), "Next page": lambda: (query, page + 1),
                   "Previous page": lambda: (query, page - 1)}
        query, page = actions[choice]()

