"""Browse and manage profile capabilities."""

from dataclasses import dataclass
import shlex


_SECTIONS = {
    "Tools": {"toolset", "tool"},
    "Skills": {"skill"},
    "MCP connections": {"MCP", "default MCP"},
    "Plugins": {"plugin"},
}
_PAGE_SIZE = 8
_TOGGLE_LABEL = {"MCP": "connection", "skill": "skill", "toolset": "toolset", "plugin": "plugin"}


@dataclass(frozen=True)
class Capability:
    kind: str
    name: str
    enabled: bool | None
    in_session: bool | None = None
    detail: str = ""
    pending: bool = False
    installed: bool = True
    switch_enabled: bool | None = None
    required: bool = False
    needs_setup: bool = False
    aliases: tuple[str, ...] = ()

    @property
    def toggle_action(self):
        if self.switch_enabled is None or (self.needs_setup and not self.switch_enabled):
            return None
        verb = "Disable" if self.switch_enabled else "Enable"
        return f"{verb} {_TOGGLE_LABEL[self.kind]}"

    @property
    def summary(self):
        if self.kind == "default MCP":
            return "Setup available"
        if self.required:
            return "Required"
        if self.pending:
            return "Pending new conversation"
        if not self.installed or self.needs_setup:
            return "Setup required"
        if self.in_session is True:
            return "In conversation" if self.enabled is not False else "In conversation; disabled in settings"
        if self.enabled is None:
            return "Provider setting"
        return "Enabled" if self.enabled else "Disabled"

    @property
    def description(self):
        if self.kind == "default MCP":
            return "Not configured. No permissions granted.\n" + self.detail
        enabled = "Required" if self.required else "Enabled" if self.enabled else "Disabled"
        current = {None: "Not verified", True: "Listed", False: "Not listed"}[self.in_session]
        pending = "\nActivation: pending a new conversation" if self.pending else ""
        installation = "Configured/installed" if self.installed else "Missing; saved configuration only"
        connection = ""
        if self.kind == "MCP":
            connection = "\nConnection switch: " + ("On" if self.switch_enabled else "Off")
        return (f"Installation: {installation}\nProfile: {enabled}\n"
                f"Conversation: {current}{pending}{connection}\n{self.detail}")


from .inventory_metadata import inventory, profile_label


def _browse(ui, rows, profile, section, query=""):
    page = 0
    while True:
        matches = [r for r in rows if (section == "All" or r.kind in _SECTIONS[section])
                   and query.casefold() in f"{r.kind} {r.name} {r.summary} {r.description}".casefold()]
        pages = max(1, (len(matches) + _PAGE_SIZE - 1) // _PAGE_SIZE)
        page = min(page, pages - 1)
        entries = {f"{r.name} [{r.kind}] — {r.summary}": r
                   for r in matches[page * _PAGE_SIZE:(page + 1) * _PAGE_SIZE]}
        controls = ["Search", "Back", "Done"]
        if query:
            controls.append("Clear search")
        if page + 1 < pages:
            controls.append("Next page")
        if page:
            controls.append("Previous page")
        if any(r.kind == "default MCP" for r in matches):
            controls.append("Set up missing defaults")
        title = f"Capabilities [{profile}] · {section}\n{len(matches)} entries · page {page + 1}/{pages}"
        if query:
            title += f" · search: {query}"
        title += "\nSelect an entry for details. Enabled does not confirm service readiness."
        if not matches:
            title += "\nNo matches. Search again, clear the search, or go Back."
        choice = ui.choose(title, [*entries, *controls])
        if choice in entries:
            row = entries[choice]
            actions = ["Back", "Done"]
            if row.kind == "default MCP":
                actions.insert(0, "Set up connection")
            if row.toggle_action:
                actions.insert(1, row.toggle_action)
            if row.needs_setup and row.installed:
                actions.insert(1, "Configure")
            action = ui.choose(f"{row.name} · {row.kind}\n{row.description}", actions)
            if action != "Back":
                return action, row
            continue
        if choice in {"Back", "Done", "Set up missing defaults"}:
            return choice, None
        if choice == "Search":
            query, page = ui.ask(f"Search {section.lower()} by name or status:"), 0
            continue
        page, query = {
            "Clear search": (0, ""),
            "Next page": (page + 1, query),
            "Previous page": (page - 1, query),
        }[choice]


def run(cli, command, ui=None):
    from .skill_add import WizardUI, Cancelled
    ui = ui or WizardUI(cli, numbered_choices=False)
    setup_started = False
    changed = False
    try:
        args = shlex.split(command)[1:]
        if args == ["setup"]:
            setup_started = True
            from .inventory_setup import setup_defaults
            return setup_defaults(cli, ui)
        query = " ".join(args[1:] if args[:1] == ["search"] else args)
        rows, profile = inventory(cli), profile_label()
        section = "All" if args else None
        while True:
            row = None
            if section is None:
                sections = {f"{name} ({sum(r.kind in kinds for r in rows)})": name
                            for name, kinds in _SECTIONS.items()}
                actions = [*sections, f"All ({len(rows)})", "Search", "Done"]
                if any(r.kind == "default MCP" for r in rows):
                    actions.insert(-1, "Set up missing defaults")
                choice = ui.choose(f"Capabilities [{profile}]\nChoose a category. Local metadata only; no service is contacted.", actions)
                if choice in {"Done", "Set up missing defaults"}:
                    action = choice
                else:
                    section = sections.get(choice, "All")
                    query = ui.ask("Search all capabilities by name or status:") if choice == "Search" else ""
                    action, row = _browse(ui, rows, profile, section, query)
            else:
                action, row = _browse(ui, rows, profile, section, query)
            if row and action == row.toggle_action:
                from .inventory_controls import toggle
                changed = toggle(cli, ui, row) or changed
                rows = inventory(cli)
                continue
            if row and action == "Configure":
                from .inventory_controls import can_change, configure_plugin
                if not can_change(cli, ui):
                    continue
                try:
                    configure_plugin(cli, ui, row.name)
                except ValueError as error:
                    ui.show(str(error))
                    continue
                if row.name == "boltzmann":
                    return
                changed = True
                rows = inventory(cli)
                continue
            if action == "Done":
                ui.show("Capabilities closed." if changed else "Capabilities closed. Nothing changed.")
                return
            if action in {"Set up connection", "Set up missing defaults"}:
                setup_started = True
                from .inventory_setup import setup_defaults
                return setup_defaults(cli, ui, connection=row.name if row else None)
            section, query = None, ""
    except (Cancelled, KeyboardInterrupt, EOFError):
        ui.show("Setup cancelled. Separately approved downloads may remain." if setup_started
                else "Capabilities closed." if changed else "Capabilities closed. Nothing changed.")
    except Exception:
        ui.show("Capability setup could not complete. Approved installations may remain; existing conversation unchanged."
                if setup_started else "Capabilities could not be read.")
