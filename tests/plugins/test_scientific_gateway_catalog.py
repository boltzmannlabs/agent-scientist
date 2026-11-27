"""Public-route migration and native account-scoped model discovery use fresh homes."""
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import socket
import threading

import httpx
import pytest

from plugins.boltzmann import auth
from plugins.boltzmann.host import PluginState, profile_scope, read_config, save_secret, update_config
from hermes_cli.urllib_security import open_credentialed_url as native_catalog_open

native_connect = socket.create_connection


def test_retired_endpoint_migration_preserves_custom_routes_and_profile_state(science_home):
    from plugins.boltzmann.model_endpoints import LEGACY_BASE_URL, PUBLIC_BASE_URL, migrate_saved_endpoints
    from plugins.boltzmann.model_gateway import endpoint

    homes = {name: science_home / name for name in ('a', 'b')}
    for name, home in homes.items():
        home.mkdir()
        with profile_scope(home):
            save_secret('BOLTZMANN_API_KEY', 'fixture-' + name)
            auth.authorize_saved_key()
            PluginState('boltzmann').set('unrelated', {'keep': name})
    with profile_scope(homes['a']):
        update_config(lambda c: c.update(
            model={'provider': 'boltzmann_models', 'default': 'glm', 'base_url': LEGACY_BASE_URL + '/'},
            providers={'boltzmann-models': {'base_url': LEGACY_BASE_URL}},
            auxiliary={'compression': {'provider': 'boltzmann_models', 'base_url': LEGACY_BASE_URL},
                       'title': {'provider': 'custom', 'base_url': LEGACY_BASE_URL}},
            terminal={'backend': 'docker', 'image': 'fixture-image'}))
        original = deepcopy(read_config())
        secrets = (homes['a'] / '.env').read_bytes()
        state = PluginState('boltzmann').path.read_bytes()
        assert set(migrate_saved_endpoints()) == {
            'model.base_url', 'providers.boltzmann-models.base_url', 'auxiliary.compression.base_url'}
        expected = deepcopy(original)
        expected['model']['base_url'] = PUBLIC_BASE_URL
        expected['providers']['boltzmann-models']['base_url'] = PUBLIC_BASE_URL
        expected['auxiliary']['compression']['base_url'] = PUBLIC_BASE_URL
        assert read_config() == expected and endpoint() == PUBLIC_BASE_URL
        saved = (homes['a'] / 'config.yaml').read_bytes()
        assert migrate_saved_endpoints() == []
        assert (homes['a'] / 'config.yaml').read_bytes() == saved
        assert (homes['a'] / '.env').read_bytes() == secrets
        assert PluginState('boltzmann').path.read_bytes() == state
    with profile_scope(homes['b']):
        update_config(lambda c: c.update(
            model={'provider': 'boltzmann_models', 'base_url': LEGACY_BASE_URL},
            providers={'boltzmann_models': {'base_url': 'https://custom.example.test/v1/'}}))
        assert endpoint() == 'https://custom.example.test/v1'
        migrate_saved_endpoints()
        assert endpoint() == 'https://custom.example.test/v1'
    with profile_scope(homes['a']):
        assert endpoint() == PUBLIC_BASE_URL


def test_native_catalog_and_client_use_only_authorized_owner_models(science_home, monkeypatch):
    from hermes_cli import urllib_security
    from providers import get_provider_profile
    from plugins.boltzmann.model_gateway import catalog_models
    from plugins.boltzmann.model_client import BoltzmannClient

    seen = []
    catalogs = {'fixture-a': ['qwen', 'fixture-new-model'], 'fixture-b': ['glm']}

    class Server(BaseHTTPRequestHandler):
        def log_message(self, *args): pass

        def do_GET(self):
            key = self.headers.get('Authorization', '').removeprefix('Bearer ')
            seen.append((self.path, key))
            raw = json.dumps({'data': [{'id': name} for name in catalogs.get(key, [])]}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Server)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_port}/v1'

    def connect(address, *args, **kwargs):
        assert address[0] == '127.0.0.1', 'Only the controlled catalog server is permitted.'
        return native_connect(address, *args, **kwargs)

    monkeypatch.setattr(socket, 'create_connection', connect)
    monkeypatch.setattr(urllib_security, 'open_credentialed_url', native_catalog_open)
    monkeypatch.setattr(auth, 'validate_api_key', lambda key: key in catalogs)
    homes = {name: science_home / name for name in ('a', 'b', 'locked')}
    try:
        for name, home in homes.items():
            home.mkdir()
            with profile_scope(home):
                update_config(lambda c: c.update(providers={'boltzmann_models': {'base_url': base}}))
                if name != 'locked':
                    save_secret('BOLTZMANN_API_KEY', 'fixture-' + name)
                    auth.authorize_saved_key()
        profile = get_provider_profile('boltzmann_models')
        for name in ('a', 'b', 'a'):
            with profile_scope(homes[name]):
                assert catalog_models(force_refresh=True) == catalogs['fixture-' + name]
                assert profile.fetch_models(base_url=base) == catalogs['fixture-' + name]
        with profile_scope(homes['locked']):
            before = len(seen)
            assert catalog_models(force_refresh=True) == []
            assert len(seen) == before
        with profile_scope(homes['a']):
            requests = []

            def response(request):
                body = json.loads(request.content)
                requests.append(body)
                return httpx.Response(200, json={'id': 'fixture', 'object': 'chat.completion', 'created': 1,
                    'model': body['model'], 'choices': [{'index': 0, 'message': {'role': 'assistant',
                    'content': 'verified'}, 'finish_reason': 'stop'}]})

            client = BoltzmannClient(http_client=httpx.Client(transport=httpx.MockTransport(response)))
            assert client.chat.completions.create(model='fixture-new-model', messages=[]).choices[0].message.content == 'verified'
            with pytest.raises(ValueError, match='unavailable'):
                client.chat.completions.create(model='glm', messages=[])
            catalogs['fixture-a'] = []
            assert catalog_models(force_refresh=True) == []
            with pytest.raises(ValueError, match='unavailable'):
                client.chat.completions.create(model='fixture-new-model', messages=[])
            assert len(requests) == 1
            client.close()
        assert all(path == '/v1/models' and key in catalogs for path, key in seen)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_locked_boltzmann_setup_cancel_keeps_model_and_env(science_home, monkeypatch, capsys):
    from hermes_cli import main, secret_prompt
    from plugins.boltzmann import onboarding

    update_config(lambda config: config.update(model={'provider': 'openai-codex', 'default': 'gpt-6.1-sol'}))
    save_secret('OPENAI_BASE_URL', 'https://retained.example.test/v1')
    model = read_config()['model'].copy()
    env = (science_home / '.env').read_bytes()

    def cancel(prompt):
        assert 'Boltzmann API key' in prompt
        raise EOFError

    def unexpected_verification(key):
        pytest.fail('A cancelled sign-in must not call the authentication service.')

    monkeypatch.setattr(main, '_pick_provider', lambda *args: 'boltzmann_models')
    monkeypatch.setattr(secret_prompt, 'masked_secret_prompt', cancel)
    monkeypatch.setattr(onboarding, 'authenticate_api_key', unexpected_verification)
    main.select_provider_and_model()

    assert 'Boltzmann sign-in cancelled.' in capsys.readouterr().out
    assert read_config()['model'] == model
    assert (science_home / '.env').read_bytes() == env
    assert not auth.available()


def test_locked_boltzmann_setup_verifies_key_before_selecting_model(science_home, monkeypatch):
    from hermes_cli import model_setup_flows_common, secret_prompt
    from plugins.boltzmann import gateway_activation, model_gateway, onboarding
    from plugins.boltzmann.authentication import AuthenticationResult

    verified = []

    def authenticate(key):
        verified.append(key)
        return AuthenticationResult(True, 'Verified')

    def pick(models, *_args, **_kwargs):
        assert auth.available()
        assert 'glm' in models
        return 'glm'

    monkeypatch.setattr(secret_prompt, 'masked_secret_prompt', lambda prompt: 'fixture-setup-key')
    monkeypatch.setattr(onboarding, 'authenticate_api_key', authenticate)
    monkeypatch.setattr(gateway_activation, 'refresh_workflow', lambda: '')
    monkeypatch.setattr(model_setup_flows_common, '_pick_model_or_prompt', pick)

    assert model_gateway.setup_model('gpt-6.1-sol') is True
    assert verified == ['fixture-setup-key']
    assert read_config()['model']['provider'] == 'boltzmann_models'
    assert read_config()['model']['default'] == 'glm'
