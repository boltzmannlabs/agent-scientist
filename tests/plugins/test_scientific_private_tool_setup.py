"""Private Add_tool keeps inference with its owner and failures in the editor."""
import json
from types import SimpleNamespace

import httpx
import pytest

from plugins.boltzmann import auth, model_context
from plugins.boltzmann.host import get_home, profile_scope, save_secret, update_config
from plugins.boltzmann.specialists import store
from science_layer import specialist_private_setup, specialist_tool_setup
from science_layer.specialist_commands import dispatch
from science_layer.specialist_editor_state import drafts


def parent_proxy(home, provider='boltzmann_models'):
    from hermes_cli.gateway_agent import GatewayAgent
    from hermes_cli.gateway_connection import GatewayConnection
    from plugins.boltzmann.model_gateway import DEFAULT_BASE_URL
    parent = GatewayAgent(connection=GatewayConnection(), session_id='owner-' + home.name,
        provider=provider, model='glm' if provider == 'boltzmann_models' else 'fixture-model',
        base_url=DEFAULT_BASE_URL if provider == 'boltzmann_models' else 'https://openrouter.ai/api/v1',
        api_mode='chat_completions')
    assert parent.api_key is None  # The real CLI proxy intentionally never holds the model key.
    parent.connection.state(parent.session_id).info = {'tools': {'fixture': ['owner_tool']}}
    return parent


def authorize(home, key):
    home.mkdir(parents=True, exist_ok=True)
    with profile_scope(home):
        save_secret('BOLTZMANN_API_KEY', key)
        save_secret('OPENROUTER_API_KEY', 'openrouter-' + key)
        auth.authorize_saved_key()
        update_config(lambda c: c.update(model={'provider': 'boltzmann_models', 'default': 'glm'},
            compression={'enabled': False}, auxiliary={'title': {'enabled': False}}))


def test_private_setup_uses_owner_model_with_native_proxy_and_tools_across_profiles(science_home, monkeypatch):
    import openai
    from plugins.boltzmann.specialists.extensions import capability_scope, private_setup_scope
    from plugins.boltzmann.model_gateway import owner_home
    from agent.secret_scope import get_secret_str
    import model_tools

    monkeypatch.setattr(auth, 'validate_api_key', lambda key: True)
    monkeypatch.setattr(model_context, 'model_limits', lambda model: model_context.ModelLimits(131072, 4096, 'fixture'))
    a, b = science_home / 'profiles/a', science_home / 'profiles/b'
    for home in (science_home, a, b):
        authorize(home, 'fixture-' + home.name)
    calls, active, clients = [], {}, []
    original = openai.OpenAI.__init__

    def response(request):
        body = json.loads(request.content)
        calls.append(body)
        home, private, key = active['home'], active['private'], active['key']
        assert request.headers['Authorization'] == 'Bearer ' + key
        assert get_home() == private and not get_secret_str('BOLTZMANN_API_KEY', '')
        assert owner_home() == home
        if len(calls) == active['first_call'] + 1:
            message = {'role': 'assistant', 'content': None, 'tool_calls': [{'id': 'setup-write',
                'type': 'function', 'function': {'name': 'write_file', 'arguments': json.dumps({
                    'path': str(private / 'workspace/setup-marker.txt'), 'content': home.name})}}]}
            reason = 'tool_calls'
        else:
            assert (private / 'workspace/setup-marker.txt').read_text() == home.name
            message, reason = {'role': 'assistant', 'content': 'PRIVATE_SETUP_VERIFIED'}, 'stop'
        result = {'id': 'fixture-setup', 'object': 'chat.completion',
            'created': 1, 'model': body['model'], 'choices': [{'index': 0, 'message': message,
            'finish_reason': reason}], 'usage': {'prompt_tokens': 200, 'completion_tokens': 10, 'total_tokens': 210}}
        if body.get('stream'):
            for index, call in enumerate(message.get('tool_calls', [])):
                call['index'] = index
            result['object'] = 'chat.completion.chunk'
            result['choices'] = [{'index': 0, 'delta': message, 'finish_reason': reason}]
            return httpx.Response(200, headers={'Content-Type': 'text/event-stream'},
                content='data: ' + json.dumps(result) + '\n\ndata: [DONE]\n\n')
        return httpx.Response(200, json=result)

    def initialize(self, **kwargs):
        kwargs['http_client'] = httpx.Client(transport=httpx.MockTransport(response))
        original(self, **kwargs)
        clients.append(self)

    monkeypatch.setattr(openai.OpenAI, '__init__', initialize)
    for home, provider in ((a, 'boltzmann_models'), (b, 'boltzmann_models'),
                           (a, 'openrouter'), (a, 'boltzmann_models')):
        with profile_scope(home):
            before = {path: path.read_bytes() for path in (home / '.env', home / 'config.yaml',
                home / 'plugin-data/agent-plugin-boltzmann-07d90381/state.json')}
            parent = parent_proxy(home, provider)
            parent._cached_system_prompt = 'immutable owner prompt'
            cli = SimpleNamespace(agent=parent, _init_agent=lambda: True)
            item, private = specialist_private_setup.prepare_home(store.Specialist('installer', 'Set up a private tool'))
            with profile_scope(private):
                update_config(lambda c: c.update(agent={'api_max_retries': 1, 'auto_recovery_cycles': 0},
                    compression={'enabled': False}, auxiliary={'title': {'enabled': False}}))
            saved = store.save(item)
            active.update(home=home, private=private, key=('openrouter-' if provider == 'openrouter' else '') +
                'fixture-' + home.name, first_call=len(calls))
            messages = []
            ui = SimpleNamespace(ask=lambda question: 'Inspect a local fixture; do not install or execute it.',
                choose=lambda question, options: options[0], show=messages.append)
            previous_names = list(model_tools._last_resolved_tool_names)
            specialist_tool_setup.add_tool(cli, ui, private)
            assert any('PRIVATE_SETUP_VERIFIED' in line for line in messages)
            assert len(calls) == active['first_call'] + 2
            assert not (private / '.env').exists() and not (home / 'workspace/setup-marker.txt').exists()
            assert all(path.read_bytes() == content for path, content in before.items())
            assert store.load(saved.name) == saved and parent.api_key is None
            assert parent._cached_system_prompt == 'immutable owner prompt'
            assert parent.tools == [{'type': 'function', 'function': {'name': 'owner_tool'}}]
            assert model_tools._last_resolved_tool_names == previous_names
            assert get_home() == home and owner_home() == home
            with capability_scope(private):
                assert owner_home() == private and not auth.available()
            store.delete(saved.name, expected_revision=saved.revision)
    with profile_scope(b):
        with pytest.raises(PermissionError, match='active profile'):
            with private_setup_scope(private):
                pytest.fail('A sibling profile acquired setup ownership')
    with profile_scope(a):
        from plugins.boltzmann.host import PluginState
        from plugins.boltzmann.model_gateway import credentials
        PluginState('boltzmann').set('authorization', 'revoked')
        with private_setup_scope(private):
            with pytest.raises(PermissionError, match='not authorized'):
                credentials(strict=True)
        auth.authorize_saved_key()
    assert len(calls) == 8
    assert all(client.is_closed() for client in clients)


def test_private_setup_errors_are_visible_recoverable_and_do_not_authorize_drafts(science_home, monkeypatch, caplog):
    from science_layer.specialist_editor_state import SpecialistUI
    from science_layer.skill_add import Cancelled
    from agent.auxiliary_unavailable import ProviderNotConfiguredError
    import run_agent
    import model_tools

    authorize(science_home, 'fixture-owner')
    parent = parent_proxy(science_home)
    parent._cached_system_prompt = 'frozen prompt'
    saved = store.save(store.Specialist('installer', 'Install private helpers', instructions='Preserve this.'))
    saved_path = science_home / 'subagents/installer.json'
    before = saved_path.read_bytes()
    parent_files = {path: path.read_bytes() for path in (science_home / '.env', science_home / 'config.yaml')}
    closed = []

    for phase in ('construct', 'run', 'close', 'cancel'):
        def fail():
            raise RuntimeError('fixture failure containing fixture-owner-secret')

        class SetupAgent:
            session_id = 'private-setup-fixture'
            def __init__(self, **kwargs):
                assert get_home().parent == science_home / 'subagent-data'
                if phase == 'construct':
                    raise ProviderNotConfiguredError('Fixture credential resolution failure')
            def run_conversation(self, message):
                model_tools._last_resolved_tool_names = ['private-fixture']
                (get_home() / 'partial-setup.txt').write_text('Retain approved partial work.')
                if phase == 'cancel':
                    raise Cancelled()
                if phase == 'run':
                    fail()
                return {'final_response': 'Prepared private fixture', 'error': None}
            def close(self):
                closed.append((phase, get_home()))
                if phase == 'close':
                    fail()

        monkeypatch.setattr(run_agent, 'AIAgent', SetupAgent)
        replies = iter(['Add for this subagent only', 'Add tool (link or request)',
            'Inspect a local fixture.', 'Start private tool setup', 'Cancel'])
        messages, questions = [], []
        def clarify(batch):
            question = batch[0]; questions.append(question)
            answer = next(replies)
            return {'outcome': 'submitted', 'answers': {question['qid']: answer}}
        cli = SimpleNamespace(agent=parent, _init_agent=lambda: True,
            _app=SimpleNamespace(is_running=True), _clarify_callback=clarify,
            conversation_history=[{'role': 'user', 'content': 'Preserved conversation'}])
        ui = SpecialistUI(cli); ui.show = messages.append
        previous_names = list(model_tools._last_resolved_tool_names)
        assert dispatch(cli, '/Update_subagent installer', ui)
        assert any(('Private setup stopped:' if phase != 'cancel' else 'Subagent action cancelled.')
                   in message for message in messages)
        assert not any('Discover private additions' in question['question'] for question in questions)
        assert saved_path.read_bytes() == before and store.load('installer') == saved
        assert all(path.read_bytes() == content for path, content in parent_files.items())
        candidate, original = drafts(cli)['installer']
        assert original == saved and candidate.extension_id and not candidate.private_tools
        assert candidate.instructions == saved.instructions and candidate.tools == saved.tools
        assert get_home() == science_home and model_tools._last_resolved_tool_names == previous_names
        assert parent._cached_system_prompt == 'frozen prompt'
        assert parent.tools == [{'type': 'function', 'function': {'name': 'owner_tool'}}]
        assert cli.conversation_history == [{'role': 'user', 'content': 'Preserved conversation'}]
        assert 'fixture-owner-secret' not in '\n'.join(messages) + caplog.text
    assert [phase for phase, home in closed] == ['run', 'close', 'cancel']
