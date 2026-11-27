"""Profile inventory from local metadata and the existing conversation; never probes."""

from dataclasses import dataclass
import shlex


_SECTIONS = {
    "Tools": {"tool"},
    "Skills": {"skill"},
    "MCP connections": {"MCP", "default MCP"},
    "Plugins": {"plugin"},
    "Service providers": {"provider"},
}
_PAGE_SIZE = 8


@dataclass(frozen=True)
class Capability:
    kind: str
    name: str
    enabled: bool | None
    in_session: bool | None = None
    detail: str = ""
    pending: bool = False
    installed: bool = True

    @property
    def summary(self):
        if self.kind == "default MCP":
            return "Setup available"
        if self.pending:
            return "Pending new conversation"
        if not self.installed:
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
        enabled = {None: "Not verified; managed by provider settings", True: "Enabled", False: "Disabled"}[self.enabled]
        current = {None: "Not verified", True: "Listed", False: "Not listed"}[self.in_session]
        pending = "\nActivation: pending a new conversation" if self.pending else ""
        installation = "Configured/installed" if self.installed else "Missing; saved configuration only"
        return (f"Installation: {installation}\nProfile: {enabled}\n"
                f"Conversation: {current}{pending}\n{self.detail}")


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
                actions.insert(0, "Set up missing defaults")
            action = ui.choose(f"{row.name} · {row.kind}\n{row.description}", actions)
            if action != "Back":
                return action
            continue
        if choice in {"Back", "Done", "Set up missing defaults"}:
            return choice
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
                    action = _browse(ui, rows, profile, section, query)
            else:
                action = _browse(ui, rows, profile, section, query)
            if action == "Done":
                ui.show("Capabilities closed. Nothing changed.")
                return
            if action == "Set up missing defaults":
                setup_started = True
                from .inventory_setup import setup_defaults
                return setup_defaults(cli, ui)
            section, query = None, ""
    except (Cancelled, KeyboardInterrupt, EOFError):
        ui.show("Setup cancelled. Separately approved downloads may remain." if setup_started
                else "Capabilities closed. Nothing changed.")
    except Exception:
        ui.show("Capability setup could not complete. Approved installations may remain; existing conversation unchanged."
                if setup_started else "Capabilities could not be read. No settings changed.")
