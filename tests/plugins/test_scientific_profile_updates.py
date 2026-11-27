"""Reviewed profile changes preserve custom state and recover interrupted publications."""
from pathlib import Path
import json
import pytest
from plugins.boltzmann import profiles,auth,onboarding,profile_transactions as transactions
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope,update_config,read_config,PluginState
from plugins.boltzmann.services import fingerprint


def test_update_scoped_permissions_credentials_and_unrelated_state(science_home,monkeypatch):
    monkeypatch.setattr(profiles,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    target=profiles.create('a',skills=['biopython'])
    before=read_config()
    with profile_scope(target):
        update_config(lambda c:c.update(mcp_servers={'custom':{'url':'https://fixture.example/mcp','enabled':True,'tools':{'include':['approved']}}},
            platform_toolsets={'cli':['hermes-cli','science_specialists','mcp-custom']},skills={'disabled':['a-user-disabled-skill']},science={'skills':['biopython'],'modules':[],'services':[]}))
        PluginState('boltzmann').set('unrelated',{'keep':True})
        revision=fingerprint(read_config())
    service={'kind':'mcp','name':'pubmed','verified':True,'config':{'url':'https://fixture.example/pubmed','enabled':True,'tools':{'include':['search']}},'secrets':{}}
    profiles.update('a',skills=['biopython'],modules=['protein-antibody-generation'],services=[service],new_key='approved-new-key',expected_fingerprint=revision,reviewed_services=['mcp:pubmed'])
    assert read_config()==before
    with profile_scope(target):
        cfg=read_config()
        assert cfg['mcp_servers']['custom']['enabled']
        assert {'science_specialists','mcp-custom','mcp-pubmed','boltzmann'}<=set(cfg['platform_toolsets']['cli'])
        assert 'a-user-disabled-skill' in cfg['skills']['disabled']
        assert auth.current_key()=='approved-new-key' and auth.available()
        assert PluginState('boltzmann').get('unrelated')=={'keep':True}
        saved=(target/'config.yaml').read_bytes()
    with pytest.raises(ValueError,match='changed during review'):
        profiles.update('a',skills=[],expected_fingerprint=revision)
    assert (target/'config.yaml').read_bytes()==saved


def test_interrupted_publication_recovers_without_losing_concurrent_plugin_state(science_home,monkeypatch):
    state_name='plugin-data/agent-plugin-boltzmann-07d90381/state.json'
    state=PluginState('boltzmann');state.set('unrelated',{'before':True})
    expected={name:transactions.read(science_home/name) for name in transactions._ALLOWED}
    old=json.loads(expected[state_name]);new={**old,'authorization':'reviewed-fingerprint'}
    config=read_config();config['science']={'modules':['*']}
    replacement={'.env':b'FIXTURE_API_KEY="new-key"\n',state_name:json.dumps(new).encode(),'config.yaml':json.dumps(config).encode()}
    original=transactions.atomic_write_bytes
    def interrupted(path,*args,**kwargs):
        if Path(path)==science_home/state_name:raise OSError('controlled interruption')
        return original(path,*args,**kwargs)
    monkeypatch.setattr(transactions,'atomic_write_bytes',interrupted)
    with pytest.raises(ValueError,match='needs recovery'):transactions.publish(replacement,expected)
    assert (science_home/'.env').read_bytes()==replacement['.env']
    state.set('concurrent',{'retained':True})
    monkeypatch.setattr(transactions,'atomic_write_bytes',original)
    other=science_home/'profiles/b';other.mkdir(parents=True)
    with profile_scope(other):assert transactions.recover()==0
    assert transactions.recover()==1
    assert state.get('concurrent')=={'retained':True} and state.get('unrelated')=={'before':True}
    assert state.get('authorization')=='reviewed-fingerprint'
    assert json.loads((science_home/'config.yaml').read_text())['science']==config['science']
    assert transactions.recover()==0
    assert not list((science_home/'profile-transactions').glob('*/*.new'))


def test_update_rejects_a_config_edit_between_load_and_publication(science_home, monkeypatch):
    target = profiles.create('race-check')

    def read_then_edit():
        config = read_config()
        update_config(lambda live: live.update(display={'skin': 'owner-choice'}))
        return config

    monkeypatch.setattr(profiles, 'read_config', read_then_edit)
    with pytest.raises(ValueError, match='changed during review'):
        profiles.update('race-check', modules=[])
    with profile_scope(target):
        assert read_config()['display']['skin'] == 'owner-choice'


def test_saved_boltzmann_selection_migrates_without_granting_opted_out_profiles(science_home, monkeypatch):
    from plugins.boltzmann.profile_boltzmann import migrate_saved_selection

    monkeypatch.setattr(profiles, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'verified'))
    chosen = profiles.create('chosen', modules=['*'], new_key='fixture-chosen')
    removed = profiles.create('removed', modules=['*'], new_key='fixture-removed')
    pending = profiles.create('pending')
    profiles.update('removed', services=[], reviewed_services=['plugin:boltzmann'])
    for home in (chosen, pending):
        with profile_scope(home):
            # Older edits saved a selected plugin with an empty module list and no toolset.
            update_config(lambda c: (c['science'].update(modules=[], services=['plugin:boltzmann']),
                                     c.update(platform_toolsets={'cli': ['hermes-cli']})))
    key_before = (chosen / '.env').read_bytes()
    with profile_scope(chosen):
        authorization_before = PluginState('boltzmann').get('authorization')
        assert migrate_saved_selection()
        assert 'boltzmann' in read_config()['platform_toolsets']['cli']
        assert profiles.capability_guard('boltzmann_submit', {'job_name': 'Binding_Site_Prediction'}) is None
    for home in (removed, pending, chosen):
        before = (home / 'config.yaml').read_bytes()
        with profile_scope(home):
            assert not migrate_saved_selection()
        assert (home / 'config.yaml').read_bytes() == before
    with profile_scope(chosen):
        assert PluginState('boltzmann').get('authorization') == authorization_before
    assert (chosen / '.env').read_bytes() == key_before
