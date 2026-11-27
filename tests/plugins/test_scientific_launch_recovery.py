"""Interrupted launch/setup preserves evidence and completed credential steps."""
import importlib.util
import json
import pytest
from plugins.boltzmann.host import prototype_root


def launcher():
    path=prototype_root()/'distribution/distribution/scripts/launch.py'
    spec=importlib.util.spec_from_file_location('isolated_launcher',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_interrupted_transition_is_archived_once_without_replaying_seed(science_home):
    module=launcher()
    path=science_home/'sci-next-view.json'
    payload={'home':str(science_home),'view':'side','seed':'Never replay uncertain scientific submission'}
    path.write_text(json.dumps(payload))
    archive=module.recover_transition(science_home)
    assert not path.exists() and json.loads(archive.read_text())==payload
    assert module.recover_transition(science_home) is None


def test_root_aliases_do_not_hide_a_native_profile_named_main(science_home):
    module=launcher()
    from plugins.boltzmann import profiles
    from hermes_cli.profiles import create_profile
    native=create_profile('main',no_alias=True,no_skills=True)
    assert module.profile_path(science_home,'default')==science_home
    assert module.profile_path(science_home,'main')==science_home
    assert module.profile_path(science_home,'profile:main')==native
    assert profiles.resolve_home('profile:main')==native
    rows={row['name']:row['path'] for row in profiles.list_profiles()}
    assert rows['main']==str(science_home) and rows['profile:main']==str(native)


def test_nested_cli_keeps_named_owner_and_rejects_unroutable_private_homes(science_home):
    import pytest
    module=launcher();base=prototype_root()
    root=base/'data/nested-fixture/candidate'
    for name in ('a','b','a'):
        selected=module.inherited_selection({'HERMES_INSTALL_ROOT':str(base/'builds/candidate'),
            'HERMES_HOME':str(root/'profiles'/name)})
        assert selected=={'runtime':'candidate','state_set':'nested-fixture','profile':name}
    assert module.inherited_selection({'HERMES_INSTALL_ROOT':str(base/'builds/candidate'),'HERMES_HOME':'/unrelated/live-home'}) is None
    with pytest.raises(ValueError,match='no main fallback'):
        module.inherited_selection({'HERMES_INSTALL_ROOT':str(base/'builds/candidate'),
            'HERMES_HOME':str(root/'private-capability-homes/example')})


def test_launch_rejects_linked_state_directory_before_initializing(science_home):
    import pytest
    import importlib.util
    from plugins.boltzmann.host import prototype_root
    path=prototype_root()/'distribution/distribution/scripts/launch.py'
    spec=importlib.util.spec_from_file_location('prototype_launch_guard',path)
    launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
    target=science_home/'unapproved';target.mkdir()
    marker=target/'untouched';marker.write_text('original')
    linked=science_home/'linked';linked.symlink_to(target,target_is_directory=True)
    with pytest.raises(ValueError,match='symbolic links'):launch.checked_state_path(linked/'candidate')
    assert list(target.iterdir())==[marker] and marker.read_text()=='original'


@pytest.mark.platforms('posix')
def test_initialization_rejects_linked_files_and_theme_directories_before_any_write(science_home):
    import pytest
    module=launcher()
    outside=science_home/'outside';outside.mkdir()
    for relative in ('SOUL.md','config.yaml','skins','dashboard-themes','workspace','desktop'):
        home=science_home/('linked-'+relative.replace('.','-'));home.mkdir()
        target=outside/relative
        (home/relative).symlink_to(target,target_is_directory='.' not in relative)
        with pytest.raises(ValueError,match='symbolic links'):module.initialize(home)
        assert not target.exists()
        assert not (home/'config.yaml').is_file()


def test_profile_names_do_not_change_runtime_selection_or_hide_host_tools(science_home,monkeypatch):
    import os
    module=launcher();base=module.BASE/'data'
    assert module.runtime_for_home(base/'candidate'/'baseline'/'profiles'/'candidate')=='baseline'
    assert module.runtime_for_home(base/'baseline'/'candidate'/'profiles'/'baseline')=='candidate'
    monkeypatch.setenv('PATH',str(science_home/'host-science-tools'))
    home,env=module.environment('candidate',state_set='host-path-qualification')
    paths=env['PATH'].split(os.pathsep)
    assert paths[:2]==[str(module.ROOT/'bin'),str(module.interpreter('candidate').parent)]
    assert str(science_home/'host-science-tools') in paths


def test_runtime_selection_refuses_foreign_interpreters_and_changed_dependency_provenance(science_home,monkeypatch):
    import hashlib
    module=launcher();monkeypatch.setattr(module,'BASE',science_home)
    executable=module.venv_python(science_home/'environments/candidate')
    executable.parent.mkdir(parents=True);executable.write_text('fixture; never executed')
    build=science_home/'builds/candidate';build.mkdir(parents=True)
    (build/'.sci-build.json').write_text(json.dumps({'commit':'a'*40}))
    (build/'uv.lock').write_text('qualified dependency graph')
    state=science_home/'environments/candidate.json'
    record={'python':str(executable),'source_commit':'a'*40,
            'source_lock_sha256':hashlib.sha256((build/'uv.lock').read_bytes()).hexdigest()}
    state.write_text(json.dumps(record));assert module.interpreter('candidate')==executable
    (build/'uv.lock').write_text('another graph')
    with pytest.raises(ValueError,match='dependency lock'):module.interpreter('candidate')
    state.write_text(json.dumps({**record,'source_commit':'b'*40}))
    with pytest.raises(ValueError,match='upstream pin'):module.interpreter('candidate')
    state.write_text(json.dumps({'python':str(science_home.parent/'other-runtime/bin/python')}))
    with pytest.raises(ValueError,match='another installation'):module.interpreter('candidate')
    assert executable.read_text()=='fixture; never executed'


def test_quick_setup_secret_cancellation_preserves_profile_credentials(science_home,monkeypatch,capsys):
    from science_layer import setup
    from plugins.boltzmann.host import profile_scope,save_secret,update_config
    from hermes_cli import curses_ui,secret_prompt
    monkeypatch.setattr(curses_ui,'curses_radiolist',lambda *a,**kw:0)
    homes={name:science_home/name for name in ('a','b')}
    for name,home in homes.items():
        home.mkdir()
        with profile_scope(home):
            update_config(lambda c:c.update(model={'provider':'fixture','default':name}))
            save_secret('BOLTZMANN_API_KEY','fixture-retained-'+name)
    before={name:{p.name:p.read_bytes() for p in (home/'config.yaml',home/'.env')} for name,home in homes.items()}
    for name in ('a','b','a'):
        with profile_scope(homes[name]):
            for error in (KeyboardInterrupt,EOFError):
                def cancel(*a,**kw):raise error()
                monkeypatch.setattr(secret_prompt,'masked_secret_prompt',cancel)
                try:result=setup.main()
                except (KeyboardInterrupt,EOFError):pytest.fail('Quick setup leaked secret-prompt cancellation.')
                assert result==0
        assert {p.name:p.read_bytes() for p in (homes[name]/'config.yaml',homes[name]/'.env')}==before[name]
    output=capsys.readouterr().out
    assert 'SCI setup cancelled.' in output and 'Traceback' not in output
    assert all('fixture-retained-'+name not in output for name in homes)


def test_quick_setup_model_cancellation_keeps_verified_login_and_previous_model(science_home,monkeypatch,capsys):
    from science_layer import setup
    from plugins.boltzmann import onboarding,model_gateway,auth
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import update_config,read_config
    from hermes_cli import curses_ui,secret_prompt
    update_config(lambda c:c.update(model={'provider':'fixture','default':'keep-selected-model'}))
    before=read_config()['model'].copy()
    monkeypatch.setattr(curses_ui,'curses_radiolist',lambda *a,**kw:0)
    monkeypatch.setattr(secret_prompt,'masked_secret_prompt',lambda *a,**kw:'fixture-new-key')
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified','fixture@example.test',10,0))
    monkeypatch.setattr(model_gateway,'setup_model',lambda *a,**kw:False)
    assert setup.main()==0
    assert auth.available() and auth.current_key()=='fixture-new-key'
    assert read_config()['model']==before
    output=capsys.readouterr().out
    assert 'Model selection cancelled' in output and 'Boltzmann login saved' in output
    assert 'Setup saved. Launch' not in output and 'fixture-new-key' not in output


@pytest.mark.platforms('posix')
def test_transition_archive_is_private_on_posix(science_home):
    module=launcher()
    (science_home/'sci-next-view.json').write_text('{}')
    archive=module.recover_transition(science_home)
    assert archive.stat().st_mode & 0o777==0o600
