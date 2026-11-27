"""Original SCI status box: read-only verification of the active profile's login."""
from rich.panel import Panel
from rich.style import Style
from rich.text import Text


def status_panel():
    from plugins.boltzmann.auth import available, current_key
    from plugins.boltzmann.nodeapi_helpers import authenticate_api_key
    from plugins.boltzmann.host import get_home, profile_name_for_home
    from hermes_cli.config import load_config_readonly
    from hermes_cli.skin_engine import get_active_skin
    from .inventory_catalog import scientific_access

    skin = get_active_skin()
    name = profile_name_for_home(get_home())
    label = 'main (default)' if name == 'default' else name or 'custom HERMES_HOME'
    body = Text(style=skin.get_color('banner_text'))

    def field(name, value):
        body.append(name + ': ', style=f"bold {skin.get_color('banner_title')}")
        body.append(str(value) + '\n')

    field('Profile', label)
    field('Scientific tools', scientific_access(load_config_readonly()))
    key = current_key()
    if not key:
        field('Status', 'Not logged in — no Boltzmann key saved for this profile.')
        body.append('Run /boltzmann_login to sign in.')
    elif not available():
        field('Status', 'Not logged in — a key is saved, but profile authorization is missing or invalid.')
        body.append('Run /boltzmann_login and verify the existing key.')
    else:
        verification = authenticate_api_key(key)
        if current_key() != key or not available():
            field('Status', 'Login changed during verification. Run /boltzmann_status again.')
        elif not verification.authenticated:
            field('Status', 'Verification failed — current login could not be confirmed.')
            body.append(verification.message)
        else:
            field('Status', 'Logged in — verified with Boltzmann.')
            field('Email', verification.email or 'Not provided by the service')
            for label, value in (('Available credits', verification.credits),
                                 ('Frozen credits', verification.frozen_credits)):
                field(label, f'{value:,.2f}' if value is not None else 'Not provided by the service')
    return Panel(body, title=Text('Boltzmann status', style=f"bold {skin.get_color('banner_title')}"),
                 border_style=skin.get_color('banner_border'),
                 style=Style(color=skin.get_color('banner_text') or None,
                             bgcolor=skin.get_color('terminal_elevated') or None),
                 expand=False)


def run(cli, command):
    if len(command.split()) != 1:
        cli._console_print(Text('Usage: /boltzmann_status (checks the active profile).'))
        return
    cli._console_print(Text('Checking Boltzmann status for the active profile…'))
    try:
        panel = status_panel()
    except (OSError, RuntimeError, ValueError):
        cli._console_print(Text('Could not read Boltzmann status for this profile. No login settings were changed.'))
        return
    cli._console_print(panel)
