"""Profile MCP grants use the gateway's exact tool names and the existing wizard."""

from types import SimpleNamespace

from plugins.boltzmann.host import profile_scope, update_config
from plugins.boltzmann.specialists import store
from science_layer.specialist_commands import dispatch
from tools.mcp_tool_schema import mcp_prefixed_tool_name


def test_specialist_editor_picks_profile_mcp_tools_and_preserves_frozen_turn(science_home, monkeypatch):
    from hermes_cli.gateway_connection import GatewayConnection
    from hermes_cli.gateway_session_store import GatewaySessionStore

    search, read, publish = (mcp_prefixed_tool_name('docs', name) for name in ('search', 'read', 'publish'))
    failed = mcp_prefixed_tool_name('auth-needed', 'work')
    disabled = mcp_prefixed_tool_name('off', 'work')
    connection = GatewayConnection()
    state = connection.state('fixture')
    state.info = {
        'tools': {'mcp-docs': [], 'mcp-auth-needed': [failed], 'mcp-off': [disabled]},
        'mcp_servers': [{'name': 'auth-needed', 'needs_auth': True}],
    }
    parent = SimpleNamespace(system_prompt='Frozen parent prompt', tools=[{'function': {'name': 'read_file'}}])
    cli = SimpleNamespace(session_id='fixture', _session_db=GatewaySessionStore(connection=connection), agent=parent)
    monkeypatch.setattr('science_layer.specialist_wizard.choices', lambda _: ({}, {}))

    class UI:
        def __init__(self, actions, answers=()):
            self.actions = iter(actions)
            self.answers = iter(answers)
            self.messages = []

        def choose(self, title, choices):
            if title == 'Review specialist':
                assert 'Edit MCPs' not in choices
            match = next(self.actions)
            entries = [choice for choice in choices if choice.startswith(match)]
            assert len(entries) == 1, (title, match, choices)
            return entries[0]

        def ask(self, question, **kwargs):
            return next(self.answers)

        def show(self, message):
            self.messages.append(message)

    owner_a, owner_b = (science_home / name for name in ('owner-a', 'owner-b'))
    owner_a.mkdir()
    owner_b.mkdir()
    with profile_scope(owner_a):
        update_config(lambda cfg: cfg.update(mcp_servers={
            'docs': {'url': 'https://fixture.invalid/', 'tools': {'include': ['read', 'search', 'future-*']}},
            'auth-needed': {'url': 'https://fixture.invalid/'},
            'off': {'url': 'https://fixture.invalid/', 'enabled': False},
        }))
        initial = UI(['Done', '[ ] [none 0/2] docs', 'Edit individual tools',
                      '[x] '+read, 'Done', 'Done', 'Save and enable'],
                     ['Search project documents', 'A cited summary'])
        assert dispatch(cli, '/Create_subagent reviewer', initial)
        saved = store.load('reviewer')
        assert saved.tools == (search,)
        assert saved.output == 'A cited summary'
        assert any('Authentication required' in message for message in initial.messages)
        assert any('Disabled in this profile' in message for message in initial.messages)
        assert any(f'Profile MCPs: docs (1) · {search}\nPrivate MCPs: none' in message
                   for message in initial.messages)

    with profile_scope(owner_b):
        # A stale in-memory catalog alone cannot assign a connection from another profile.
        ui = UI(['Save and enable'], ['An isolated reviewer', 'Results for profile B'])
        assert dispatch(cli, '/Create_subagent reviewer', ui)
        assert store.load('reviewer').tools == ()

    with profile_scope(owner_a):
        update_config(lambda cfg: cfg['mcp_servers']['docs']['tools']['include'].append('publish'))
        state.info['tools']['mcp-docs'] = [read, search, publish, mcp_prefixed_tool_name('docs', 'unapproved')]
        ui = UI(['Edit skills/tools and MCPs', 'Done', 'Search', 'Edit individual tools',
                 'Done', 'Done', 'Save and enable'], ['docs'])
        assert dispatch(cli, '/Update_subagent reviewer', ui)
        assert store.load('reviewer').tools == (search,)  # opening the group never expands a partial grant

        ui = UI(['Edit skills/tools and MCPs', '[selected] '+search, 'Done', '[ ] [none 0/3] docs',
                 '[x] [all 3/3] docs', 'Done', 'Save and enable'])
        assert dispatch(cli, '/Update_subagent reviewer', ui)
        assert store.load('reviewer').tools == ()
    assert parent.system_prompt == 'Frozen parent prompt'
    assert parent.tools == [{'function': {'name': 'read_file'}}]


def test_profile_mcp_catalog_filters_cached_schemas_for_the_owning_profile(science_home):
    from tools.mcp_schema_cache import config_fingerprint, write_cache_entry
    from science_layer.specialist_mcp import profile_connections

    docs = {'url': 'https://fixture.invalid/', 'tools': {'include': ['find_*']}}
    data = {'url': 'https://fixture.invalid/', 'tools': {'exclude': ['delete_*']}}
    off = {'url': 'https://fixture.invalid/', 'tools': {'include': []}}
    servers = {'docs': docs, 'data': data, 'off': off}
    for home in (science_home / 'a', science_home / 'b'):
        home.mkdir()
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(mcp_servers=servers))
    with profile_scope(science_home / 'a'):
        for name, config in servers.items():
            write_cache_entry(name, config_fingerprint(config), tools=[
                {'name': 'find_items', 'description': 'Find items'},
                {'name': 'delete_items', 'description': 'Delete items'},
            ])

    def tools_by_connection():
        return {entry.name: entry.tools for entry in profile_connections(None)}

    with profile_scope(science_home / 'a'):
        assigned = tools_by_connection()
        assert assigned == {name: {mcp_prefixed_tool_name(name, 'find_items'): 'Find items'}
                            if name != 'off' else {} for name in servers}
    with profile_scope(science_home / 'b'):
        assert tools_by_connection() == dict.fromkeys(servers, {})
    with profile_scope(science_home / 'a'):
        assert tools_by_connection() == assigned


def test_review_lists_private_mcp_connections_separately(science_home):
    from hermes_cli.config import atomic_config_replace
    from plugins.boltzmann.specialists.extensions import extension_home
    from science_layer.specialist_mcp import ProfileMCP, review_mcp_grants

    public = mcp_prefixed_tool_name('docs', 'search')
    private = mcp_prefixed_tool_name('personal', 'search')
    item = store.Specialist('reviewer', 'Search documents', tools=(public, private),
                            private_tools=(private,), extension_id='1'*32)
    home = extension_home(item)
    home.mkdir(parents=True)
    atomic_config_replace(home/'config.yaml', {'mcp_servers': {'personal': {'tools': {'include': ['search']}}}})
    assert review_mcp_grants(item, (ProfileMCP('docs', {public: 'Search'}),)).splitlines() == [
        f'Profile MCPs: docs (1) · {public}', f'Private MCPs: personal (1) · {private}',
    ]
