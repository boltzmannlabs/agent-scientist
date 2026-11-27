"""Editing native profiles preserves effective scientific skill selections."""
from types import SimpleNamespace
from plugins.boltzmann import profiles
from plugins.boltzmann.host import profile_scope,read_config,update_config
from science_layer import wizards,service_wizard
from science_layer.profile_wizard import profile_wizard


def test_native_skill_policy_survives_unchanged_wizard_and_explicit_empty_selection(science_home,monkeypatch):
    from agent.skill_utils import get_disabled_skill_names
    a=profiles.create('a',skills=['biopython'])
    b=profiles.create('b')
    with profile_scope(a):
        update_config(lambda c:(c.pop('science',None),c.update(skills={'disabled':['biopython','owner-global'],
            'platform_disabled':{'cli':['scientific-writing'],'telegram':['biopython']}})))
    before=(science_home/'config.yaml').read_bytes()
    observed=[]
    def many(self,title,options,selected=()):
        assert title=='Scientific skills'
        observed.append(set(selected));return list(selected)
    monkeypatch.setattr(wizards.Wizard,'many',many)
    def services(ui,*args,**kwargs):ui.reviewed_services=[];return []
    monkeypatch.setattr(service_wizard,'selections',services)
    cli=SimpleNamespace(_console_print=lambda text:None,_clarify_callback=lambda questions:{
        'outcome':'submitted','answers':{'sci_setup':questions[0]['choices'][0]}})
    for name,home in [('a',a),('b',b),('a',a)]:
        with profile_scope(home):
            expected=set(profiles.scientific_skills())-get_disabled_skill_names('cli')
            cfg=read_config()
            if 'skills' in cfg.get('science',{}):expected=set(cfg['science']['skills'])
        assert profile_wizard(cli,name,update=True)
        assert observed[-1]==expected,'Missing science metadata must use the native effective policy; explicit [] stays empty.'
        with profile_scope(home):assert set(read_config()['science']['skills'])==expected
    assert observed[0] and not observed[1] and observed[0]==observed[2]
    assert (science_home/'config.yaml').read_bytes()==before
    with profile_scope(a):
        assert 'owner-global' in read_config()['skills']['disabled']
        assert read_config()['skills']['platform_disabled']['telegram']==['biopython']


def test_selected_scientific_skill_clears_cli_exclusion_without_changing_other_platforms(science_home):
    from agent.skill_utils import get_disabled_skill_names
    a=profiles.create('a')
    with profile_scope(a):
        update_config(lambda c:c['skills'].update(platform_disabled={'cli':['biopython','owner-cli'],
            'telegram':['biopython']},config={'owner':'retained'}))
    profiles.update('a',skills=['biopython'])
    with profile_scope(a):
        cfg=read_config()['skills']
        assert 'biopython' not in get_disabled_skill_names('cli'),'Selecting a skill must actually enable it in CLI.'
        assert cfg['platform_disabled']['cli']==['owner-cli']
        assert cfg['platform_disabled']['telegram']==['biopython'] and cfg['config']=={'owner':'retained'}


def test_update_profile_accepts_a_legacy_model_name(science_home):
    home = profiles.create('legacy-model-name')
    with profile_scope(home):
        update_config(lambda cfg: cfg.update(model='fixture-legacy-model'))

    class UI:
        def show(self, text):
            pass

        def many(self, title, options, selected=()):
            return ['biopython'] if title == 'Scientific skills' else []

        def choose(self, question, options):
            return options[0]

    assert profile_wizard(SimpleNamespace(), 'legacy-model-name', update=True, ui=UI())
    with profile_scope(home):
        config = read_config()
        assert config['model'] == 'fixture-legacy-model'
        assert config['science']['skills'] == ['biopython']
