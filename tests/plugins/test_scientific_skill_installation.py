"""Reviewed skill staging cannot collide with or replace another installed skill."""
from pathlib import Path
import pytest
from plugins.boltzmann.host import profile_scope
from science_layer.skill_add_sources import bundle_from_files
from science_layer.skill_add_store import scanned_bundle, save_reviewed


def bundle():
    return bundle_from_files({'SKILL.md':'---\nname: fixture-review\ndescription: Review a supplied evidence table.\n---\nReturn the table marker faithfully.\n'},'local fixture')


def test_simultaneous_same_name_scans_and_profile_round_trip_preserve_existing_install(science_home):
    a=science_home/'profiles/a';b=science_home/'profiles/b'
    for home in (a,b):home.mkdir(parents=True)
    for home in (a,b,a):
        with profile_scope(home):
            value=bundle()
            with scanned_bundle(value) as (first,scan),scanned_bundle(value) as (second,_):
                assert first!=second and first.is_dir() and second.is_dir()
                assert (first/'SKILL.md').read_bytes()==(second/'SKILL.md').read_bytes()
                destination=home/'skills/fixture-review'
                if not destination.exists():
                    installed,message=save_reviewed(value,first,scan)
                    assert Path(installed)==destination and message.startswith('Enabled.')
                original=(destination/'SKILL.md').read_bytes()
                with pytest.raises(FileExistsError):save_reviewed(value,second,scan)
                assert (destination/'SKILL.md').read_bytes()==original
            assert not first.exists() and not second.exists()
    assert not (science_home/'skills/fixture-review').exists()


def test_failed_install_removes_only_its_reserved_destination_and_can_retry(science_home,monkeypatch):
    from tools.skills_hub import HubLockFile
    other=science_home/'skills/owner-skill';other.mkdir(parents=True)
    (other/'SKILL.md').write_text('Owner resource')
    value=bundle()
    with scanned_bundle(value) as (path,scan):
        with monkeypatch.context() as failure:
            def reject(*args,**kwargs):raise OSError('controlled lock-record failure')
            failure.setattr(HubLockFile,'record_install',reject)
            with pytest.raises(OSError,match='lock-record failure'):save_reviewed(value,path,scan)
        assert path.is_dir() and not (science_home/'skills/fixture-review').exists()
        assert (other/'SKILL.md').read_text()=='Owner resource'
        installed,message=save_reviewed(value,path,scan)
        assert Path(installed).is_dir() and message.startswith('Enabled.')
