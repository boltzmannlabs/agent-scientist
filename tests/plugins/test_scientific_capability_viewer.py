"""SCI capability cards report owner metadata; setup needs explicit publication."""
from copy import deepcopy
from types import SimpleNamespace

import pytest


class CapabilityUI:
    def __init__(self, *steps):
        self.steps = iter(steps)
        self.menus = []
        self.messages = []

    def choose(self, title, choices):
        self.menus.append((title, choices))
        prefix = next(self.steps)
        return next(choice for choice in choices if choice.startswith(prefix))

    def show(self, text):
        self.messages.append(text)


def test_skill_and_toolset_switches_use_profile_policy_at_next_launch(science_home, monkeypatch):
    from agent.skill_utils import get_disabled_skill_names
    from plugins.boltzmann import profiles
    from plugins.boltzmann.host import profile_scope, read_config, update_config
    from science_layer.inventory_commands import dispatch
    from science_layer.inventory_controls import cli_toolsets

    def forbidden(*args, **kwargs):
        pytest.fail('The inventory must not discover plugins')

    monkeypatch.setattr('hermes_cli.plugins.discover_plugins', forbidden)
    a, b = profiles.create('controls-a'), profiles.create('controls-b')
    for home in (a, b):
        with profile_scope(home):
            update_config(lambda config: config.update(
                platform_toolsets={'cli': ['hermes-cli', 'no_mcp', 'mcp-fixture'],
                                   'telegram': ['web']},
                mcp_servers={'fixture': {'url': 'https://fixture.invalid/mcp'}},
            ))
        skill = home / 'skills' / 'folder' / 'SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text('---\nname: fixture-skill\ndescription: Domain fixture\n---\nInstructions.')
    untouched = (b / 'config.yaml').read_bytes()
    cli = SimpleNamespace(agent=SimpleNamespace(tools=[], system_prompt='Frozen prefix'))
    with profile_scope(a):
        original = read_config()
        original_tools = cli_toolsets(original)
        required = CapabilityUI('clarify [toolset]', 'Done')
        assert dispatch(cli, '/capabilities search toolset clarify', required)
        assert 'Required' in required.menus[-1][0]
        assert not any(choice.startswith('Disable') for choice in required.menus[-1][1])
        skill_ui = CapabilityUI('fixture-skill [skill]', 'Disable skill', 'Done')
        assert dispatch(cli, '/capabilities search fixture-skill', skill_ui)
        assert 'fixture-skill' in get_disabled_skill_names('cli')
        tools_ui = CapabilityUI('web [toolset]', 'Disable toolset', 'Done')
        assert dispatch(cli, '/capabilities search toolset web', tools_ui)
        config = read_config()
        assert cli_toolsets(config) == original_tools - {'web'}
        assert 'no_mcp' in config['platform_toolsets']['cli']
        assert 'mcp-fixture' in config['platform_toolsets']['cli']
        assert config['mcp_servers'] == original['mcp_servers']
        assert config['platform_toolsets']['telegram'] == original['platform_toolsets']['telegram']
    with profile_scope(b):
        assert 'fixture-skill' not in get_disabled_skill_names('cli')
        assert 'web' in cli_toolsets(read_config())
    with profile_scope(a):
        assert dispatch(cli, '/capabilities search fixture-skill', CapabilityUI('fixture-skill [skill]', 'Enable skill', 'Done'))
        assert dispatch(cli, '/capabilities search toolset web', CapabilityUI('web [toolset]', 'Enable toolset', 'Done'))
        assert 'fixture-skill' not in get_disabled_skill_names('cli')
        assert cli_toolsets(read_config()) == original_tools
    assert (b / 'config.yaml').read_bytes() == untouched
    assert cli.agent.system_prompt == 'Frozen prefix'


def test_plugin_switch_uses_admission_and_requires_reviewed_setup(science_home, monkeypatch):
    from hermes_cli import plugins_admission
    from hermes_cli.plugin_capabilities import granted_capabilities
    from plugins.boltzmann.host import read_config, update_config
    from science_layer.inventory_commands import dispatch

    plugin = science_home / 'plugins' / 'capability-test-plugin'
    plugin.mkdir(parents=True)
    (plugin / 'plugin.yaml').write_text(
        'name: capability-test-plugin\nversion: "1.0.0"\n'
        'requires_env: [CAPABILITY_TEST_KEY]\ncapabilities: [tools.override]\n'
    )
    (plugin / '__init__.py').write_text('raise AssertionError("Plugin code must stay unloaded")\n')
    update_config(lambda config: config['plugins'].setdefault('entries', {}).update({
        'capability-test-plugin': {'settings': {'sample': 'retained'}},
    }))
    admitted = []

    def admit(enabled, disabled, **kwargs):
        admitted.append(kwargs['plugin'])
        update_config(lambda config: config['plugins'].update(enabled=sorted(enabled), disabled=sorted(disabled)))

    monkeypatch.setattr(plugins_admission, 'admit_plugin_set_change', admit)
    cli = SimpleNamespace(agent=SimpleNamespace(tools=[], system_prompt='Frozen prefix'))
    command = '/capabilities search capability-test-plugin'
    ui = CapabilityUI('capability-test-plugin [plugin] — Setup required', 'Configure',
                      'Grant these permissions', 'capability-test-plugin [plugin] — Disabled',
                      'Enable plugin', 'Enable plugin', 'Done')
    ui.secret = lambda name, prompt: 'controlled-plugin-key'
    assert dispatch(cli, command, ui)
    assert admitted == ['capability-test-plugin']
    assert 'Enable plugin' not in ui.menus[1][1]
    assert granted_capabilities('capability-test-plugin') == {'tools.override'}
    assert 'controlled-plugin-key' not in str(ui.menus + ui.messages)
    saved = (science_home / '.env').read_bytes()
    ui = CapabilityUI('capability-test-plugin [plugin] — Enabled', 'Disable plugin', 'Done')
    assert dispatch(cli, command, ui)
    assert admitted == ['capability-test-plugin', None]
    assert 'capability-test-plugin' in read_config()['plugins']['disabled']
    assert read_config()['plugins']['entries']['capability-test-plugin']['settings'] == {'sample': 'retained'}
    assert (science_home / '.env').read_bytes() == saved
    assert cli.agent.system_prompt == 'Frozen prefix'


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
            update_config(lambda cfg: cfg.update(platform_toolsets={'cli':['file','skills','mcp-fixture']},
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
            assert next(r for r in rows if r.kind=='skill' and r.name=='declared-name').enabled is (home==b)
            plugin=next(r for r in rows if r.kind=='plugin' and r.name=='caps-fixture')
            assert ('Missing credential/environment slots: SCI_CAPS_FIXTURE_KEY.' in plugin.detail) is (home==b)
            assert 'fixture-owner-private' not in str(rows)
            assert next(r for r in rows if r.kind=='MCP' and r.name=='fixture').pending
            ui=ScriptUI(lambda t,c:next(x for x in c if x.startswith('Skills (')),
                'Next page','Previous page','Search','no-matching-fixture','Clear search','Back',
                lambda t,c:next(x for x in c if x.startswith('Plugins (')),'Back',
                'Search','fixture',lambda t,c:next(x for x in c if x.startswith('fixture [MCP]')),'Back','Done')
            assert dispatch(cli,'/capabilities',ui)
            assert all('Service providers' not in choice for _, choices in ui.menus for choice in choices)
            assert any('No matches.' in title for title,_ in ui.menus)
            assert any('Explicit allowlist: 1 entries.' in title for title,_ in ui.menus)
            assert any('Pending new conversation' in str(choices) for _,choices in ui.menus)
            assert ui.messages==['Capabilities closed. Nothing changed.']
            assert not cli._sci_inventory_open
    assert snapshot==(cli.agent,cli.conversation_history)
    after={p:p.read_bytes() for h in (science_home,a,b) for p in h.rglob('*') if p.is_file()}
    assert after==before


def test_capability_mcp_switch_preserves_permissions_and_other_profiles(science_home, monkeypatch):
    from hermes_cli import mcp_config
    from plugins.boltzmann import profiles
    from plugins.boltzmann.host import profile_scope, read_config, save_secret, update_config
    from science_layer.inventory_commands import dispatch
    from tools.mcp_tool_common import mcp_server_enabled

    def forbidden(*args, **kwargs):
        pytest.fail('Changing the saved switch must not probe the connection')

    monkeypatch.setattr(mcp_config, '_probe_single_server', forbidden)
    a, b = profiles.create('toggle-a'), profiles.create('toggle-b')
    servers = {
        'openalex': {'url': 'https://openalex.example.test/mcp', 'auth': 'oauth',
                     'tools': {'include': ['search_works']}},
        'gprofiler': {'url': 'https://gprofiler.example.test/mcp', 'tools': {'include': ['enrichment']}},
    }
    for home in (a, b):
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(
                mcp_servers=deepcopy(servers),
                platform_toolsets={'cli': ['mcp-openalex', 'mcp-gprofiler']},
                agent={'disabled_toolsets': ['mcp-gprofiler']},
            ))
            save_secret('MCP_TEST_KEY', f'fixture-{home.name}')
    untouched = {path: path.read_bytes()
                 for path in (science_home / 'config.yaml', b / 'config.yaml', a / '.env', b / '.env')}
    cli = SimpleNamespace(agent=SimpleNamespace(tools=[], system_prompt='Frozen prefix'))
    snapshot = deepcopy(cli.agent)

    class UI:
        def __init__(self, *steps):
            self.steps = iter(steps)
            self.messages = []

        def choose(self, title, choices):
            prefix = next(self.steps)
            return next(choice for choice in choices if choice.startswith(prefix))

        def show(self, text):
            self.messages.append(text)

    with profile_scope(a):
        original = deepcopy(read_config())
        ui = UI('MCP connections (', 'openalex [MCP] — Enabled', 'Disable connection',
                'openalex [MCP] — Disabled', 'Done')
        assert dispatch(cli, '/capabilities', ui)
        expected = deepcopy(original)
        expected['mcp_servers']['openalex']['enabled'] = False
        assert read_config() == expected
        assert ui.messages[0].startswith('Disabled openalex')
        assert not mcp_server_enabled(mcp_config._get_mcp_servers()['openalex'])
    with profile_scope(b):
        assert mcp_server_enabled(mcp_config._get_mcp_servers()['openalex'])
        ui = UI('MCP connections (', 'openalex [MCP] — Enabled', 'Back', 'Done')
        assert dispatch(cli, '/capabilities', ui)
        assert ui.messages == ['Capabilities closed. Nothing changed.']
    with profile_scope(a):
        ui = UI('MCP connections (', 'openalex [MCP] — Disabled', 'Enable connection',
                'openalex [MCP] — Enabled', 'Done')
        assert dispatch(cli, '/capabilities', ui)
        expected['mcp_servers']['openalex']['enabled'] = True
        assert read_config() == expected
        assert ui.messages[0].startswith('Enabled openalex')
        assert mcp_server_enabled(mcp_config._get_mcp_servers()['openalex'])
    assert cli.agent == snapshot
    assert all(path.read_bytes() == value for path, value in untouched.items())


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
