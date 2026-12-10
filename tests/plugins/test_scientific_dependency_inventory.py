"""The science environment is installed from a lock that must still match the core runtime."""
import hashlib
import importlib.util

from plugins.boltzmann.host import prototype_root


def test_a_science_lock_that_no_longer_matches_the_core_runtime_is_refused(tmp_path):
    # After an upstream update a science lock from before it would carry old versions
    # beside the core's new ones; the build stops and names the script that regenerates it.
    path=prototype_root()/'distribution/distribution/scripts/dependencies.py'
    spec=importlib.util.spec_from_file_location('distribution_dependency_inventory',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    core=tmp_path/'uv.lock';core.write_text('core lock after an update')
    project=tmp_path/'candidate';project.mkdir()
    assert 'missing' in module.stale_lock(project,core)
    (project/'uv.lock').write_text('science lock')
    (project/'pyproject.toml').write_text(
        '[tool.sci]\ncore_lock_sha256 = "'+hashlib.sha256(b'core lock before').hexdigest()+'"\n')
    assert 'changed' in module.stale_lock(project,core)
    (project/'pyproject.toml').write_text(
        '[tool.sci]\ncore_lock_sha256 = "'+hashlib.sha256(core.read_bytes()).hexdigest()+'"\n')
    assert module.stale_lock(project,core) is None
    (project/'pyproject.toml').write_text(
        '[tool.sci]\n'
        'core_lock_sha256 = "'+hashlib.sha256(core.read_bytes()).hexdigest()+'"\n'
        'formulation_wheel_sha256 = "aaa111"\n')
    assert module.stale_lock(project,core) is None
    assert module.stale_lock(project,core,wheel_sha='aaa111') is None
    assert 'formulation wheel' in module.stale_lock(project,core,wheel_sha='bbb222')
    (project/'pyproject.toml').write_text(
        '[tool.sci]\n'
        'core_lock_sha256 = "'+hashlib.sha256(core.read_bytes()).hexdigest()+'"\n'
        'formulation_input_sha256 = "input111"\n')
    assert module.stale_lock(project,core,wheel_sha='win-zlib-sha',wheel_input_sha='input111') is None
    assert 'formulation wheel' in module.stale_lock(project,core,wheel_sha='win-zlib-sha',wheel_input_sha='input222')


def test_manager_tools_follow_runtime_pin_across_profile_round_trips(science_home):
    path=prototype_root()/'distribution/distribution/scripts/launch.py'
    spec=importlib.util.spec_from_file_location('distribution_manager_scope',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    stores=[]
    for version,profile in [('candidate','main'),('baseline','main'),('candidate','main')]:
        home,env=module.environment(version)
        stores.append(env['HERMES_RUNTIME_DIR'])
        assert home.is_relative_to(prototype_root()/'data')
    assert stores[0] == stores[2] and stores[0] != stores[1]
