"""The agsci launcher selects its own home and never targets a legacy installation."""

import importlib.util
import json
from pathlib import Path

import pytest


def source_checkout():
    from plugins.boltzmann.host import prototype_root
    return prototype_root() / 'distribution'


def load_source(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_installed_profiles_keep_one_home_and_private_runtime(tmp_path, monkeypatch):
    source = source_checkout()
    launcher = load_source('installed_launcher_fixture', source / 'distribution/scripts/launch.py')
    host = load_source('installed_host_fixture', source / 'science/integrations/hermes/host.py')
    home = tmp_path / '.agentsci'
    release = home / 'runtime/releases' / ('a' * 32)
    release.mkdir(parents=True)
    (release / '.agsci-release.json').write_text(json.dumps({'runtime': 'candidate', 'surface': 'web'}))
    (home / 'config.yaml').write_text('{}')
    old = tmp_path / '.sci'
    old.mkdir()
    old_config = old / 'config.yaml'
    old_config.write_text('fixture: keep this')
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(launcher, 'BASE', release)
    monkeypatch.setattr(host, 'prototype_root', lambda: release)
    monkeypatch.setenv('HERMES_HOME', str(old))
    monkeypatch.setenv('SCI_HOME', str(old))
    monkeypatch.setenv('BOLTZMANN_API_KEY', 'fixture-not-inherited')

    for profile, expected in (('main', home), ('review', home / 'profiles/review'), ('main', home)):
        selected, env = launcher.environment('candidate', profile)
        assert selected == expected
        assert Path(env['HERMES_HOME']) == expected
        assert Path(env['HERMES_INSTALL_ROOT']) == release / 'builds/candidate'
        assert Path(env['HERMES_DESKTOP_USER_DATA_DIR']) == expected / 'desktop'
        assert Path(env['HERMES_GATEWAY_LOCK_DIR']) == home / '.runtime/gateway-locks'
        assert 'SCI_HOME' not in env and 'BOLTZMANN_API_KEY' not in env
        assert launcher.inherited_selection(env)['profile'] == profile
        with host.profile_scope(expected):
            assert host.get_home() == expected

    assert old_config.read_text() == 'fixture: keep this'
    assert not (tmp_path / '.hermes').exists()
    assert not host.owns_home(old) and not host.owns_home(release)
    with pytest.raises(ValueError, match='owning Agent Scientist home'):
        launcher.checked_state_path(old)
    assert launcher.data_root('candidate', 'isolated-test') == release / 'data/isolated-test/candidate'


def test_public_launcher_collision_is_refused_before_state_creation(tmp_path, monkeypatch):
    scripts = source_checkout() / 'distribution/scripts'
    monkeypatch.syspath_prepend(str(scripts))
    installer = load_source('installed_setup_fixture', scripts / 'install_agsci.py')
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    command = bin_dir / ('agsci.cmd' if installer.os.name == 'nt' else 'agsci')
    command.write_text('existing launcher')
    home = tmp_path / '.agentsci'
    with pytest.raises(ValueError, match='already occupied'):
        installer.install_agsci(home, bin_dir, 'cli')
    assert command.read_text() == 'existing launcher'
    assert not home.exists()


def test_exit_summary_resumes_the_saved_chat_in_its_owning_profile(tmp_path, monkeypatch, capsys):
    from datetime import datetime
    import os
    import shlex

    from hermes_state import SessionDB
    from plugins.boltzmann import host
    from science_layer.background_chat_launch import _classic_target, _resolve_session
    from science_layer.cli import ScientistCLI

    launcher = load_source('installed_exit_launcher', source_checkout() / 'distribution/scripts/launch.py')
    root = tmp_path / '.agentsci'
    monkeypatch.setattr(host, 'state_root', lambda: root)
    title = 'Review "quoted" notes #3 and $HOME'

    for index, profile in enumerate(('main', 'research', 'profile:main')):
        home = launcher.profile_path(root, profile)
        home.mkdir(parents=True, exist_ok=True)
        session_id = 'local-' + str(index) * 64
        with host.profile_scope(home), SessionDB(home / 'state.db') as db:
            db.create_session(session_id, 'cli')
            assert db.set_session_title(session_id, title)
            cli = ScientistCLI.__new__(ScientistCLI)
            cli.session_id = session_id
            cli.session_start = datetime.now()
            cli.conversation_history = [{'role': 'user', 'content': 'fixture'}]
            cli._session_db = db
            cli._print_exit_summary(clear_screen=False)

        hints = [shlex.split(line.strip()) for line in capsys.readouterr().out.splitlines()
                 if line.startswith(('  agsci ', '  hermes '))]
        prefix = ['agsci'] if profile == 'main' else ['agsci', '-p', profile]
        assert hints[0] == [*prefix, '--resume', session_id]
        if os.name != 'nt':
            assert hints[1] == [*prefix, f'--resume={title}']
        for hint in hints:
            selected = hint[2] if hint[1] == '-p' else 'main'
            target = _classic_target(hint[3:] if hint[1] == '-p' else hint[1:])
            assert _resolve_session(launcher.profile_path(root, selected), target) == session_id
