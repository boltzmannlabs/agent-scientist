"""The SCI account status box is themed, read-only and bound to its current profile."""
from io import StringIO
import json
import shutil

import requests
from rich.console import Console
from rich.panel import Panel


class Response:
    def __init__(self, payload, code=200): self.payload = payload; self.status_code = code
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def iter_content(self, **kwargs): yield json.dumps(self.payload).encode()


def test_status_uses_real_verification_and_original_theme_across_a_b_a(science_home, monkeypatch):
    from plugins.boltzmann import auth, profiles
    from plugins.boltzmann.host import profile_scope, save_secret, get_home, prototype_root, update_config, read_config
    from plugins.boltzmann.model_gateway import credentials
    from science_layer.cli import ScientistCLI
    from hermes_cli.skin_engine import get_active_skin, init_skin_from_config
    from rich.color import Color
    from hermes_state import SessionDB
    a = science_home
    (a / 'skins').mkdir()
    shutil.copy2(prototype_root() / 'distribution/distribution/branding/neon-theme.yaml', a / 'skins/neon-theme.yaml')
    update_config(lambda cfg: cfg.update(display={'skin': 'neon-theme'}))
    b = profiles.create('status-lab')
    (b / 'skins/legacy-status.yaml').write_text('name: legacy-status\ncolors: {banner_text: "#FFE3ED"}\n')
    with profile_scope(b):
        # A profile can have an authenticated connector and an empty module selection.
        update_config(lambda cfg: cfg.update(display={'skin': 'legacy-status'},
                                             platform_toolsets={'cli': ['hermes-cli', 'boltzmann']}))
    keys = {a: 'fixture-key-a', b: 'fixture-key-b'}
    for owner, key in keys.items():
        with profile_scope(owner):
            save_secret('BOLTZMANN_API_KEY', key)
            auth.authorize_saved_key()
            with SessionDB(owner / 'state.db') as db:
                db.create_session('preserved', 'cli', system_prompt='frozen-' + owner.name)
                db.append_message('preserved', 'user', content='Keep this conversation')
    before = {owner: {name: (owner / name).read_bytes() for name in ('config.yaml', '.env',
        'plugin-data/agent-plugin-boltzmann-07d90381/state.json')} for owner in keys}
    called = []
    def get(endpoint, **kwargs):
        owner = get_home()
        called.append(owner)
        assert kwargs['json'] == {'apiToken': keys[owner]}
        assert kwargs['timeout'] == 15 and kwargs['allow_redirects'] is False
        return Response({'success': True, 'email': owner.name + '[bold]@example.test',
            'credits': 8741.000000000045 if owner == a else 0, 'freezedCredits': 595})
    monkeypatch.setattr(requests, 'get', get)
    cache = object()
    cli = ScientistCLI.__new__(ScientistCLI)
    cli._cached_system_prompt = cache
    for owner in (a, b, a):
        with profile_scope(owner):
            init_skin_from_config(read_config())
            painted = []
            cli._console_print = painted.append
            assert cli.process_command('/boltzmann_status') is True
            assert len(painted) == 2 and isinstance(painted[-1], Panel)
            panel = painted[-1]
            body = panel.renderable
            skin = get_active_skin()
            assert panel.title.plain == 'Boltzmann status'
            assert panel.title.style == f"bold {skin.get_color('banner_title')}"
            assert panel.border_style == skin.get_color('banner_border')
            background = skin.get_color('terminal_elevated')
            assert panel.style.bgcolor == (Color.parse(background) if background else None)
            assert body.style == skin.get_color('banner_text')
            for span in body.spans:
                if body.plain[span.start:span.end].endswith(': '):
                    assert span.style == f"bold {skin.get_color('banner_title')}"
            assert 'Logged in — verified with Boltzmann.' in body.plain
            if owner == b:
                assert 'Scientific tools: restricted/not selected (no scientific modules)' in body.plain
                assert credentials(strict=True)['provider'] == 'boltzmann_models'
                blocked = profiles.capability_guard('boltzmann_submit', {'job_name': 'Binding_Site_Prediction'})
                assert blocked['action'] == 'block' and '/Update_profile' in blocked['message']
            else:
                assert 'no scientific modules' not in body.plain
            assert 'Profile: ' + ('main (default)' if owner == a else 'status-lab') in body.plain
            assert owner.name + '[bold]@example.test' in body.plain
            assert ('Available credits: 8,741.00' if owner == a else 'Available credits: 0.00') in body.plain
            assert 'Frozen credits: 595.00' in body.plain
            output = StringIO()
            Console(file=output, width=140, color_system=None).print(panel)
            assert output.getvalue().count('Boltzmann status') == 1
            assert '8741.000000000045' not in output.getvalue()
            assert not any(key in output.getvalue() for key in keys.values())
            assert {name: (owner / name).read_bytes() for name in before[owner]} == before[owner]
            with SessionDB(owner / 'state.db', read_only=True) as db:
                assert db.get_session('preserved')['system_prompt'] == 'frozen-' + owner.name
                assert db.get_messages('preserved')[0]['content'] == 'Keep this conversation'
    assert called == [a, b, a] and cli._cached_system_prompt is cache


def test_unconfirmed_and_changed_logins_never_show_an_old_account(science_home, monkeypatch):
    from plugins.boltzmann import auth
    from plugins.boltzmann.host import save_secret, PluginState
    from science_layer.cli import ScientistCLI
    from science_layer import boltzmann_status
    painted = []
    cli = ScientistCLI.__new__(ScientistCLI)
    cli._console_print = painted.append
    calls = []
    mode = 'not-configured'
    def get(*args, **kwargs):
        calls.append(mode)
        if mode == 'timeout': raise requests.exceptions.Timeout()
        if mode == 'changed': save_secret('BOLTZMANN_API_KEY', 'fixture-replacement')
        if mode == 'revoked': PluginState('boltzmann').set('authorization', '')
        if mode == 'missing-fields': return Response({'success': True})
        return Response({'success': mode in {'changed', 'revoked'}, 'email': 'old-account@example.test',
                         'credits': 999, 'freezedCredits': 20}, code=401 if mode == 'rejected' else 200)
    monkeypatch.setattr(requests, 'get', get)
    for mode in ('not-configured', 'not-authorized', 'rejected', 'timeout', 'changed', 'revoked', 'missing-fields'):
        if mode != 'not-configured': save_secret('BOLTZMANN_API_KEY', 'fixture-original')
        if mode not in {'not-configured', 'not-authorized'}: auth.authorize_saved_key()
        before = (science_home / '.env').read_bytes() if (science_home / '.env').exists() else None
        painted.clear()
        assert cli.process_command('/boltzmann_status') is True
        panel = painted[-1]
        assert isinstance(panel, Panel)
        text = panel.renderable.plain
        assert 'old-account@example.test' not in text
        if mode == 'missing-fields':
            assert text.count('Not provided by the service') == 3 and 'Logged in' in text
            continue
        assert 'Available credits:' not in text
        expected = ('Not logged in' if mode in {'not-configured', 'not-authorized'} else
                    'Login changed during verification' if mode in {'changed', 'revoked'} else 'Verification failed')
        assert expected in text
        if mode != 'changed':
            assert ((science_home / '.env').read_bytes() if (science_home / '.env').exists() else None) == before
    assert calls == ['rejected', 'timeout', 'changed', 'revoked', 'missing-fields']
    painted.clear()
    cli.process_command('/boltzmann_status extra')
    assert len(painted) == 1 and painted[0].plain.startswith('Usage:')
    monkeypatch.setattr(boltzmann_status, 'status_panel', lambda: (_ for _ in ()).throw(OSError('fixture read failure')))
    painted.clear()
    cli.process_command('/boltzmann_status')
    assert len(painted) == 2 and 'Could not read Boltzmann status' in painted[-1].plain
    assert 'fixture-original' not in str(painted)
