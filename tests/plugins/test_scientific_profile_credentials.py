"""Credential recovery retains reviewed drafts and never publishes rejected keys."""
from pathlib import Path
from types import SimpleNamespace
from collections import Counter
from plugins.boltzmann import profiles,auth
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import PluginState,profile_scope,read_config,update_config
from science_layer import wizards,service_wizard


def editor(monkeypatch,replies,keys):
    prompts=[];messages=[];sections=[]
    def many(self,title,options,selected=()):
        sections.append(title)
        return ['biopython'] if title=='Scientific skills' else ['protein-antibody-generation']
    def services(ui,*args,**kwargs):
        ui.reviewed_services=['plugin:boltzmann']
        return [{'kind':'plugin','name':'boltzmann','config':{},'verified':True}]
    def answer(questions):
        question=questions[0]['question'];prompts.append(question)
        return {'answers':{'sci_setup':replies(question)},'outcome':'submitted'}
    monkeypatch.setattr(wizards.Wizard,'many',many)
    monkeypatch.setattr(service_wizard,'selections',services)
    monkeypatch.setattr(wizards.Wizard,'secret',lambda *args:next(keys))
    return SimpleNamespace(_clarify_callback=answer,_console_print=messages.append),prompts,messages,sections


def test_rejected_creation_can_choose_another_key_without_losing_reviewed_draft(science_home,monkeypatch):
    calls=[]
    def verify(key):
        calls.append(key);return AuthenticationResult(key=='fixture-good','verified' if key=='fixture-good' else 'Rejected fixture credential; nothing saved.')
    monkeypatch.setattr(profiles,'authenticate_api_key',verify)
    PluginState('boltzmann').set('unrelated',{'preserve':True})
    baseline=(science_home/'config.yaml').read_bytes()
    reference=science_home/'reference.md';reference.write_text('Controlled reference; not uploaded.')
    source_actions=iter(['Add source reference','Keep sources'])
    def replies(question):
        if 'credential for this profile' in question:return 'Enter new profile key'
        if question.startswith('Optional sources'):return next(source_actions)
        if question.startswith('Local file/folder'):return str(reference)
        if question.startswith('Save these'):return 'Save'
        if question.startswith('Boltzmann verification failed'):return 'Choose another credential'
        if question.startswith('Activate this'):return 'Stay here'
        raise AssertionError(question)
    cli,prompts,messages,sections=editor(monkeypatch,replies,iter(['fixture-bad','fixture-good']))
    assert wizards.profile_wizard(cli,'recovered') is True
    target=science_home/'profiles/recovered'
    assert (target/'config.yaml').is_file(),'A rejected key must offer recovery while retaining the draft.'
    assert calls==['fixture-bad','fixture-good'] and Counter(sections)=={'Scientific skills':1,'Boltzmann scientific modules':1}
    with profile_scope(target):
        cfg=read_config()
        assert cfg['science']['skills']==['biopython']
        assert cfg['science']['modules']==['protein-antibody-generation']
        assert cfg['science']['sources']==[{'reference':str(reference),'access':'reference-only'}]
        assert auth.available() and auth.current_key()=='fixture-good'
    assert (science_home/'config.yaml').read_bytes()==baseline and not (science_home/'.env').exists()
    assert PluginState('boltzmann').get('unrelated')=={'preserve':True}
    assert all('fixture-bad' not in str(text) and 'fixture-good' not in str(text) for text in messages)


def test_cancel_rejected_profile_key_update_preserves_all_saved_state(science_home,monkeypatch):
    monkeypatch.setattr(profiles,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    target=profiles.create('existing',skills=['biopython'],modules=['protein-antibody-generation'],new_key='fixture-old')
    with profile_scope(target):
        PluginState('boltzmann').set('unrelated',{'keep':True})
    (target/'SOUL.md').write_text('Owner-customized persona must survive editing.')
    (target/'history.json').write_text('Retained conversation')
    before={str(p.relative_to(target)):p.read_bytes() for p in target.rglob('*') if p.is_file()}
    calls=[]
    def reject(key):calls.append(key);return AuthenticationResult(False,'Rejected fixture replacement; nothing saved.')
    monkeypatch.setattr(profiles,'authenticate_api_key',reject)
    def replies(question):
        if 'credential for this profile' in question:return 'Enter new profile key'
        if question.startswith('Optional sources'):return 'Keep sources'
        if question.startswith('Save these'):return 'Save'
        if question.startswith('Boltzmann verification failed'):return 'Cancel'
        raise AssertionError(question)
    cli,_,_,_=editor(monkeypatch,replies,iter(['fixture-rejected']))
    assert wizards.profile_wizard(cli,'existing',update=True) is True
    assert calls==['fixture-rejected'],'Updating an authorized profile must still allow choosing a replacement key.'
    assert {str(p.relative_to(target)):p.read_bytes() for p in target.rglob('*') if p.is_file()}==before
    with profile_scope(target):assert auth.available() and auth.current_key()=='fixture-old'


def test_updating_another_profile_uses_its_model_without_forcing_the_active_provider_key(science_home,monkeypatch):
    target=profiles.create('custom-profile')
    with profile_scope(target):update_config(lambda c:c.update(model={'provider':'custom','default':'fixture-custom'}))
    update_config(lambda c:c.update(model={'provider':'boltzmann_models','default':'qwen'}))
    before=(science_home/'config.yaml').read_bytes()
    monkeypatch.setattr(wizards.Wizard,'many',lambda *args,**kwargs:[])
    def selections(ui,*args,**kwargs):ui.reviewed_services=[];return []
    monkeypatch.setattr(service_wizard,'selections',selections)
    def answer(questions):
        q=questions[0];assert 'credential for this profile' not in q['question']
        return {'answers':{'sci_setup':q['choices'][0]},'outcome':'submitted'}
    cli=SimpleNamespace(_clarify_callback=answer,_console_print=lambda text:None)
    assert wizards.profile_wizard(cli,'custom-profile',update=True) is True
    assert (science_home/'config.yaml').read_bytes()==before
    with profile_scope(target):assert read_config()['model']['provider']=='custom' and not auth.current_key()


def test_key_reuse_copies_the_reviewed_snapshot_and_never_exposes_it_in_repr(science_home,monkeypatch):
    from science_layer.profile_credentials import choose
    from plugins.boltzmann.host import save_secret
    save_secret(auth.KEY_NAME,'fixture-before-review')
    def answer(question,options):
        assert 'Use existing profile key' in options
        save_secret(auth.KEY_NAME,'fixture-rotated-during-review')
        return 'Use existing profile key'
    choice=choose(SimpleNamespace(choose=answer))
    assert choice.mode=='reuse' and 'fixture-before-review' not in repr(choice)
    monkeypatch.setattr(profiles,'authenticate_api_key',lambda key:AuthenticationResult(key=='fixture-before-review','verified'))
    target=profiles.create('reviewed-copy',new_key=choice.key,modules=['protein-antibody-generation'])
    for home,key in [(science_home,'fixture-rotated-during-review'),(target,'fixture-before-review'),(science_home,'fixture-rotated-during-review')]:
        with profile_scope(home):assert auth.current_key()==key
