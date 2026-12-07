"""32K native execution, bounded summaries and protected-input refusal in fresh profiles."""
import json

import httpx
import pytest

from plugins.boltzmann import auth, model_client, model_context, onboarding
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope, update_config


@pytest.fixture
def model_wire(monkeypatch):
    from agent import model_metadata
    requests = []
    windows = {'qwen': 32768, 'glm': 131072}
    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'verified'))
    monkeypatch.setattr(auth, 'validate_api_key', lambda key: True)
    monkeypatch.setattr(model_metadata, 'fetch_endpoint_model_metadata', lambda *a, **k:
                        {name: {'context_length': size, 'max_completion_tokens': 2048} for name, size in windows.items()})

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        return httpx.Response(200, json={'id': 'fixture-small', 'object': 'chat.completion', 'created': 1,
            'model': body['model'], 'choices': [{'index': 0, 'message': {'role': 'assistant',
            'content': '## Goal\nContinue the task.\n## Progress\nJob fixture-123 remains pending.'},
            'finish_reason': 'stop'}], 'usage': {'prompt_tokens': 100, 'completion_tokens': 30, 'total_tokens': 130}})

    original = model_client.BoltzmannClient.__init__

    def initialize(self, **kwargs):
        kwargs['http_client'] = httpx.Client(transport=httpx.MockTransport(respond))
        original(self, **kwargs)

    monkeypatch.setattr(model_client.BoltzmannClient, '__init__', initialize)
    return requests


def build_agent():
    from run_agent import AIAgent
    from plugins.boltzmann.model_gateway import endpoint
    update_config(lambda c: c.update(
        model={'provider': 'boltzmann_models', 'default': 'qwen'},
        agent={'max_tokens': 2048}, memory={'enabled': False},
        auxiliary={'title': {'enabled': False}, 'compression': {
            'provider': 'boltzmann_models', 'model': 'qwen', 'context_length': 32768}},
        compression={'enabled': True, 'tail_mode': 'legacy', 'protect_first_n': 0, 'protect_last_n': 2}))
    onboarding.login(token='fixture-small-key')
    agent = AIAgent(model='qwen', provider='boltzmann_models', api_key='fixture-small-key',
        base_url=endpoint(), enabled_toolsets=[], quiet_mode=True, skip_context_files=True,
        skip_memory=True, skip_background_review=True, max_iterations=2, max_tokens=2048)
    agent._disable_streaming = True
    return agent


@pytest.mark.parametrize('summary_parent', ['qwen', 'glm'])
def test_small_route_switch_and_summary_preserve_identifiers_across_profiles(science_home, model_wire, summary_parent):
    from agent.conversation_compression_manual import compress_now, parse_compress_args
    from agent.model_metadata import estimate_request_tokens_rough
    from plugins.boltzmann.model_gateway import endpoint
    for name in ('a', 'b', 'a'):
        home = science_home / name
        home.mkdir(exist_ok=True)
        with profile_scope(home):
            agent = build_agent()
            try:
                assert agent.context_compressor.context_length == 32768
                assert 0 < agent.context_compressor.threshold_tokens < 32768 - agent.max_tokens
                assert agent.run_conversation('Hello', system_message='Keep identifiers.')['completed']
                for model, window in (('glm', 131072), ('qwen', 32768)):
                    agent.switch_model(model, 'boltzmann_models', api_key='fixture-small-key',
                                       base_url=endpoint(), api_mode='chat_completions')
                    assert agent.context_compressor.context_length == window
                agent.switch_model(summary_parent, 'boltzmann_models', api_key='fixture-small-key',
                                   base_url=endpoint(), api_mode='chat_completions')
                history = []
                for index in range(64):
                    history.extend([{'role': 'user', 'content': f'Review {index}: ' + 'value ' * 100},
                                    {'role': 'assistant', 'content': 'job fixture-123 pending; ' + 'evidence ' * 400}])
                before = len(model_wire)
                result = compress_now(agent, history, parse_compress_args(''), system_message='Keep pending job IDs.')
                assert result.removed > 0
                assert len(model_wire) > before
                for request in model_wire[before:]:
                    assert request['model'] == 'qwen'
                    assert estimate_request_tokens_rough(request['messages'], tools=request.get('tools')) < 32768 * .75
                assert 'fixture-123' in json.dumps(result.after_messages)
            finally:
                agent.close()


def test_over_budget_turn_compacts_without_waiting_for_fresh_usage(science_home, model_wire):
    from agent.model_metadata import estimate_request_tokens_rough
    from plugins.boltzmann.model_gateway import endpoint

    with profile_scope(science_home):
        agent = build_agent()
        try:
            agent.switch_model('glm', 'boltzmann_models', api_key='fixture-small-key',
                               base_url=endpoint(), api_mode='chat_completions')
            compressor = agent.context_compressor
            budget = compressor.context_length - compressor.max_tokens
            history = []
            for index in range(64):
                history.extend([{'role': 'user', 'content': f'Review batch {index}.'},
                                {'role': 'assistant', 'content': 'measurement confirmed ' * 500}])
            assert estimate_request_tokens_rough(history) > budget
            compressor.awaiting_real_usage_after_compression = True

            result = agent.run_conversation('Continue the review.', conversation_history=history)

            assert result['completed']
            summary, reply = model_wire
            assert summary['model'] == 'qwen' and reply['model'] == 'glm'
            assert estimate_request_tokens_rough(reply['messages'], tools=reply.get('tools')) <= budget
        finally:
            agent.close()


@pytest.mark.parametrize('model', ['qwen', 'glm'])
def test_oversized_protected_input_is_not_sent_even_with_compression_disabled(science_home, model_wire, model):
    from plugins.boltzmann.model_gateway import endpoint

    for enabled in (True, False):
        home = science_home / ('enabled' if enabled else 'disabled')
        home.mkdir()
        with profile_scope(home):
            agent = build_agent()
            try:
                if model != 'qwen':
                    agent.switch_model(model, 'boltzmann_models', api_key='fixture-small-key',
                                       base_url=endpoint(), api_mode='chat_completions')
                    assert agent.model == model
                agent.compression_enabled = enabled
                before = len(model_wire)
                result = agent.run_conversation('uncompressible ' * 40000, system_message='Keep user input intact.')
                assert not result['completed']
                assert len(model_wire) == before, 'Oversized protected input reached the model.'
            finally:
                agent.close()
