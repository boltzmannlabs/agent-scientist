"""Functional tests proving Agent Scientist isolates itself from standalone Hermes and uses `sci` branding."""

from __future__ import annotations

import importlib
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest


def _source_root() -> Path:
    override = os.environ.get('SCI_SOURCE_CHECKOUT')
    if override:
        return Path(override)
    for candidate in Path(__file__).resolve().parents:
        if (candidate / 'distribution/scripts/launch.py').is_file():
            return candidate
    raise RuntimeError('Agent Scientist checkout not found above this test file')


ROOT = _source_root()


def _load_launch():
    import importlib.util
    spec = importlib.util.spec_from_file_location('sci_launch_isolation_fixture', ROOT / 'distribution/scripts/launch.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_launch_environment_sets_sci_command_name_and_non_colliding_api_port(tmp_path, monkeypatch):
    launch = _load_launch()
    monkeypatch.delenv('API_SERVER_PORT', raising=False)
    monkeypatch.delenv('SCI_COMMAND_NAME', raising=False)
    _, env = launch.environment('candidate', state_set=f'isolation-{tmp_path.name}')
    assert env['SCI_COMMAND_NAME'] == 'sci'
    assert env['API_SERVER_PORT'] == '8652'

    monkeypatch.setenv('API_SERVER_PORT', '9042')
    _, env2 = launch.environment('candidate', state_set=f'isolation2-{tmp_path.name}')
    assert env2['API_SERVER_PORT'] == '9042'


def test_relaunch_ignores_standalone_hermes_when_in_sci_mode(tmp_path, monkeypatch):
    import hermes_cli.relaunch as relaunch

    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    hermes_bin = bin_dir / 'hermes'
    hermes_bin.write_text('#!/bin/sh\necho standalone\n', encoding='utf-8')
    hermes_bin.chmod(0o755)

    monkeypatch.setenv('SCI_COMMAND_NAME', 'sci')
    monkeypatch.setenv('PATH', str(bin_dir))
    monkeypatch.setattr(sys, 'argv', [str(tmp_path / 'entry.py'), '-p', 'alpha'])

    # Never fall back to standalone `hermes` when `sci` is absent.
    assert relaunch.resolve_hermes_bin() is None
    argv = relaunch.build_relaunch_argv(['--resume', 'sess_1'])
    assert argv[:3] == [sys.executable, '-m', 'science_layer.entry']
    assert '-p' in argv and 'alpha' in argv and '--resume' in argv

    # When `sci` is on PATH, resolve `sci` instead of `hermes`.
    sci_bin = bin_dir / 'sci'
    sci_bin.write_text('#!/bin/sh\n# Agent Scientist managed launcher\n', encoding='utf-8')
    sci_bin.chmod(0o755)
    assert relaunch.resolve_hermes_bin() == str(sci_bin)
    argv2 = relaunch.build_relaunch_argv(['--resume', 'sess_1'])
    assert argv2[0] == str(sci_bin)


def test_uninstall_preserves_standalone_hermes_wrappers_and_shell_configs(tmp_path, monkeypatch):
    import hermes_cli.uninstall as uninstall

    fake_home = tmp_path / 'user'
    local_bin = fake_home / '.local' / 'bin'
    local_bin.mkdir(parents=True)
    standalone_hermes = local_bin / 'hermes'
    standalone_acp = local_bin / 'hermes-acp'
    sci_bin = local_bin / 'sci'
    standalone_hermes.write_text('#!/bin/sh\n# hermes_cli wrapper\n', encoding='utf-8')
    standalone_acp.write_text('#!/bin/sh\n# hermes-agent acp\n', encoding='utf-8')
    sci_bin.write_text('#!/bin/sh\n# Agent Scientist managed launcher\n', encoding='utf-8')

    bashrc = fake_home / '.bashrc'
    bashrc.write_text('# Hermes Agent\nexport PATH="$HOME/.hermes/bin:$PATH"\n', encoding='utf-8')

    sci_win_bin = fake_home / '.sci' / 'bin'
    sci_win_bin.mkdir(parents=True)
    (sci_win_bin / 'sci.cmd').write_text('@echo off\r\n', encoding='utf-8')
    hermes_win_bin = tmp_path / 'hermes_root' / 'bin'
    hermes_win_bin.mkdir(parents=True)
    (hermes_win_bin / 'hermes.exe').write_text('exe', encoding='utf-8')

    monkeypatch.setenv('SCI_COMMAND_NAME', 'sci')
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: fake_home))
    import hermes_constants
    monkeypatch.setattr(hermes_constants, 'get_default_hermes_root', lambda: tmp_path / 'hermes_root')

    removed = uninstall.remove_wrapper_script()
    assert removed == [sci_bin]
    assert standalone_hermes.is_file()
    assert standalone_acp.is_file()
    assert not sci_bin.exists()

    assert uninstall.remove_path_from_shell_configs() == []
    assert '.hermes/bin' in bashrc.read_text(encoding='utf-8')
    assert uninstall.remove_hermes_env_vars_windows() == []

    removed_win = uninstall.remove_windows_bin_launchers(windows=True)
    assert removed_win == [sci_win_bin / 'sci.cmd']
    assert (hermes_win_bin / 'hermes.exe').is_file()


def test_doctor_platform_ignores_standalone_hermes_and_checks_sci(tmp_path, monkeypatch):
    import hermes_cli.doctor_platform as dp

    fake_home = tmp_path / 'user'
    local_bin = fake_home / '.local' / 'bin'
    local_bin.mkdir(parents=True)
    target = tmp_path / 'standalone-hermes'
    target.write_text('#!/bin/sh\n', encoding='utf-8')
    hermes_link = local_bin / 'hermes'
    hermes_link.symlink_to(target)

    monkeypatch.setenv('SCI_COMMAND_NAME', 'sci')
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: fake_home))
    monkeypatch.setattr(dp.sys, 'platform', 'linux')

    # Even with sci missing and should_fix=True, never touch ~/.local/bin/hermes.
    monkeypatch.setattr(dp.shutil, 'which', lambda name: None)
    finding = dp._check_command_installation(True)
    assert hermes_link.is_symlink() and hermes_link.resolve() == target.resolve()
    assert any('Reinstall or ensure' in m for m in finding.manual_issues)


def test_profile_alias_and_local_env_use_sci_not_hermes(tmp_path, monkeypatch):
    import hermes_cli.profiles as profiles
    import tools.environments.local as local_env

    fake_home = tmp_path / 'user'
    hermes_dir = tmp_path / 'hermes_bin'
    sci_dir = tmp_path / 'sci_bin'
    (fake_home / '.local' / 'bin').mkdir(parents=True)
    hermes_dir.mkdir()
    sci_dir.mkdir()
    (hermes_dir / 'hermes').write_text('#!/bin/sh\n', encoding='utf-8')
    (hermes_dir / 'hermes').chmod(0o755)
    (sci_dir / 'sci').write_text('#!/bin/sh\n', encoding='utf-8')
    (sci_dir / 'sci').chmod(0o755)

    monkeypatch.setenv('SCI_COMMAND_NAME', 'sci')
    monkeypatch.setenv('PATH', f'{hermes_dir}{os.pathsep}{sci_dir}')
    monkeypatch.setattr(profiles, '_get_wrapper_dir', lambda: fake_home / '.local' / 'bin')

    wrapper = profiles.create_wrapper_script('omics')
    assert wrapper is not None
    content = wrapper.read_text(encoding='utf-8')
    assert str(sci_dir / 'sci') in content
    assert str(hermes_dir / 'hermes') not in content

    monkeypatch.setattr(local_env, '_HERMES_BIN_DIR', local_env._SENTINEL)
    monkeypatch.setattr('pm.environments.payload_command_dir', lambda _root: None)
    assert local_env._resolve_hermes_bin_dir() == str(sci_dir)


def test_process_title_and_dashboard_status_scope_and_brand_as_sci(monkeypatch, capsys, tmp_path):
    import hermes_cli.main as cli_main
    import hermes_cli.main_dashboard as md
    import hermes_cli.dashboard_procs as dp
    import gateway.status as gw_status

    seen_titles = []
    monkeypatch.setenv('SCI_COMMAND_NAME', 'sci')
    monkeypatch.setitem(sys.modules, 'setproctitle', SimpleNamespace(setproctitle=seen_titles.append))
    cli_main._set_process_title()
    assert seen_titles == ['sci']

    # Dashboard --status scopes out standalone Hermes PID (999) and reports only SCI PID (1001).
    monkeypatch.setattr(dp, '_scan_dashboard_processes', lambda: [
        (999, 'hermes dashboard --port 9119'),
        (1001, 'python -m science_layer.entry dashboard --port 9129'),
    ])
    monkeypatch.setattr(dp, '_ledger_serve_binds', lambda: {})
    monkeypatch.setattr(dp, '_pids_owned_by_hermes_home', lambda pids, home: [1001] if 1001 in pids else [])
    monkeypatch.setattr(gw_status, '_pid_exists', lambda pid: pid == 1001)
    monkeypatch.setattr(md, '_dashboard_listening', lambda host, port: port == 9129)
    monkeypatch.setattr(md, '_parse_dashboard_runtime', lambda cmd: ('dashboard', '127.0.0.1', 9129 if '9129' in cmd else 9119))

    count = md._report_dashboard_status()
    out = capsys.readouterr().out
    assert count == 1
    assert '1 sci dashboard/serve process(es) running:' in out
    assert 'PID 1001' in out
    assert 'PID 999' not in out


@pytest.mark.live_system_guard_bypass
def test_slash_commands_and_subcommands_execute_with_sci_branding(tmp_path):
    from hermes_cli.commands import COMMAND_REGISTRY

    cmd_by_name = {c.name: c for c in COMMAND_REGISTRY}
    assert 'Agent Scientist' in cmd_by_name['update'].description
    assert 'Agent Scientist' in cmd_by_name['version'].description
    assert 'Agent Scientist' in cmd_by_name['goal'].description
    assert 'Agent Scientist' in cmd_by_name['busy'].description
    assert 'Agent Scientist' in cmd_by_name['snapshot'].description
    assert 'Agent Scientist' in cmd_by_name['discard'].description
    assert '~/.sci/' in cmd_by_name['reload-skills'].description

    launch = _load_launch()
    _, env = launch.environment('candidate', state_set=f'cli-brand-{tmp_path.name}')
    # Ensure a standalone `hermes` on PATH does not disturb anything.
    fake_bin = tmp_path / 'fake_bin'
    fake_bin.mkdir()
    fake_hermes = fake_bin / 'hermes'
    fake_hermes.write_text('#!/bin/sh\necho SHOULD_NOT_RUN; exit 99\n', encoding='utf-8')
    fake_hermes.chmod(0o755)
    env['PATH'] = f'{fake_bin}{os.pathsep}{env["PATH"]}'

    def run_cli(*argv: str) -> str:
        done = subprocess.run(
            [str(launch.interpreter('candidate')), '-m', 'science_layer.entry', *argv],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
            timeout=120,
        )
        assert done.returncode == 0, f'sci {" ".join(argv)} failed ({done.returncode}):\n{done.stderr}\n{done.stdout}'
        assert 'SHOULD_NOT_RUN' not in done.stdout + done.stderr
        return done.stdout

    top_help = run_cli('--help')
    assert 'usage: sci' in top_help
    assert 'Agent Scientist' in top_help
    assert 'sci dashboard' in top_help
    assert 'port 9129' in top_help
    assert 'hermes chat' not in top_help and 'hermes status' not in top_help

    status_out = run_cli('status')
    assert 'Agent Scientist Status' in status_out
    assert "Run 'sci status --full'" in status_out
    assert 'Hermes Agent Status' not in status_out

    for sub in ('doctor', 'sessions', 'gateway', 'profile', 'update', 'uninstall', 'dashboard', 'setup'):
        sub_out = run_cli(sub, '--help')
        assert 'Hermes Agent' not in sub_out
        assert 'hermes ' not in sub_out.lower().replace('hermes_cli', '').replace('hermes.service', '').replace('hermes-gateway', ''), (
            f'Unexpected hermes command text in `sci {sub} --help`:\n{sub_out}'
        )


def test_dashboard_status_reports_sci_product_version():
    import tomllib
    from hermes_cli.web_routers.status import _status_local_reads

    expected_version = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']['version']
    local = _status_local_reads()
    assert local['version'] == expected_version
    assert local['version'] != '0.23.1'
