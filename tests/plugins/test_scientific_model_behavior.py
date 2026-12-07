"""First-login defaults and gateway wire normalization preserve profile/session state."""
from copy import deepcopy
import json

import httpx
import pytest

from plugins.boltzmann import auth, onboarding
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope, read_config, update_config


def test_first_connection_default_is_scoped_and_relogin_keeps_later_choice(science_home, monkeypatch):
    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'verified'))
    monkeypatch.setattr(auth, 'validate_api_key', lambda key: True)
    homes = {name: science_home / name for name in ('a', 'b')}
    for home in homes.values():
        home.mkdir()
        with profile_scope(home):
            update_config(lambda c: c.update(model={'provider': 'custom', 'default': 'fixture'},
                                             terminal={'backend': 'docker', 'image': 'fixture'}))
    untouched = (homes['b'] / 'config.yaml').read_bytes()
    with profile_scope(homes['a']):
        result, message = onboarding.connect(token='fixture-a')
        assert result.authenticated and 'New-conversation default: boltzmann_models / inkling.' in message
        config = read_config()
        assert config['model']['provider'] == 'boltzmann_models'
        assert config['model']['default'] == 'inkling'
        # Inkling's route has no reasoning control, so none is chosen for the profile.
        assert 'reasoning_effort' not in config.get('agent', {})
        assert config['terminal'] == {'backend': 'docker', 'image': 'fixture'}
        assert 'api_key' not in config['model'] and 'context_length' not in config['model']
        from plugins.boltzmann import nodeapi_helpers
        from plugins.boltzmann.model_gateway import account_usage
        monkeypatch.setattr(nodeapi_helpers, 'authenticate_api_key',
            lambda key: AuthenticationResult(True, 'verified', 'fixture@example.test', 100.75, 2))
        assert 'Available credits: 100.75' in account_usage().details
        update_config(lambda c: (c['model'].update(default='glm'), c.setdefault('agent', {}).update(reasoning_effort='high')))
        before = (homes['a'] / 'config.yaml').read_bytes()
        onboarding.connect(token='fixture-a')
        assert (homes['a'] / 'config.yaml').read_bytes() == before
    with profile_scope(homes['b']):
        assert not auth.available() and read_config()['model']['default'] == 'fixture'
    with profile_scope(homes['a']):
        assert read_config()['model']['default'] == 'glm'
    assert (homes['b'] / 'config.yaml').read_bytes() == untouched


def test_wire_normalization_effort_and_limits_do_not_rewrite_saved_messages(science_home, monkeypatch):
    from plugins.boltzmann.model_client import BoltzmannClient
    from providers import get_provider_profile
    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'verified'))
    monkeypatch.setattr(auth, 'validate_api_key', lambda key: True)
    onboarding.login(token='fixture')
    messages = [{'role': 'system', 'content': 'frozen system'},
                {'role': 'system', 'content': [{'type': 'text', 'text': 'side instructions'}]},
                {'role': 'user', 'content': 'hello'}]
    original = deepcopy(messages)
    seen = []

    def respond(request):
        from plugins.boltzmann.model_endpoints import PUBLIC_BASE_URL
        assert str(request.url) == PUBLIC_BASE_URL + '/chat/completions'
        body = json.loads(request.content)
        seen.append(body)
        return httpx.Response(200, json={'id': 'fixture', 'object': 'chat.completion', 'created': 1,
            'model': body['model'], 'choices': [{'index': 0, 'message': {'role': 'assistant',
            'content': 'done'}, 'finish_reason': 'stop'}]})

    from plugins.boltzmann.model_endpoints import LEGACY_BASE_URL
    client = BoltzmannClient(base_url=LEGACY_BASE_URL, http_client=httpx.Client(transport=httpx.MockTransport(respond)))
    for model in ('discoveryrsi', 'qwen', 'codex'):
        client.chat.completions.create(model=model, messages=messages, reasoning_effort='ultra', max_tokens=512)
        body = seen[-1]
        assert [row['role'] for row in body['messages']] == ['system', 'user']
        assert body['messages'][0]['content'][0]['text'] == 'frozen system'
        assert body['messages'][0]['content'][-1]['text'] == 'side instructions'
        if model == 'discoveryrsi': assert body['reasoning_effort'] == 'high'
        else: assert 'reasoning_effort' not in body
        assert ('max_tokens' in body) == (model != 'codex')
    assert messages == original
    assert client._sdk.timeout.read is None
    provider = get_provider_profile('boltzmann_models')
    assert provider.supported_reasoning_efforts('discoveryrsi') == ('low', 'medium', 'high')
    assert not provider.supported_reasoning_efforts('qwen')
    assert not provider.supported_reasoning_efforts('inkling')
    with pytest.raises(ValueError, match='effort'):
        client.chat.completions.create(model='discoveryrsi', messages=[], reasoning_effort='invented')
    assert len(seen) == 3
    client.close()
