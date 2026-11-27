"""MCP replacement credentials are verified before a profile can publish them."""
from types import SimpleNamespace
import pytest
from plugins.boltzmann import profiles,services
from plugins.boltzmann.host import profile_scope,read_config,save_secret,update_config
from science_layer.service_wizard import selections


@pytest.mark.parametrize('failure_type',[PermissionError,Exception])
def test_replacement_key_requires_handshake_and_failure_recovers_without_losing_selection(science_home,monkeypatch,failure_type):
    from agent.secret_scope import get_secret
    target=profiles.create('target')
    config={'url':'https://fixture.example/mcp','headers':{'Authorization':'Bearer ${SCI_FIXTURE_MCP_KEY}'},
        'enabled':True,'tools':{'include':['approved'],'resources':False,'prompts':False}}
    with profile_scope(target):
        update_config(lambda c:c.update(mcp_servers={'controlled':config}))
        save_secret('SCI_FIXTURE_MCP_KEY','fixture-before')
        current=read_config()
    before={name:(target/name).read_bytes() for name in ('config.yaml','.env')}
    attempts=[];messages=[];prompts=[]
    def probe(name,raw,**kwargs):
        key=get_secret('SCI_FIXTURE_MCP_KEY');attempts.append(key)
        if key=='fixture-rejected':
            exc=failure_type('Controlled rejected credential');exc.failure_class='auth_required';raise exc
        return [('approved','Approved tool'),('later','Not selected automatically')]
    from hermes_cli import mcp_config
    monkeypatch.setattr(mcp_config,'_probe_single_server',probe)
    keys=iter(['fixture-rejected','fixture-good'])
    def choose(question,options):
        prompts.append(question)
        if 'SCI_FIXTURE_MCP_KEY' in question:return 'Enter new profile key'
        if 'setup failed' in question:return 'Choose another credential'
        if 'keep the current' in question:return 'Keep current selection'
        if 'Approve this connection' in question:return 'Connect and discover'
        raise AssertionError((question,options))
    def many(title,options,selected=()):
        if title=='MCP connections':return ['mcp:controlled']
        if title.startswith('Plugins'):return []
        assert 'approved' in selected,'Reconnect should preselect the existing explicit allowlist.'
        return ['approved']
    ui=SimpleNamespace(choose=choose,many=many,secret=lambda *args:next(keys),show=messages.append)
    result=selections(ui,current,target_home=target)
    assert attempts==['fixture-rejected','fixture-good'],'A replacement key must never bypass discovery via Keep current.'
    assert result[0]['config']['tools']['include']==['approved']
    assert {name:(target/name).read_bytes() for name in before}==before
    profiles.update('target',services=result,reviewed_services=ui.reviewed_services)
    with profile_scope(target):
        assert get_secret('SCI_FIXTURE_MCP_KEY')=='fixture-good'
        assert read_config()['mcp_servers']['controlled']['enabled']
    assert not (science_home/'.env').exists()
    assert all('fixture-rejected' not in str(text) and 'fixture-good' not in str(text) for text in messages)


def test_cursor_secret_reference_and_reenabled_mcp_are_verified_with_explicit_current_tools(science_home,monkeypatch):
    from agent.secret_scope import get_secret
    from hermes_cli import mcp_config
    raw={'url':'https://fixture.example/mcp','headers':{'X-Api-Key':'${env:SCI_FIXTURE_MCP_KEY}'},'enabled':False,
        'tools':{'include':['approved'],'resources':False,'prompts':False}}
    update_config(lambda c:c.update(mcp_servers={'controlled':raw}))
    attempts=[]
    def probe(name,config,**kwargs):
        attempts.append(get_secret('SCI_FIXTURE_MCP_KEY'))
        return [('approved','Approved tool'),('new-tool','New service capability')]
    monkeypatch.setattr(mcp_config,'_probe_single_server',probe)
    def choose(question,options):
        if 'SCI_FIXTURE_MCP_KEY' in question:return 'Enter new profile key'
        if 'keep the current' in question:return 'Keep current selection'
        return options[0]
    def many(title,options,selected=()):
        if title=='MCP connections':return ['mcp:controlled']
        if title.startswith('Plugins'):return []
        return list(selected)
    ui=SimpleNamespace(choose=choose,many=many,secret=lambda *args:'fixture-new',show=lambda text:None)
    result=selections(ui,read_config(),target_home=science_home)
    assert attempts==['fixture-new'],'Disabled connections and Cursor secret references need a fresh native handshake.'
    assert result[0]['config']['enabled'] and result[0]['config']['tools']['include']==['approved']
    assert result[0]['secrets']=={'SCI_FIXTURE_MCP_KEY':'fixture-new'}


def test_edit_integrations_can_keep_reviewed_mcp_without_reconnecting(science_home):
    reviewed = {'kind': 'mcp', 'name': 'pubmed', 'config': {'tools': {'include': ['fixture-tool']}},
                'secrets': {'FIXTURE_KEY': 'draft-only'}, 'verified': True}

    def many(title, options, selected=()):
        if title == 'MCP connections':
            assert list(selected) == ['mcp:pubmed']
        return list(selected)

    def choose(question, options):
        assert question.startswith('pubmed: use the configuration already reviewed')
        return 'Keep reviewed configuration'

    ui = SimpleNamespace(many=many, choose=choose)
    assert selections(ui, read_config(), target_home=science_home, draft_services=[reviewed]) == [reviewed]
    assert not (science_home / '.env').exists()
