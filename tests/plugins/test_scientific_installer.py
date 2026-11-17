"""Installer failure is journaled and later commands never run after it."""
import importlib.util
import json
import subprocess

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
