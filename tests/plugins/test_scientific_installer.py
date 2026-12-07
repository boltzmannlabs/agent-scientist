"""Installer failure is journaled and later commands never run after it."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from plugins.boltzmann.host import prototype_root


def installer():
    path=prototype_root()/'distribution/distribution/scripts/install.py'
    spec=importlib.util.spec_from_file_location('independent_sci_install',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_failed_step_stops_publication_and_retry_uses_new_evidence(science_home):
    module=installer();seen=[]
    def fail(command,**kwargs):
        seen.append(command)
        return subprocess.CompletedProcess(command,3 if command==['broken'] else 0)
    first=science_home/'install-first'
    with pytest.raises(RuntimeError,match='broken failed'):
        module.install([('prepare',['ok']),('broken',['broken']),('publish',['never'])],first,run=fail)
    state=json.loads((first/'install.json').read_text())
    assert seen==[['ok'],['broken']]
    assert state['status']=='failed' and [s['status'] for s in state['steps']]==['passed','failed']
    before=(first/'install.json').read_bytes()
    second=science_home/'install-second'
    path=module.install([('prepare',['ok']),('publish',['ok'])],second,
                        run=lambda command,**kw:subprocess.CompletedProcess(command,0))
    assert json.loads(path.read_text())['status']=='installed'
    assert (first/'install.json').read_bytes()==before


def test_selected_install_plan_uses_real_build_checks_and_keeps_desktop_optional(science_home):
    module=installer()
    cli=dict(module.plan('baseline','cli'))
    assert 'runtime-baseline' in cli and 'runtime-candidate' not in cli
    assert not any(name.startswith(('web-','desktop-')) for name in cli)
    desktop=dict(module.plan('baseline','desktop',test=True))
    assert list(desktop).index('runtime-candidate')<list(desktop).index('web-install')
    assert list(desktop).index('desktop-check')<list(desktop).index('desktop-build')
    assert desktop['verify-source'][-1]=='baseline' and 'science-tests' in desktop
    assert all('sci update' not in ' '.join(command) for command in desktop.values())


@pytest.mark.platforms('windows')
@pytest.mark.parametrize('installer_name', ['install-agsci.ps1', 'install-prototype.ps1'])
def test_windows_installer_falls_back_to_a_working_python(tmp_path, installer_name):
    system32 = Path(os.environ['SystemRoot']) / 'System32'
    powershell = system32 / 'WindowsPowerShell/v1.0/powershell.exe'
    blocked = tmp_path / 'broken Python launchers'
    blocked.mkdir()
    for name in ('py.exe', 'python.exe'):
        shutil.copy2(system32 / 'where.exe', blocked / name)
    source = prototype_root() / 'distribution'
    command = [str(powershell), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
               str(source / installer_name), '--plan', '--surface', 'cli']
    env = {**os.environ, 'PATH': str(blocked)}

    missing = subprocess.run(command, env=env, capture_output=True, text=True, timeout=45)
    assert missing.returncode != 0
    assert 'No working Python 3.11 or newer was found' in missing.stderr

    env['PATH'] += os.pathsep + str(Path(sys.executable).parent)
    working = subprocess.run(command, env=env, capture_output=True, text=True, timeout=45)
    assert working.returncode == 0, working.stderr
    assert json.loads(working.stdout)['surface'] == 'cli'
