"""Boltzmann aliases keep profile-owned credentials and report incomplete setup honestly."""
from types import SimpleNamespace
import shutil

from rich.panel import Panel
from rich.color import Color


def test_reuse_and_masked_new_key_follow_a_b_a_without_switching_live_model(science_home, monkeypatch):
    from plugins.boltzmann import onboarding, auth, profiles
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import profile_scope, save_secret, read_config, update_config, get_home, prototype_root
    from hermes_cli import plugins
    from hermes_cli.skin_engine import init_skin_from_config, get_active_skin
    from science_layer.boltzmann_login import run
    a = science_home
    (a / 'skins').mkdir()
    shutil.copy2(prototype_root() / 'distribution/distribution/branding/neon-theme.yaml', a / 'skins/neon-theme.yaml')
    update_config(lambda cfg: cfg.update(display={'skin': 'neon-theme'}, model={'provider': 'custom', 'default': 'chosen-main'}))
    b = profiles.create('login-lab')
    for owner in (a, b):
        with profile_scope(owner):
            save_secret('OTHER_SERVICE_KEY', 'unrelated-' + owner.name)
    with profile_scope(a):
        save_secret('BOLTZMANN_API_KEY', 'fixture-existing-a')
        auth.authorize_saved_key()
    monkeypatch.setattr(plugins, 'discover_plugins', lambda **kwargs: None)
    monkeypatch.setattr(onboarding, 'finish_login', lambda result, **kwargs: 'Tools authorized. Start /new.')
    validated = []
    def verify(key):
        validated.append((get_home(), key))
        return AuthenticationResult(True, 'verified', 'scientist[bold]@example.test', 8741.000000000045, 0)
    monkeypatch.setattr(onboarding, 'authenticate_api_key', verify)
    messages = []; secrets = []; resets = []
    cache = object(); history = [{'role': 'user', 'content': 'keep my conversation'}]
    cli = SimpleNamespace(_console_print=messages.append, _agent_running=False,
        _app=SimpleNamespace(is_running=True), _cmd_new=resets.append,
        model='live-model', provider='live-provider', messages=history,
        enabled_toolsets=['file'], _cached_system_prompt=cache)
    class UI:
        def choose(self, question, choices):
            if 'When should' in question:
                assert isinstance(messages[-2], Panel), 'Publish the account before opening another modal.'
                assert 'Tools authorized.' in messages[-1].plain
                return 'Keep the current conversation'
            return 'Verify existing key'
        def secret(self, name, prompt):
            secrets.append((get_home(), name))
            assert name == 'BOLTZMANN_API_KEY' and 'https://app.boltzmann.co/home' in prompt
            return 'fixture-new-b'
    for owner in (a, b, a):
        with profile_scope(owner):
            init_skin_from_config(read_config())
            assert run(cli, ui=UI()) is True
            key = 'fixture-existing-a' if owner == a else 'fixture-new-b'
            assert auth.current_key() == key and auth.available()
            assert (owner / '.env').read_text().count('OTHER_SERVICE_KEY') == 1
            cfg = read_config()
            assert 'boltzmann' in cfg['platform_toolsets']['cli']
            if owner == a: assert cfg['model']['default'] == 'chosen-main'
            else: assert cfg['model']['provider'] == 'boltzmann_models'
            panel = messages[-2]; skin = get_active_skin()
            assert panel.title.plain == '✓ Boltzmann account'
            assert panel.border_style == skin.get_color('account_border', skin.get_color('ui_ok'))
            background = skin.get_color('account_bg')
            assert panel.style.bgcolor == (Color.parse(background) if background else None)
            assert panel.title.style == 'bold ' + skin.get_color('ui_ok')
            text = panel.renderable.plain
            assert 'scientist[bold]@example.test' in text and 'Available credits: 8,741.00' in text
            assert 'Frozen credits: 0.00' in text and 'Tools authorized.' not in text
            assert 'Tools authorized. Start /new.' in messages[-1].plain
    assert validated == [(a, 'fixture-existing-a'), (b, 'fixture-new-b'), (a, 'fixture-existing-a')]
    assert secrets == [(b, 'BOLTZMANN_API_KEY')] and not resets
    assert cli.model == 'live-model' and cli.provider == 'live-provider'
    assert cli.messages is history and cli._cached_system_prompt is cache and cli.enabled_toolsets == ['file']
    assert len(messages) == 6 and all(isinstance(message, Panel) for message in messages[::2])
    assert 'fixture-existing-a' not in str(messages) and 'fixture-new-b' not in str(messages)


def test_managed_cancellation_and_partial_publication_never_claim_false_success(science_home, monkeypatch):
    from hermes_cli import config, plugins, secret_prompt
    from plugins.boltzmann import onboarding, auth
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import save_secret, read_config, PluginState
    from science_layer import boltzmann_login
    from science_layer.skill_add import Cancelled
    messages = []; resets = []
    cli = SimpleNamespace(_console_print=messages.append, _agent_running=False,
        _app=SimpleNamespace(is_running=True), _cmd_new=resets.append)
    def forbidden(*args, **kwargs): raise AssertionError('Managed login must stop before capture, reads or authentication.')
    before = {path: path.read_bytes() for path in science_home.rglob('*') if path.is_file()}
    with monkeypatch.context() as managed:
        managed.setattr(config, 'is_managed', lambda: True)
        managed.setattr(boltzmann_login, '_saved_state', forbidden)
        managed.setattr(onboarding, 'authenticate_api_key', forbidden)
        managed.setattr(secret_prompt, 'masked_secret_prompt', forbidden)
        managed.setattr(auth, 'current_key', forbidden)
        assert boltzmann_login.run(cli, ui=SimpleNamespace(choose=forbidden, secret=forbidden)) is True
        assert not onboarding.verify_and_save().authenticated
        result, message = onboarding.connect(token='must-not-be-read')
        assert not result.authenticated and message == onboarding.MANAGED_MESSAGE
    assert {path: path.read_bytes() for path in science_home.rglob('*') if path.is_file()} == before
    save_secret('BOLTZMANN_API_KEY', 'fixture-original')
    save_secret('OTHER_SERVICE_KEY', 'fixture-preserved')
    auth.authorize_saved_key()
    baseline = {name: (science_home / name).read_bytes() for name in ('config.yaml', '.env',
        'plugin-data/agent-plugin-boltzmann-07d90381/state.json')}
    class UI:
        def choose(self, question, choices):
            if 'When should' in question: raise KeyboardInterrupt()
            return 'Verify existing key'
        def secret(self, *args): return 'fixture-replacement'
    for exception in (Cancelled, KeyboardInterrupt, EOFError):
        class CancelUI(UI):
            def choose(self, *args): raise exception()
        messages.clear()
        assert boltzmann_login.run(cli, ui=CancelUI()) is True
        assert 'unchanged' in messages[-1]
        assert {name: (science_home / name).read_bytes() for name in baseline} == baseline
    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'verified'))
    monkeypatch.setattr(onboarding, 'finish_login', lambda result, **kwargs: 'Tools authorized.')
    original_enable = onboarding.enable_toolset
    def fail_enable(): raise PermissionError('fixture-replacement must never reach output')
    monkeypatch.setattr(onboarding, 'enable_toolset', fail_enable)
    messages.clear()
    assert boltzmann_login.run(cli, '--replace --now', ui=UI()) is True
    assert auth.current_key() == 'fixture-replacement' and not auth.available()
    assert 'partially updated' in messages[-1] and 'unchanged' not in messages[-1]
    assert not resets and 'fixture-replacement' not in str(messages)
    assert (science_home / 'config.yaml').read_bytes() == baseline['config.yaml']
    assert (science_home / 'plugin-data/agent-plugin-boltzmann-07d90381/state.json').read_bytes() == baseline['plugin-data/agent-plugin-boltzmann-07d90381/state.json']
    monkeypatch.setattr(onboarding, 'enable_toolset', original_enable)
    def fail_discovery(**kwargs): raise TypeError('fixture-replacement must never reach output')
    monkeypatch.setattr(plugins, 'discover_plugins', fail_discovery)
    messages.clear()
    assert boltzmann_login.run(cli, '--replace --now', ui=UI()) is True
    assert auth.available() and 'locally authorized' in messages[-1] and 'TypeError' in messages[-1]
    assert not resets and 'fixture-replacement' not in str(messages)
    monkeypatch.setattr(plugins, 'discover_plugins', lambda **kwargs: None)
    messages.clear()
    before_optional = (science_home / '.env').read_bytes()
    assert boltzmann_login.run(cli, ui=UI()) is True
    assert len(messages) == 2 and isinstance(messages[0], Panel) and not resets
    assert messages[1].plain == 'Tools authorized.'
    assert auth.available() and (science_home / '.env').read_bytes() == before_optional
    assert 'OTHER_SERVICE_KEY' in (science_home / '.env').read_text()
