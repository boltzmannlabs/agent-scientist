"""Reviewed Boltzmann login and account presentation for the terminal."""


def account_panel(result):
    """Use SCI's account palette while keeping account fields literal."""
    if not result.authenticated:
        return result.account_panel()
    from hermes_cli.skin_engine import get_active_skin
    from rich.panel import Panel
    from rich.style import Style
    from rich.text import Text
    skin = get_active_skin()
    foreground = skin.get_color('banner_text')
    success = skin.get_color('ui_ok')
    body = Text(style=foreground)
    body.append('Successfully authenticated with Boltzmann.\n\n', style=f'bold {success}')
    for label, value in (('Email', result.email or 'not provided by the service'),
                         ('Available credits', f'{result.credits:,.2f}' if result.credits is not None else 'not provided by the service'),
                         ('Frozen credits', f'{result.frozen_credits:,.2f}' if result.frozen_credits is not None else 'not provided by the service')):
        body.append(label + ': ', style=skin.get_color('hint_text', skin.get_color('banner_dim')))
        color = foreground if label == 'Email' else skin.get_color('banner_title')
        body.append(value, style=f'bold {color}')
        body.append('\n')
    return Panel(body, title=Text('✓ Boltzmann account', style=f'bold {success}'),
                 border_style=skin.get_color('account_border', success),
                 style=Style(color=foreground or None, bgcolor=skin.get_color('account_bg') or None),
                 padding=(1, 2), expand=False)


def _saved_state():
    from plugins.boltzmann.auth import available, current_key
    from plugins.boltzmann.host import read_config, PluginState
    return current_key(), available(), read_config(), PluginState('boltzmann').get('authorization')


def _incomplete(cli, before, *, cancelled=False, error_type=''):
    lead = 'Boltzmann login cancelled.' if cancelled else f'Boltzmann setup did not finish ({error_type}).'
    try:
        after = _saved_state()
    except (OSError, RuntimeError, ValueError):
        detail = ('Saved state could not be confirmed. Review this profile with /boltzmann_status '
                  'before retrying; no automatic retry or credential replacement was attempted.')
    else:
        if before is not None and after == before:
            detail = 'Saved key, authorization and configuration are unchanged.'
        elif after[0] and after[1]:
            detail = ('A key is saved and locally authorized. Runtime activation was not confirmed. '
                      'Use /boltzmann_status to inspect it; do not replace a working key to repair runtime activation.')
        else:
            detail = ('Settings may be partially updated; authorization and activation were not confirmed. '
                      'Run /boltzmann_login to verify this profile’s current key and finish setup.')
    cli._console_print(lead + ' ' + detail)


def run(cli, args='', *, ui=None):
    from hermes_cli.config import is_managed
    from .wizards import Wizard, Cancelled
    from plugins.boltzmann.onboarding import connect, MANAGED_MESSAGE
    from plugins.boltzmann.auth import current_key
    from plugins.boltzmann.authentication import PLATFORM_URL
    words = args.strip().split()
    if any(word not in {'--now', '--replace'} for word in words):
        cli._console_print('Usage: /boltzmann_login [--replace] [--now]. Enter the key in the masked field.')
        return True
    if getattr(cli, '_agent_running', False):
        cli._console_print('Finish or cancel the current turn before configuring Boltzmann.')
        return True
    if is_managed():
        cli._console_print(MANAGED_MESSAGE)
        return True
    before = None
    try:
        before = _saved_state()
        ui = ui or Wizard(cli)
        key = current_key()
        choice = ui.choose('A Boltzmann key is saved for this profile (value hidden).',
            ['Verify existing key', 'Enter a replacement key', 'Cancel']) if key and '--replace' not in words else 'Enter a replacement key'
        if choice == 'Cancel':
            raise Cancelled()
        if choice != 'Verify existing key':
            key = ui.secret('BOLTZMANN_API_KEY', 'Boltzmann API key · ' + PLATFORM_URL)
        result, message = connect(token=key, include_account=False)
        cli._console_print(account_panel(result))
        if result.authenticated and message:
            from rich.text import Text
            cli._console_print(Text(message))
    except (Cancelled, KeyboardInterrupt, EOFError):
        _incomplete(cli, before, cancelled=True)
        return True
    except Exception as error:
        _incomplete(cli, before, error_type=type(error).__name__)
        return True
    if not result.authenticated:
        return True
    cli._sci_boltzmann_ready = True
    try:
        if '--now' in words:
            cli._console_print('Starting a fresh conversation to load Boltzmann. Saved history remains available through /resume.')
            return cli._cmd_new('/new --yes') is not False
        if getattr(getattr(cli, '_app', None), 'is_running', False) and ui.choose(
            'Boltzmann is saved. When should the tools become available?',
            ['Start a new conversation now', 'Keep the current conversation']) == 'Start a new conversation now':
            return cli._cmd_new('/new --yes') is not False
    except (Cancelled, KeyboardInterrupt, EOFError):
        pass  # Only the optional navigation is cancelled; the successful login is retained.
    except Exception:
        cli._console_print('Boltzmann is saved and authorized, but opening a fresh conversation was not confirmed. '
                           'The current login is retained; use /new when ready.')
    return True
