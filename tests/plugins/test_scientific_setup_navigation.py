"""Setup control flow must leave the menu before returning to its wizard owner."""
import sys

import pytest


def test_setup_cancel_back_and_interrupt_leave_real_menu_without_loop_errors(science_home, monkeypatch):
    from prompt_toolkit.application import Application, create_app_session
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    from hermes_cli import curses_ui as menus, setup
    from plugins.boltzmann.host import profile_scope, update_config
    monkeypatch.setitem(sys.modules, 'curses', None)
    monkeypatch.setattr(sys.stdin, 'isatty', lambda: True)
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    homes = [science_home / 'a', science_home / 'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(model={'provider': 'custom', 'default': home.name}))
    before = [(home / 'config.yaml').read_bytes() for home in homes]
    original = Application.run
    escaped = []
    for home in (homes[0], homes[1], homes[0]):
        for keys, expected in (('\x1b', setup._SetupCancelled),
                               ('\x1b[D', setup._SetupGoBack),
                               ('\x03', setup._SetupCancelled)):
            with profile_scope(home), create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
                def drive(app, *args, **kwargs):
                    def start():
                        def failed(loop, context):
                            escaped.append(context)
                            if not app.is_done:
                                app.exit(exception=AssertionError('Setup control flow escaped its menu callback'))
                        app.loop.set_exception_handler(failed)
                        app.loop.call_later(3, lambda: None if app.is_done else app.exit(
                            exception=AssertionError('Menu did not return to its owner')))
                        pipe.send_text(keys)
                    return original(app, *args, pre_run=start, set_exception_handler=False, **kwargs)
                monkeypatch.setattr(Application, 'run', drive)
                with setup._setup_navigation_scope(), pytest.raises(expected):
                    setup._SETUP_NAVIGATION.get().section_index = 1
                    menus.curses_radiolist('Provider setup', ['Fixture provider'], cancel_returns=-1)
    assert not escaped
    assert [(home / 'config.yaml').read_bytes() for home in homes] == before


def test_native_provider_picker_keeps_provider_name_and_active_marker_across_profiles(science_home):
    from hermes_cli import main
    from hermes_cli.plugins import discover_plugins
    from providers import get_provider_profile
    from plugins.boltzmann.host import profile_scope, read_config, update_config
    homes = [science_home / 'a', science_home / 'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(plugins={'enabled': ['boltzmann']}))
    for home in (homes[0], homes[1], homes[0]):
        with profile_scope(home):
            before = (home / 'config.yaml').read_bytes()
            discover_plugins(force=True)
            provider = get_provider_profile('boltzmann_models')
            rows, selected = main._build_provider_picker_rows(read_config(), provider.name,
                {provider.name: provider.display_name}, {})
            key, label, members = rows[selected]
            assert key == provider.name and provider.display_name in label
            assert label.startswith(provider.display_name) and 'currently active' in label
            assert not members
            assert (home / 'config.yaml').read_bytes() == before


def test_blank_slate_keeps_scientific_toolsets_and_full_setup_preserves_boltzmann(science_home, monkeypatch):
    from hermes_cli import curses_ui, setup as native_setup, setup_quick
    from plugins.boltzmann import auth, onboarding
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import read_config, update_config
    from science_layer import setup as sci_setup

    cfg = {}
    setup_quick._blank_slate_minimal_toolsets(cfg)
    assert 'boltzmann' in cfg['platform_toolsets']['cli']
    assert 'science_specialists' in cfg['platform_toolsets']['cli']
    disabled = set(cfg.get('agent', {}).get('disabled_toolsets') or ())
    assert 'boltzmann' not in disabled and 'science_specialists' not in disabled

    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda _key: AuthenticationResult(True, 'verified'))
    onboarding.verify_and_save(token='fixture-key')
    assert auth.available()

    def simulate_wizard(_args):
        def strip(c):
            c.setdefault('platform_toolsets', {})['cli'] = ['file', 'skills', 'terminal', 'vision']
            c.setdefault('agent', {})['disabled_toolsets'] = ['boltzmann', 'science_specialists', 'web']
        update_config(strip)

    monkeypatch.setattr(curses_ui, 'curses_radiolist', lambda *_a, **_k: 2)
    monkeypatch.setattr(native_setup, 'run_setup_wizard', simulate_wizard)
    assert sci_setup._run() == 0

    final = read_config()
    assert 'boltzmann' in final['platform_toolsets']['cli']
    assert 'boltzmann' in final['plugins']['enabled']
    assert 'boltzmann' not in (final.get('agent', {}).get('disabled_toolsets') or ())
    assert final['science']['modules'] == ['*']
