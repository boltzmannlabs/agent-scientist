"""SCI inventory interaction over Hermes-owned profiles and conversation state."""


def dispatch(cli, command, ui=None):
    """Return whether this is an inventory command; handled commands stay local."""
    words = command.strip().split(maxsplit=1)
    if not words:
        return False
    name = words[0].casefold()
    if name not in {'/profile_list', '/boltzmann_tools', '/capabilities'}:
        return False
    from .skill_add import WizardUI
    ui = ui or WizardUI(cli, numbered_choices=name != '/capabilities')
    if name == '/profile_list':
        from .inventory_metadata import list_profiles
        selected = list_profiles(ui)
        if selected is not None:
            cli._sci_activate(selected)
        return True
    if name == '/boltzmann_tools':
        from .inventory_catalog import run_catalog as handler
    else:
        from .inventory_capabilities import run as handler
    previous = getattr(cli, '_sci_inventory_open', False)
    cli._sci_inventory_open = True
    try:
        handler(cli, command, ui)
    finally:
        cli._sci_inventory_open = previous
    return True
