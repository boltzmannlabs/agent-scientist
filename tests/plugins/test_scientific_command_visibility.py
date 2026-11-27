"""Instruction shortcut visibility never removes model-readable skills or grants tools."""
from copy import deepcopy
import json
from types import SimpleNamespace


def test_shortcut_projection_preserves_catalog_paths_and_unrelated_skill_metadata():
    from science_layer.command_visibility import (
        CommandVisibilityMixin, show_skill_shortcut, visible_skill_commands,
    )
    commands = {
        '/boltzmann:tools': {'name': 'boltzmann:tools', 'source': 'plugin'},
        '/boltzmann-tools': {'name': 'boltzmann-tools', 'source': 'filesystem'},
        '/boltzmann_tools': {'description': 'Scientific catalog'},
        '/other:tools': {'name': 'other:tools', 'source': 'plugin'},
        '/boltzmann-antibody-generation': {'name': 'boltzmann-antibody-generation'},
        '/independent-helper': {'name': 'independent-helper'},
    }
    before = deepcopy(commands)
    visible = visible_skill_commands(commands)
    assert set(visible) == set(commands) - {'/boltzmann:tools', '/boltzmann-tools', '/boltzmann-antibody-generation'}
    assert commands == before and all(info is commands[name] for name, info in visible.items())
    for label in ('/BOLTZMANN:TOOLS', ' /boltzmann:tools run this', '/boltzmann-tools',
                  '/boltzmann-random-antibody-generation', '/boltzmann:enzyme-generation', '/add_boltz'):
        assert not show_skill_shortcut(label)
    for label in ('boltzmann-tools', '/tmp/boltzmann-tools', '/boltzmann-tools/README.md',
                  '/boltzmann_tools search enzymes', '/skill boltzmann:tools',
                  '/boltzmann_login', '/boltzmann_status'):
        assert show_skill_shortcut(label)
    assert not show_skill_shortcut('/manual-alias', {'skill_identifier': 'boltzmann:tools'})
    assert show_skill_shortcut('/boltzmann_tools', {'name': 'boltzmann:tools'})
    entries = [(name, 'Skills', str(info)) for name, info in commands.items()]
    class NativePalette:
        def _build_command_palette_entries(self): return entries
    class Palette(CommandVisibilityMixin, NativePalette): pass
    assert [row[0] for row in Palette()._build_command_palette_entries()] == list(visible)
    assert entries[0][0] == '/boltzmann:tools'


def test_hidden_shortcuts_keep_canonical_instruction_module_and_profile_authorization(science_home):
    from agent.skill_commands import get_interactive_skill_commands
    from hermes_cli.plugins import discover_plugins, get_plugin_commands, get_plugin_manager
    from plugins.boltzmann import auth
    from plugins.boltzmann.host import profile_scope, save_secret, update_config
    from tools.registry import registry
    from tools.skills_tool import skill_view
    from science_layer.command_visibility import visible_skill_commands
    from science_layer.cli import ScientistCLI
    homes = [science_home / 'a', science_home / 'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(plugins={'enabled': ['boltzmann']}))
            helper = home / 'skills/independent-helper'
            helper.mkdir(parents=True)
            (helper / 'SKILL.md').write_text('---\nname: independent-helper\ndescription: Independent helper\n---\nFixture instructions.')
            workflow = home / 'skills/boltzmann-random-antibody-generation'
            workflow.mkdir()
            (workflow / 'SKILL.md').write_text('---\nname: boltzmann-random-antibody-generation\ndescription: Workflow fixture\n---\nInternal workflow instructions.')
            discover_plugins(force=True)
            if home == homes[0]:
                save_secret(auth.KEY_NAME, 'fixture-command-visibility')
                auth.authorize_saved_key()
    frozen = 'preserved conversation prompt'
    cli = ScientistCLI.__new__(ScientistCLI)
    cli._cached_system_prompt = frozen
    cli.agent = SimpleNamespace(system_prompt=frozen, tools=[{'name': 'unchanged'}])
    cli._fast_command_available = lambda: False
    for home, authorized in ((homes[0], True), (homes[1], False), (homes[0], True)):
        with profile_scope(home):
            before = (home / 'config.yaml').read_bytes()
            discover_plugins()
            manager = get_plugin_manager()
            entry = registry.get_entry('boltzmann_submit', scope=manager.scope_key)
            assert bool(entry.check_fn()) is authorized
            original = get_interactive_skill_commands()
            assert '/boltzmann:tools' in original
            displayed = visible_skill_commands(original)
            assert '/boltzmann:tools' not in displayed and '/independent-helper' in displayed
            assert '/boltzmann-random-antibody-generation' in original
            assert '/boltzmann-random-antibody-generation' not in displayed
            palette = cli._build_command_palette_entries()
            assert not any(row[0] == '/boltzmann:tools' for row in palette)
            assert not any(row[0] == '/boltzmann-random-antibody-generation' for row in palette)
            assert any(row[0] == '/independent-helper' for row in palette)
            assert 'boltzmann_tools' in get_plugin_commands()
            skill = json.loads(skill_view('boltzmann:tools', preprocess=False, allow_setup=False))
            module = json.loads(skill_view('boltzmann:tools',
                file_path='references/modules/protein-antibody-generation.md', preprocess=False, allow_setup=False))
            assert skill['success'] and 'Boltzmann tools' in skill['content']
            workflow = json.loads(skill_view('boltzmann-random-antibody-generation', preprocess=False, allow_setup=False))
            assert workflow['success'] and 'Internal workflow instructions.' in workflow['content']
            assert module['success'] and 'Random_Antibody_Generation' in module['content']
            assert '/boltzmann:tools' in get_interactive_skill_commands()
            assert bool(entry.check_fn()) is authorized
            assert (home / 'config.yaml').read_bytes() == before
    assert cli._cached_system_prompt is frozen and cli.agent.system_prompt is frozen
    assert cli.agent.tools == [{'name': 'unchanged'}]
