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
