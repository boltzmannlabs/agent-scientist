"""Creation follows SCI's sequence while native publication preserves private state."""
from copy import deepcopy
from types import SimpleNamespace

import pytest


def test_creation_selects_both_sections_before_credentials_and_publishes_private_oauth(science_home,monkeypatch):
    from plugins.boltzmann import profiles,auth,nodeapi_helpers
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import save_secret,read_config,update_config,profile_scope
    from science_layer.profile_wizard import profile_wizard
    from science_layer.skill_add import Cancelled
    from hermes_cli import mcp_config
    from tools.mcp_oauth import HermesTokenStorage
    from dotenv import dotenv_values
    save_secret('API_KEY','fixture-alpha');save_secret('BOLTZMANN_API_KEY','fixture-boltzmann')
    save_secret('UNRELATED_LLM_KEY','fixture-private-model')
    update_config(lambda cfg:cfg.update(mcp_servers={
        'alpha':{'url':'https://alpha.example.test/mcp','auth':'oauth','headers':{'Authorization':'Bearer ${API_KEY}'},'tools':{'include':['allowed']}},
        'beta':{'url':'https://beta.example.test/mcp','headers':{'Authorization':'Bearer fixture-beta'},'tools':{'include':['allowed']}}}))
    baseline=(science_home/'config.yaml').read_bytes();keys=(science_home/'.env').read_bytes()
    original_tokens=HermesTokenStorage('alpha',hermes_home=science_home)._state_paths()[0]
    original_tokens.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
    original_tokens.write_text('{"fixture":"original-main-token"}')
    token_before=original_tokens.read_bytes();events=[];scratch_paths=[];messages=[]
    def verify(key):
        events.append('verify');assert key=='fixture-boltzmann'
        return AuthenticationResult(True,'verified',email='fixture@example.test',credits=25,frozen_credits=2)
    monkeypatch.setattr(nodeapi_helpers,'authenticate_api_key',verify)
    monkeypatch.setattr(profiles,'authenticate_api_key',verify)
    def probe(name,config,**kwargs):
        from plugins.boltzmann.host import get_home
        from agent.secret_scope import current_secret_scope
        assert events.index('Plugins (plugin-wide permissions)') < len(events)-1
        scratch=get_home();scratch_paths.append(scratch)
        assert scratch!=science_home
        values=current_secret_scope()
        expected='fixture-alpha' if name=='alpha' else 'fixture-beta'
        assert expected in values.values()
        if name=='alpha':
            token=HermesTokenStorage(name,hermes_home=scratch)._state_paths()[0]
            token.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
            token.write_text('{"fixture":"new-profile-token"}')
            HermesTokenStorage('unselected',hermes_home=scratch)._state_paths()[0].write_text('{"fixture":"do-not-copy"}')
        events.append('probe-'+name)
        return [('allowed','Selected scientific operation'),('future','Not approved')]
    monkeypatch.setattr(mcp_config,'_probe_single_server',probe)
    class UI:
        def __init__(self,cli):self.cli=cli
        def show(self,text):messages.append(text)
        def many(self,title,options,selected=()):
            events.append(title)
            if title=='Scientific skills':return ['biopython']
            if title=='MCP connections':return ['mcp:alpha','mcp:beta']
            if title=='Plugins (plugin-wide permissions)':return ['plugin:boltzmann']
            assert ': allowed tools ' in title
            return ['allowed']
        def choose(self,question,choices):
            events.append(question)
            if ': allowed tools ' in question:
                return 'Done' if any(choice.startswith('[selected] allowed') for choice in choices) else next(choice for choice in choices if choice.startswith('allowed —'))
            if question.startswith('Credential '):return 'Use existing key from source profile'
            if question.startswith('Approve Boltzmann'):return 'Validate key'
            if question.startswith('Approve this service'):return 'Approve sign-in'
            if question.startswith('Approve handshake'):return 'Check connection'
            if question.startswith('Optional sources'):return 'Done'
            if question.startswith('Create profile “'):return 'Create profile'
            if question.startswith('Activate the new'):raise Cancelled()
            raise AssertionError((question,choices))
    cache=object();cli=SimpleNamespace(_cached_system_prompt=cache)
    assert profile_wizard(cli,'ordered',ui=UI(cli)) is True
    target=science_home/'profiles/ordered'
    with profile_scope(target):
        cfg=read_config()
        assert cfg['science']['modules']==['*'] and auth.available()
        assert cfg['science']['skills']==['biopython']
        for name in ('alpha','beta'):
            assert cfg['mcp_servers'][name]['tools']=={'include':['allowed'],'resources':False,'prompts':False}
        destination=HermesTokenStorage('alpha',hermes_home=target)._state_paths()[0]
        assert destination.read_text()=='{"fixture":"new-profile-token"}'
        assert destination.stat().st_mode & 0o777==0o600
        assert not HermesTokenStorage('unselected',hermes_home=target)._state_paths()[0].exists()
    saved=dotenv_values(target/'.env')
    assert 'fixture-alpha' in saved.values() and 'fixture-beta' in saved.values()
    assert saved['BOLTZMANN_API_KEY']=='fixture-boltzmann' and 'UNRELATED_LLM_KEY' not in saved
    assert len([key for key in saved if key.startswith('MCP_')])==2
    assert events[:3]==['Scientific skills','MCP connections','Plugins (plugin-wide permissions)']
    first_credential=next(i for i,event in enumerate(events) if event.startswith('Credential '))
    sources=next(i for i,event in enumerate(events) if event.startswith('Optional sources'))
    confirmation=next(i for i,event in enumerate(events) if event.startswith('Create profile “'))
    assert 2<first_credential<events.index('verify')<sources<confirmation
    assert not any(event.startswith(('Save these','Boltzmann scientific modules')) for event in events)
    assert all(not path.exists() for path in scratch_paths)
    assert (science_home/'config.yaml').read_bytes()==baseline and (science_home/'.env').read_bytes()==keys
    assert original_tokens.read_bytes()==token_before and cli._cached_system_prompt is cache
    assert all('fixture-alpha' not in str(text) and 'fixture-beta' not in str(text) and 'fixture-boltzmann' not in str(text) for text in messages)
    def interrupted_probe(*args,**kwargs):
        from plugins.boltzmann.host import get_home
        scratch_paths.append(get_home())
        cli._science_cancel.set()
        raise InterruptedError('Controlled cancellation during connection')
    monkeypatch.setattr(mcp_config,'_probe_single_server',interrupted_probe)
    start=len(events)
    assert profile_wizard(cli,'cancelled-connection',ui=UI(cli)) is True
    assert not (science_home/'profiles/cancelled-connection').exists()
    assert not any('setup failed' in question for question in events[start:])
    assert all(not path.exists() for path in scratch_paths)
    assert original_tokens.read_bytes()==token_before and cli._cached_system_prompt is cache


def test_creation_keeps_cancelled_drafts_private_and_maps_approved_docker_sources(science_home,monkeypatch):
    from plugins.boltzmann import profiles,profile_environment
    from plugins.boltzmann.host import update_config,read_config,profile_scope
    from science_layer.profile_wizard import profile_wizard
    from science_layer.skill_add import Cancelled
    update_config(lambda cfg:cfg.update(model='fixture-legacy-model',reasoning={'effort':'minimal'},terminal={'backend':'docker','docker_image':'fixture:no-pull',
        'docker_volumes':['/private:/data:rw'],'env_passthrough':['PRIVATE_KEY']}))
    monkeypatch.setattr(profile_environment,'prepare',lambda terminal:terminal)
    source=science_home/'reference.txt';source.write_text('PRIVATE CONTENT MUST NOT BE READ IN SETUP')
    baseline=(science_home/'config.yaml').read_bytes();messages=[]
    class UI:
        def __init__(self,cli,save):self.cli=cli;self.save=save;self.added=False
        def show(self,text):messages.append(text)
        def many(self,*args,**kwargs):return []
        def ask(self,question):assert question.startswith('Source path');return str(source)
        def choose(self,question,choices):
            if question.startswith('Optional sources'):
                if self.added:return 'Done'
                self.added=True;return 'Add file/folder'
            if question=='Source access':return 'Allow local reading/processing'
            if question.startswith('Create profile “'):
                if not self.save:raise Cancelled()
                return 'Create profile'
            if question.startswith('Activate the new'):return 'Stay in current profile'
            raise AssertionError((question,choices))
    cli=SimpleNamespace()
    assert profile_wizard(cli,'docker-review',ui=UI(cli,False)) is True
    assert not (science_home/'profiles/docker-review').exists()
    assert profile_wizard(cli,'docker-review',ui=UI(cli,True)) is True
    target=science_home/'profiles/docker-review'
    with profile_scope(target):
        cfg=read_config()
        assert cfg['model']=='fixture-legacy-model' and cfg['reasoning']=={'effort':'minimal'}
        assert f'{source}:/sources/0:ro' in cfg['terminal']['docker_volumes']
        assert '/private:/data:rw' not in cfg['terminal']['docker_volumes'] and not cfg['terminal']['env_passthrough']
        assert cfg['science']['sources']==[{'reference':str(source),'access':'read-local'}]
        assert '/sources/0' in (target/'SOUL.md').read_text()
        assert 'PRIVATE CONTENT MUST NOT BE READ' not in (target/'SOUL.md').read_text()
    assert (science_home/'config.yaml').read_bytes()==baseline
    assert source.read_text()=='PRIVATE CONTENT MUST NOT BE READ IN SETUP'
    seed=read_config();seed['model']={'provider':'custom','api_key':'fixture-inline-not-copyable'}
    with pytest.raises(ValueError,match='inline API key'):profiles.reviewed_model_seed(seed)
