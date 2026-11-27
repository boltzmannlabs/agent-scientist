"""Reviewed profile sources and environment publication stay profile-local."""
from copy import deepcopy
from types import SimpleNamespace
import pytest
from plugins.boltzmann import profiles,profile_transactions as transaction
from plugins.boltzmann.host import profile_scope,read_config,update_config,PluginState
from plugins.boltzmann.services import fingerprint
from science_layer import profile_wizard as flow,service_wizard
from science_layer.wizards import Wizard


def test_creation_sources_and_cancelled_activation_preserve_live_configuration_and_cache(science_home,monkeypatch):
    reference=science_home/'reference.txt';reference.write_text('No content should be read or sent.')
    baseline=(science_home/'config.yaml').read_bytes()
    monkeypatch.setattr(Wizard,'many',lambda self,title,options,selected=():['biopython'] if title=='Scientific skills' else [])
    def selections(ui,*a,**kw):ui.reviewed_services=[];return []
    monkeypatch.setattr(service_wizard,'selections',selections)
    actions=iter(['Add file/folder','Done','Create profile','Cancel'])
    seen=[];messages=[]
    def answer(questions):
        q=questions[0];question=q['question'];seen.append(question)
        if question.startswith('Source path'):value=str(reference)
        elif question=='Source access':value='Reference only'
        elif question.startswith('Select a source'):value=q['choices'][0]
        else:value=next(actions)
        assert value in q['choices'] or not q['choices']
        return {'outcome':'submitted','answers':{'sci_setup':value}}
    cache=object();cli=SimpleNamespace(_console_print=messages.append,_clarify_callback=answer,_cached_system_prompt=cache)
    assert flow.profile_wizard(cli,'reviewed') is True
    target=science_home/'profiles/reviewed'
    with profile_scope(target):
        cfg=read_config()
        assert cfg['science']['sources']==[{'reference':str(reference),'access':'reference-only'}]
        assert cfg['science']['skills']==['biopython']
    assert (science_home/'config.yaml').read_bytes()==baseline and cli._cached_system_prompt is cache
    assert any('remains saved' in message for message in messages)
    assert reference.read_text()=='No content should be read or sent.'


def test_source_update_recovery_preserves_persona_auth_and_refuses_concurrent_edits(science_home,monkeypatch):
    a=profiles.create('a');b=profiles.create('b')
    persona='Owner-authored persona, verbatim.\n'
    (a/'SOUL.md').write_text(persona)
    (a/'.env').write_text('OWNER_KEY="fixture-private"\n')
    with profile_scope(a):PluginState('boltzmann').set('owner',{'retain':True})
    auth_before=(a/'.env').read_bytes();state=list((a/'plugin-data').rglob('state.json'))[0];state_before=state.read_bytes()
    b_before=(b/'config.yaml').read_bytes();source=[{'reference':'https://example.test/paper','access':'read-local'}]
    with profile_scope(a):
        original=read_config();reviewed=transaction.digest(transaction.read(a/'SOUL.md'))
    (a/'SOUL.md').write_text(persona+'Concurrent edit.\n')
    with pytest.raises(ValueError,match='persona changed'):
        profiles.update('a',sources=source,expected_fingerprint=fingerprint(original),expected_persona_fingerprint=reviewed)
    assert (a/'SOUL.md').read_text()==persona+'Concurrent edit.\n'
    persona=(a/'SOUL.md').read_text();reviewed=transaction.digest(transaction.read(a/'SOUL.md'))
    real_write=transaction.atomic_write_bytes
    def interrupted(path,data,**kwargs):
        if path==a/'config.yaml':raise OSError('controlled publication interruption')
        return real_write(path,data,**kwargs)
    monkeypatch.setattr(transaction,'atomic_write_bytes',interrupted)
    with pytest.raises(ValueError,match='recovery'):
        profiles.update('a',sources=source,expected_fingerprint=fingerprint(original),expected_persona_fingerprint=reviewed)
    monkeypatch.setattr(transaction,'atomic_write_bytes',real_write)
    with profile_scope(a):
        assert transaction.recover()==1
        assert read_config()['science']['sources']==source
    assert (a/'SOUL.md').read_text().startswith(persona)
    assert 'read-local' in (a/'SOUL.md').read_text() and 'No blanket external upload permission' in (a/'SOUL.md').read_text()
    for owner in (a,b,a):
        with profile_scope(owner):assert read_config()['science']['sources']==(source if owner==a else [])
    assert (a/'.env').read_bytes()==auth_before and state.read_bytes()==state_before
    assert (b/'config.yaml').read_bytes()==b_before
    soul=(a/'SOUL.md').read_bytes()
    profiles.update('a',sources=source)
    assert (a/'SOUL.md').read_bytes()==soul


def test_reviewed_environment_refuses_drift_and_source_forwarding(science_home):
    from science_layer.environment_wizard import prepare
    update_config(lambda c:c.update(terminal={'backend':'local','docker_volumes':['/private:/data'],
        'credential_files':['/private/key'],'env_passthrough':['OWNER_KEY'],'docker_env':{'SECRET':'hidden'}}))
    seed=deepcopy(read_config());messages=[]
    ui=SimpleNamespace(show=messages.append)
    from hermes_cli.profiles import get_profile_dir
    destination=get_profile_dir('environment')
    terminal=prepare(ui,seed,destination)
    assert terminal['cwd']==str(destination/'workspace')
    assert not terminal['docker_volumes'] and not terminal['credential_files'] and not terminal['docker_env']
    reviewed=fingerprint(seed)
    update_config(lambda c:c['terminal'].update(timeout=360))
    with pytest.raises(ValueError,match='Source configuration changed'):
        profiles.create('environment',reviewed_terminal=terminal,expected_source_fingerprint=reviewed)
    assert not destination.exists()
    update_config(lambda c:(c.clear(),c.update(seed)))
    target=profiles.create('environment',reviewed_terminal=terminal,expected_source_fingerprint=reviewed)
    with profile_scope(target):assert read_config()['terminal']==terminal
    assert any('not OS-level filesystem isolation' in message for message in messages)


def test_creation_from_named_profile_reviews_main_and_navigates_in_departing_scope(science_home,monkeypatch):
    from plugins.boltzmann import auth
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import get_home,save_secret
    save_secret(auth.KEY_NAME,'fixture-main-key')
    update_config(lambda c:c.update(terminal={'backend':'local','timeout':222},
        model={'provider':'custom','default':'fixture-main-model'}))
    a=profiles.create('source-a')
    with profile_scope(a):
        save_secret(auth.KEY_NAME,'fixture-a-key')
        update_config(lambda c:c.update(terminal={'backend':'docker','docker_image':'fixture/a:never-used'},
            model={'provider':'custom','default':'fixture-a-model'}))
    before={owner:(owner/'config.yaml').read_bytes() for owner in (science_home,a)}
    keys_before={owner:(owner/'.env').read_bytes() for owner in (science_home,a)}
    validations=[];navigations=[];approve=False;messages=[]
    monkeypatch.setattr(profiles,'authenticate_api_key',lambda key:validations.append(key) or AuthenticationResult(True,'verified'))
    from plugins.boltzmann import nodeapi_helpers
    monkeypatch.setattr(nodeapi_helpers,'authenticate_api_key',lambda key:profiles.authenticate_api_key(key))
    monkeypatch.setattr(Wizard,'many',lambda self,title,options,selected=():['biopython'] if title=='Scientific skills' else ['plugin:boltzmann'] if title=='Plugins (plugin-wide permissions)' else [])
    def selections(ui,*args,**kwargs):
        assert get_home()==science_home
        ui.reviewed_services=['plugin:boltzmann']
        return [{'kind':'plugin','name':'boltzmann','config':{},'verified':True}]
    monkeypatch.setattr(service_wizard,'selections',selections)
    def answer(questions):
        question=questions[0]['question']
        if question.startswith('Credential BOLTZMANN_API_KEY'):value='Use existing key from source profile'
        elif question.startswith('Optional sources'):value='Done'
        elif question.startswith('Create profile'):value='Create profile'
        elif question.startswith('Approve Boltzmann'):value='Validate key' if approve else 'Cancel'
        elif question.startswith('Activate the new'):value='Activate now'
        else:raise AssertionError(question)
        return {'outcome':'submitted','answers':{'sci_setup':value}}
    def activate(name):
        assert name=='scoped-new' and get_home()==a
        navigations.append(get_home());PluginState('boltzmann').set('navigation-owner',True)
        return False
    cli=SimpleNamespace(_console_print=messages.append,_clarify_callback=answer,_sci_activate=activate)
    with profile_scope(a):
        assert flow.profile_wizard(cli,'scoped-new') is True
        assert get_home()==a and not validations and not navigations
        assert not (science_home/'profiles/scoped-new').exists()
        approve=True
        assert flow.profile_wizard(cli,'scoped-new') is False
        assert get_home()==a and auth.current_key()=='fixture-a-key'
        assert PluginState('boltzmann').get('navigation-owner') is True
    target=science_home/'profiles/scoped-new'
    with profile_scope(target):
        cfg=read_config()
        assert cfg['terminal']['backend']=='local' and cfg['terminal']['timeout']==222
        assert cfg['model']['default']=='fixture-main-model' and auth.current_key()=='fixture-main-key'
    assert validations==['fixture-main-key','fixture-main-key'] and navigations==[a]
    for owner in (science_home,a):
        assert (owner/'config.yaml').read_bytes()==before[owner] and (owner/'.env').read_bytes()==keys_before[owner]
    assert PluginState('boltzmann').get('navigation-owner') is None
    assert any('Source profile: '+str(science_home) in message for message in messages)
