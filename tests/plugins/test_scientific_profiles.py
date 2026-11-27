"""Native scientific profile creation preserves state and separates credentials/workspaces."""
from pathlib import Path
from plugins.boltzmann import profiles,onboarding,auth
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope,read_config


def test_native_profiles_separate_state_and_preserve_updates(science_home,monkeypatch):
    good=lambda key:AuthenticationResult(True,'verified')
    monkeypatch.setattr(onboarding,'authenticate_api_key',good)
    monkeypatch.setattr(profiles,'authenticate_api_key',good)
    onboarding.login(token='fixture-key')
    from plugins.boltzmann.host import update_config
    (science_home/'skins').mkdir();(science_home/'skins/company.yaml').write_text('name: company\n')
    start_model={'provider':'boltzmann_models','default':'codex','base_url':'https://example.test/v1'}
    update_config(lambda c:c.update(display={'skin':'company'},model=start_model))
    original=(science_home/'config.yaml').read_bytes()
    local=science_home/'skills/company-science';local.mkdir(parents=True)
    (local/'SKILL.md').write_text('---\nname: company-science\ndescription: Company scientific protocol\n---\nKeep the sample identifiers.\n')
    a=profiles.create('science-a',skills=['biopython','company-science'],modules=['protein-optimization'],reuse_key=True)
    b=profiles.create('science-b',modules=[])
    assert (a/'config.yaml').exists() and (b/'config.yaml').exists()
    from plugins.boltzmann.host import prototype_root
    persona=(prototype_root()/'distribution/distribution/branding/SOUL.md').read_text().strip()
    assert persona in (a/'SOUL.md').read_text() and persona in (b/'SOUL.md').read_text()
    assert (a/'skins/company.yaml').read_bytes()==(science_home/'skins/company.yaml').read_bytes()
    assert (a/'.env').stat().st_mode & 0o777==0o600
    assert (a/'skills/company-science/SKILL.md').read_bytes()==(local/'SKILL.md').read_bytes()
    assert not (b/'skills/company-science').exists()
    from dotenv import dotenv_values
    assert not dotenv_values(b/'.env').get('BOLTZMANN_API_KEY')
    for home,allowed in [(a,True),(b,False),(a,True)]:
        with profile_scope(home):
            assert auth.available()==allowed
            assert read_config()['model']==(start_model if allowed else {'provider':'unconfigured'})
            assert Path(read_config()['terminal']['cwd'])==home/'workspace'
    history=a/'history-fixture.json';history.write_text('retained')
    profiles.update('science-a',skills=['rdkit'],modules=['*'])
    with profile_scope(a):
        assert read_config()['science']['skills']==['rdkit'] and auth.available()
        assert 'company-science' in read_config()['skills']['disabled']
    assert history.read_text()=='retained' and (science_home/'config.yaml').read_bytes()==original
    assert {'main','science-a','science-b'}<={p['name'] for p in profiles.list_profiles()}
    with profile_scope(b):
        onboarding.login(token='fixture-key')
        assert auth.available() and read_config()['science']['modules']==['*']
        assert profiles.capability_guard('boltzmann_submit',{'job_name':'fixture'}) is None
    assert (science_home/'config.yaml').read_bytes()==original


def test_profile_skill_copy_rejects_nested_escape_before_copying_any_selection(science_home):
    import pytest
    source=science_home/'skills/reviewed';source.mkdir(parents=True)
    (source/'SKILL.md').write_text('Reviewed instructions')
    other=science_home/'skills/unsafe';other.mkdir()
    (other/'SKILL.md').write_text('Unsafe resource')
    outside=science_home/'private.txt';outside.write_text('unapproved resource')
    (other/'reference.txt').symlink_to(outside)
    destination=science_home/'profiles/destination';destination.mkdir(parents=True)
    with pytest.raises(ValueError,match='symbolic links'):
        profiles.install_selected_skills(destination,['reviewed','unsafe'],catalog={'reviewed':source,'unsafe':other})
    assert not (destination/'skills').exists()
    assert outside.read_text()=='unapproved resource'
