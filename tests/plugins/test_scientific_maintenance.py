"""Independent installations must never plan removal of another app's data."""
from pathlib import Path
import importlib.util
import json
import asyncio
import pytest


def test_explicit_desktop_home_owns_cleanup_plan_and_preserves_foreign_app_data(science_home,monkeypatch):
    from hermes_cli.gui_uninstall import desktop_userdata_dir
    from hermes_cli.data_cleanup import plan_data_removal
    from pm.paths import install_root
    monkeypatch.delenv('HERMES_DESKTOP_USER_DATA_DIR',raising=False)
    monkeypatch.setenv('APPDATA',str(science_home/'system-app-data'))
    monkeypatch.setenv('XDG_CONFIG_HOME',str(science_home/'system-config'))
    foreign=desktop_userdata_dir();foreign.mkdir(parents=True)
    marker=foreign/'unchanged';marker.write_text('Existing desktop state')
    own=science_home/'independent-home';own.mkdir()
    (own/'config.yaml').write_text('{}')
    desktop=own/'desktop';desktop.mkdir()
    monkeypatch.setenv('HERMES_HOME',str(own))
    monkeypatch.setenv('HERMES_DESKTOP_USER_DATA_DIR',str(desktop))
    plan=plan_data_removal(own,install_root(),desktop_userdata_dir())
    assert foreign not in plan.remove
    assert desktop_userdata_dir()==desktop
    assert marker.read_text()=='Existing desktop state'


def test_wrapper_desktop_path_tracks_the_selected_profile_and_runtime_is_sealed(science_home,monkeypatch):
    from plugins.boltzmann.host import prototype_root
    from hermes_cli.steward import classify_install
    from pm.paths import install_root
    source=prototype_root()/'distribution/distribution/scripts/launch.py'
    spec=importlib.util.spec_from_file_location('maintenance_launcher',source)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    python=module.interpreter('candidate')
    monkeypatch.setattr(module,'BASE',science_home)
    monkeypatch.setattr(module,'interpreter',lambda version:python)
    root=module.data_root('candidate',None);root.mkdir(parents=True)
    (root/'config.yaml').write_text(json.dumps({'model':{}}))
    homes=[]
    for profile in ('a','b','a'):
        home,env=module.environment('candidate',profile)
        assert Path(env['HERMES_DESKTOP_USER_DATA_DIR'])==home/'desktop'
        homes.append(home)
    assert homes[0]==homes[2] and homes[0]!=homes[1]
    steward,can_remove_code=classify_install(install_root())
    assert steward and not can_remove_code
    from hermes_cli.update_contract import evaluate_update_admission
    assert evaluate_update_admission(install_root()) is not None


def test_distribution_stamp_preserves_native_provenance_and_refuses_update(science_home,monkeypatch):
    from plugins.boltzmann.host import prototype_root
    from pm.paths import install_root
    from hermes_cli.steward import sealed_steward
    from hermes_cli.update_contract import evaluate_update_admission
    source=prototype_root()/'distribution/distribution/scripts/package_metadata.py'
    spec=importlib.util.spec_from_file_location('distribution_metadata',source)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    root=science_home/'runtime';root.mkdir()
    path=root/'install-stamp.json'
    original=json.loads((install_root()/'install-stamp.json').read_text())
    original['distribution']=None
    original['futureField']={'preserve':'native producer fields'}
    path.write_text(json.dumps(original));path.chmod(0o640)
    assert module.mark_distribution_owner(root)
    actual=json.loads(path.read_text())
    assert actual==dict(original,distribution='sci-distribution')
    assert sealed_steward(root)=='sci-distribution'
    assert evaluate_update_admission(root) is not None
    first=path.read_bytes();first_mtime=path.stat().st_mtime_ns
    assert module.mark_distribution_owner(root)
    assert path.read_bytes()==first and path.stat().st_mtime_ns==first_mtime
    if __import__('os').name!='nt':assert path.stat().st_mode&0o777==0o640

    # Exercise the real native HTTP handler with spawning forbidden.
    import hermes_cli.web_server as server
    from hermes_cli.web_routers import actions
    monkeypatch.setattr(server,'PROJECT_ROOT',root)
    def forbidden(*a,**kw):raise AssertionError('An owned runtime cannot launch its updater.')
    monkeypatch.setattr(actions,'_spawn_hermes_action',forbidden)
    response=asyncio.run(actions.update_hermes())
    assert response['ok'] is False and response['pid'] is None

    foreign=dict(original,distribution='another-owner')
    path.write_text(json.dumps(foreign));before=path.read_bytes()
    with pytest.raises(ValueError,match='another distribution'):
        module.mark_distribution_owner(root)
    assert path.read_bytes()==before
    path.write_text('{malformed');before=path.read_bytes()
    with pytest.raises(ValueError):module.mark_distribution_owner(root)
    assert path.read_bytes()==before
