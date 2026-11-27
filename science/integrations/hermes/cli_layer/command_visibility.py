"""Hide instructional Boltzmann shortcuts from command suggestions, not skills."""
from collections.abc import Mapping
from contextlib import contextmanager

_MANAGEMENT_COMMANDS = frozenset({'/boltzmann_tools', '/boltzmann_login', '/boltzmann_logout', '/boltzmann_status'})


@contextmanager
def command_labels():
    """SCI owns provider sign-in; keep its label independent of science plugins."""
    from agent.i18n_layers import register_pack, unregister_pack
    pack = register_pack('en', 'core', {'slash.login.description': 'Sign in with a model provider'},
                         source='SCI command presentation')
    try:
        yield
    finally:
        unregister_pack(pack)


def _boltzmann_instruction(name):
    name = str(name or '').strip().casefold().replace('_', '-')
    return name == 'boltzmann' or name.startswith(('boltzmann:', 'boltzmann-'))


def show_skill_shortcut(command, metadata=None):
    """Keep the catalog command distinct from its agent-facing workflow manual.

    Paths, filenames and other integrations retain their normal suggestions.
    This is a display projection, never a permission decision or a change to
    native skill resolution.
    """
    word = str(command).strip().split(maxsplit=1)[0] if str(command).strip() else ''
    if not word.startswith('/'):
        return True
    word = word.casefold()
    if word in _MANAGEMENT_COMMANDS:
        return True
    if word in {'/add_boltz', '/btw'}:
        return False
    if '/' not in word[1:] and _boltzmann_instruction(word[1:]):
        return False
    if isinstance(metadata, Mapping):
        identifiers = (metadata.get('skill_identifier'), metadata.get('name'))
        if any(_boltzmann_instruction(name) for name in identifiers):
            return False
    return True


def visible_skill_commands(commands):
    """A new display map preserves the native registry and each metadata object."""
    return {command: info for command, info in commands.items()
            if show_skill_shortcut(command, info)}


def _has_logout_state():
    from .boltzmann_logout import has_local_login_state
    return has_local_login_state()


class CommandVisibilityMixin:
    def _build_command_palette_entries(self):
        return [row for row in super()._build_command_palette_entries()
                if show_skill_shortcut(row[0])
                and (row[0].casefold() != '/boltzmann_logout' or
                     _has_logout_state())]
