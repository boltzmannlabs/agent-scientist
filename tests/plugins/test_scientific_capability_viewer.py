"""SCI capability cards report owner metadata; setup needs explicit publication."""
from copy import deepcopy
from types import SimpleNamespace

import pytest


def test_capability_metadata_and_picker_follow_owner_without_probes_or_prompt_changes(science_home, monkeypatch):
    from plugins.boltzmann import profiles
    from plugins.boltzmann.host import profile_scope, update_config, save_secret
    from hermes_cli.config import load_config_readonly
    from hermes_cli import mcp_config
    from science_layer.inventory_metadata import inventory
    from science_layer.inventory_commands import dispatch
    from model_tools import discover_builtin_tools

    class ScriptUI:
        def __init__(self,*steps):self.steps=iter(steps);self.menus=[];self.messages=[]
        def show(self,text):self.messages.append(text)
        def choose(self,title,choices):
            self.menus.append((title,choices));step=next(self.steps)
            answer=step(title,choices) if callable(step) else step
            assert answer in choices,(answer,title)
            return answer
        def ask(self,title):return next(self.steps)

    discover_builtin_tools()
    a, b = profiles.create('caps-a'), profiles.create('caps-b')
    for home in (a, b):
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(platform_toolsets={'cli':['file','skills','no_mcp','mcp-fixture']},
                agent={'disabled_toolsets':['clarify']}, skills={'disabled':['declared-name'] if home==a else []},
                plugins={'enabled':['caps-fixture']},
                mcp_servers={'fixture':{'url':'https://fixture.invalid/mcp','enabled':True,'tools':{'include':['lookup']}}}))
            if home==a: save_secret('SCI_CAPS_FIXTURE_KEY','fixture-owner-private')
            load_config_readonly()
        for index in range(11):
            path=home/'skills'/f'fixture-{index:02}';path.mkdir(parents=True)
            (path/'SKILL.md').write_text('---\nname: '+('declared-name' if index==0 else f'fixture-{index}')+'\ndescription: Fixture\n---\nInstructions')
        plugin=home/'plugins/caps-fixture';plugin.mkdir(parents=True)
        (plugin/'plugin.yaml').write_text('name: caps-fixture\nversion: "1.0.0"\ndescription: Fixture\nrequires_env:\n  - SCI_CAPS_FIXTURE_KEY\n')
        (plugin/'__init__.py').write_text('raise AssertionError("Viewing must not load plugin code")\n')
    before={p:p.read_bytes() for h in (science_home,a,b) for p in h.rglob('*') if p.is_file()}
    def forbidden(*args,**kwargs):raise AssertionError('Capability browsing must not probe or activate services')
    monkeypatch.setattr(mcp_config,'_probe_single_server',forbidden)
    monkeypatch.setattr('hermes_cli.plugins.discover_plugins',forbidden)
    cli=SimpleNamespace(agent=SimpleNamespace(tools=[{'function':{'name':'tool_search'}}],
        valid_tool_names={'tool_search','read_file'},system_prompt='Frozen prefix'),
        conversation_history=[{'role':'user','content':'Retained'}],_sci_deferred_mcp={'fixture'})
    snapshot=deepcopy((cli.agent,cli.conversation_history))
    for home in (a,b,a):
        with profile_scope(home):
            rows=inventory(cli)
            assert next(r for r in rows if r.kind=='tool' and r.name=='read_file').in_session is None
            assert next(r for r in rows if r.kind=='tool' and r.name=='clarify').enabled
            assert next(r for r in rows if r.kind=='skill' and r.name=='fixture-00').enabled is (home==b)
            plugin=next(r for r in rows if r.kind=='plugin' and r.name=='caps-fixture')
            assert ('Missing credential/environment slots: SCI_CAPS_FIXTURE_KEY.' in plugin.detail) is (home==b)
            assert 'fixture-owner-private' not in str(rows)
            assert next(r for r in rows if r.kind=='MCP' and r.name=='fixture').pending
            ui=ScriptUI(lambda t,c:next(x for x in c if x.startswith('Skills (')),
                'Next page','Previous page','Search','no-matching-fixture','Clear search','Back',
                lambda t,c:next(x for x in c if x.startswith('Service providers (')),'Back',
                'Search','fixture',lambda t,c:next(x for x in c if x.startswith('fixture [MCP]')),'Back','Done')
            assert dispatch(cli,'/capabilities',ui)
            assert any('No matches.' in title for title,_ in ui.menus)
            assert any('Explicit allowlist: 1 entries.' in title for title,_ in ui.menus)
            assert any('Pending new conversation' in str(choices) for _,choices in ui.menus)
            assert ui.messages==['Capabilities closed. Nothing changed.']
            assert not cli._sci_inventory_open
    assert snapshot==(cli.agent,cli.conversation_history)
    after={p:p.read_bytes() for h in (science_home,a,b) for p in h.rglob('*') if p.is_file()}
    assert after==before


@pytest.mark.parametrize('mode',['cancel','save','conflict'])
def test_default_setup_retries_and_only_publishes_reviewed_tools_after_confirmation(science_home,monkeypatch,mode):
    from plugins.boltzmann import profiles
    from plugins.boltzmann.host import profile_scope, update_config, read_config
    from hermes_cli.config import load_config_readonly
    from hermes_cli import mcp_config
    from science_layer.inventory_commands import dispatch
    from science_layer.skill_add import Cancelled

    a,b=profiles.create('setup-a'),profiles.create('setup-b')
    existing={'url':'https://custom.invalid/mcp','enabled':False,'tools':{'include':['owner']}}
    with profile_scope(a):
        update_config(lambda cfg:cfg.update(mcp_servers={'tooluniverse':existing},
            platform_toolsets={'cli':['file']},agent={'disabled_toolsets':['mcp-pubmed']}))
        load_config_readonly();original=deepcopy(read_config())
    untouched={h:(h/'config.yaml').read_bytes() for h in (science_home,b)}
    attempts=[];messages=[]
    def probe(name,raw,**kwargs):
        attempts.append(name)
        if len(attempts)==1:raise ConnectionError('Controlled setup failure; fixture-secret-not-for-display')
        return [('lookup','Lookup fixture'),('future','Never selected')]
    monkeypatch.setattr(mcp_config,'_probe_single_server',probe)
    cli=SimpleNamespace(agent=SimpleNamespace(tools=[{'name':'retained'}],system_prompt='Frozen prefix'))
    snapshot=deepcopy(cli.agent)
    class UI:
        def ask(self,title):raise AssertionError('Unexpected free text: '+title)
        def show(self,text):messages.append(text)
        def choose(self,title,choices):
            if title.startswith('Missing standard MCPs'):
                assert not any('tooluniverse —' in x for x in choices)
                return 'Done' if '1 selected' in title else next(x for x in choices if x.startswith('pubmed —'))
            if title.startswith('Approve this connection'):return 'Connect and discover'
            if 'setup failed' in title:return 'Retry connection'
            if title.startswith('pubmed individual tools'):
                return 'Done' if '1 selected' in title else next(x for x in choices if x.startswith('lookup —'))
            if title.startswith('Save and enable'):
                if mode=='cancel':raise Cancelled()
                if mode=='conflict':update_config(lambda cfg:cfg.update(profile_note='Concurrent owner edit'))
                return 'Save and enable for the next session'
            raise AssertionError((title,choices))
    with profile_scope(a):
        assert dispatch(cli,'/capabilities setup',UI())
        saved=read_config()
        assert saved['mcp_servers']['tooluniverse']==existing
        assert saved['agent']==original['agent']
        assert attempts==['pubmed','pubmed'],messages
        if mode=='save':
            assert saved['mcp_servers']['pubmed']['tools']=={'include':['lookup'],'resources':False,'prompts':False}
            assert saved['mcp_servers']['pubmed']['enabled']
            assert 'mcp-pubmed' in saved['platform_toolsets']['cli'] and cli._sci_deferred_mcp=={'pubmed'}
            assert any(m.startswith('Saved: pubmed') for m in messages)
        else:
            expected=deepcopy(original)
            if mode=='conflict':expected['profile_note']='Concurrent owner edit'
            assert saved==expected and not getattr(cli,'_sci_deferred_mcp',None)
            assert not any(m.startswith('Saved:') for m in messages)
            assert 'cancelled' in messages[-1].lower() if mode=='cancel' else 'could not complete' in messages[-1]
        assert cli.agent==snapshot and not cli._sci_inventory_open
    assert all((h/'config.yaml').read_bytes()==value for h,value in untouched.items())
    assert 'fixture-secret-not-for-display' not in str(messages)
