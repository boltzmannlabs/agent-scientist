"""Returning to main is fresh; named-profile histories and scopes survive a round trip."""
import json
from queue import Queue
from types import SimpleNamespace
from plugins.boltzmann import profiles, onboarding, auth
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope, read_config, update_config, PluginState, get_home
from science_layer.cli import ScientistCLI
from science_layer import views
from hermes_state import SessionDB


def test_reconnecting_boltzmann_clears_only_its_exclusion_with_real_registry_scope(science_home, monkeypatch):
    from hermes_cli.plugins import discover_plugins, get_plugin_manager
    from tools.registry import registry
    a=profiles.create('a'); b=profiles.create('b')
    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'verified'))
    for home in (a,b):
        with profile_scope(home):
            update_config(lambda c:c.update(agent={'disabled_toolsets':['boltzmann','terminal']},
                                           science={**c['science'],'modules':[]}))
            PluginState('boltzmann').set('unrelated', {'keep':str(home)})
    before=(b/'config.yaml').read_bytes()
    secret_before=(b/'.env').read_bytes()
    for home, allowed in ((a,True),(b,False),(a,True)):
        with profile_scope(home):
            if home==a: onboarding.login(token='fixture-profile-key')
            discover_plugins(force=True)
            cfg=read_config()
            if allowed:
                assert cfg['agent']['disabled_toolsets']==['terminal']
                assert cfg['science']['modules']==['*']
                schema=registry.get_schema('boltzmann_upload')
                assert schema
            else:
                assert cfg['agent']['disabled_toolsets']==['boltzmann','terminal']
            assert auth.available()==allowed
            assert PluginState('boltzmann').get('unrelated')=={'keep':str(home)}
    assert (b/'config.yaml').read_bytes()==before and (b/'.env').read_bytes()==secret_before


def test_main_starts_fresh_and_named_profiles_resume_retained_native_history(science_home):
    homes={'main':science_home,'a':profiles.create('a'),'b':profiles.create('b')}
    configs={name:(home/'config.yaml').read_bytes() for name,home in homes.items()}
    for name,home in homes.items():
        with profile_scope(home):
            db=SessionDB(db_path=home/'state.db')
            db.create_session(name+'-saved','cli')
            db.append_message(name+'-saved','user','original '+name)
            if name == 'b':
                db._write_sql("UPDATE sessions SET source='local', created_source='cli' WHERE id=?", ('b-saved',))
                db.create_session('web-newer', 'web')
                db.append_message('web-newer', 'user', 'web chat')
                db.create_session('side-newer', 'cli', model_config={'_side_from': 'b-saved'})
                db.append_message('side-newer', 'user', 'side chat')
            db.close()
            views.save_view('main',name+'-saved','draft '+name)
            if name == 'b':
                views.save_view('main', 'web-newer')
    cli=ScientistCLI.__new__(ScientistCLI)
    cli._sci_view='main';cli._sci_input=SimpleNamespace(text='unsent draft')
    cli._console_print=lambda text:None;cli._agent_running=False
    for source,target in (('main','a'),('a','b'),('b','a'),('a','main'),('main','main')):
        with profile_scope(homes[source]):
            cli.session_id=source+'-saved'
            assert cli._sci_activate(target) is False
            request=json.loads((homes[source]/'sci-next-view.json').read_text())
            assert request['home']==str(homes[target])
            assert request['session']==(None if target=='main' else target+'-saved')
            assert views.read()['drafts'][source+'-saved']=='unsent draft'
    with profile_scope(homes['a']):
        cli.session_id='a-saved'
        assert cli.process_command('/deactivate') is False
        assert json.loads((homes['a']/'sci-next-view.json').read_text())['session'] is None
        cli._agent_running=True
        assert cli._sci_activate('main') is True
    for name,home in homes.items():
        assert (home/'config.yaml').read_bytes()==configs[name]
        with profile_scope(home):
            db=SessionDB(db_path=home/'state.db',read_only=True)
            assert any(row['content']=='original '+name for row in db.get_messages(name+'-saved'))
            db.close()


def test_activate_uses_shared_profile_picker_and_resumes_selected_profile(science_home,monkeypatch):
    a=profiles.create('a');b=profiles.create('b')
    seen={}
    def choose(questions):
        [entry] = questions
        seen.update(entry)
        return {'outcome': 'submitted', 'answers': {entry['qid']: 'b'}}

    monkeypatch.setattr(views,'latest',lambda home:seen.update(home=home) or 'saved-b')
    cli=ScientistCLI.__new__(ScientistCLI)
    cli._app=SimpleNamespace(is_running=True)
    cli._clarify_callback=choose
    cli._console_print=lambda message:None;cli._agent_running=False;cli._side_controller=None
    cli._sci_leave_view=lambda home,kind,session=None:(seen.update(target=home,kind=kind,session=session) or False)
    with profile_scope(a):
        assert cli._sci_activate('') is False
        assert seen['question']=='Choose a profile'
        assert not seen['numbered_choices'] and not seen['allow_other']
        assert seen['_panel_agent_name'] == 'Sci Agent'
        assert 'a — currently active' in seen['choices']
        assert 'Cancel' in seen['choices'] and 'omics — set up coordinator' in seen['choices']
        assert seen['home']==b and seen['target']==b and seen['session']=='saved-b'


def test_activate_picker_cancel_keeps_current_profile(science_home):
    a=profiles.create('a')
    messages=[];switched=[]
    cli=ScientistCLI.__new__(ScientistCLI)
    cli._app=SimpleNamespace(is_running=True)
    cli._clarify_callback=lambda questions: {'outcome': 'cancelled'}
    cli._console_print=messages.append;cli._agent_running=False;cli._side_controller=None
    cli._pending_input=Queue()
    cli._sci_leave_view=lambda *args:switched.append(args)
    with profile_scope(a):
        assert cli._sci_activate('') is True
        assert 'Activation cancelled. Current profile unchanged.' in messages
        assert not switched and get_home()==a
        cli._pending_input.put('existing draft')
        assert cli._sci_activate('main') is True
        assert 'Queued messages' in messages[-1]
        assert cli._pending_input.get_nowait() == 'existing draft'

        def answer_when_input_arrives(questions):
            cli._pending_input.put('arrived at the picker')
            return {'outcome': 'submitted', 'answers': {questions[0]['qid']: 'main'}}

        cli._clarify_callback=answer_when_input_arrives
        assert cli._sci_activate('') is True
        assert 'Queued messages' in messages[-1]
        assert cli._pending_input.get_nowait() == 'arrived at the picker'
        assert not switched and get_home()==a


def test_failed_view_save_keeps_profile_and_never_publishes_transition(science_home, monkeypatch):
    cli = ScientistCLI.__new__(ScientistCLI)
    messages = []
    cli._console_print = messages.append
    cli._sci_view = 'main'
    cli.session_id = 'current-chat'
    cli._sci_input = SimpleNamespace(text='current draft')

    def fail(*args, **kwargs):
        raise OSError('storage unavailable')

    monkeypatch.setattr(views, 'save_view', fail)
    assert cli._sci_activate('main') is True
    assert 'Could not save the current conversation view' in messages[-1]
    assert cli.session_id == 'current-chat' and cli._sci_input.text == 'current draft'
    assert not (science_home / 'sci-next-view.json').exists()


def test_sticky_active_profile_cannot_hijack_launch_or_transition_path(science_home, monkeypatch):
    import os
    import subprocess
    import sys

    other = profiles.create('o')
    target = profiles.create('target_p')
    (science_home / 'active_profile').write_text('o\n', encoding='utf-8')
    tid = 'a' * 32

    monkeypatch.setenv('SCI_TRANSITION_HOME', str(science_home))
    with profile_scope(other):
        views.request(target, 'main', transition_id=tid)
    expected = science_home / f'sci-next-view-{tid}.json'
    assert expected.is_file()
    assert not (other / f'sci-next-view-{tid}.json').exists()
    assert json.loads(expected.read_text())['home'] == str(target)

    # Launch entry._main in a fresh interpreter so hermes_cli.main._apply_profile_override
    # runs against active_profile='o' without an explicit -p flag.
    import textwrap
    script = textwrap.dedent("""\
        import argparse, builtins, os
        from contextlib import nullcontext
        import science_layer.entry as entry
        import science_layer.background_chat_launch as bcl
        import science_layer.theme as theme
        import hermes_cli.skin_engine as se
        import hermes_cli.config as cfg
        import hermes_cli.cli_factory as cf

        se.init_skin_from_config = lambda *a, **k: None
        cfg.load_config_readonly = lambda *a, **k: {}
        theme.activate_product_default = lambda: None
        bcl.launch_interactive = lambda *a, **k: None
        cf.cli_factory = lambda *a, **k: nullcontext()
        args = argparse.Namespace(
            sci_view='main', sci_seed='', sci_transition_id='a' * 32,
            sci_background_worker=False, sci_no_daemon=False,
            sci_move_worker=None, sci_move_viewer=None, sci_login_result=None,
        )
        orig_import = __import__
        seen = {}

        def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
            mod = orig_import(name, globals, locals, fromlist, level)
            if name == 'hermes_cli.main':
                seen['home'] = os.environ.get('HERMES_HOME')
                mod.main = lambda: None
            return mod

        builtins.__import__ = fake_import
        entry._main(args, [])
        assert seen['home'] == os.environ['EXPECTED_HOME'], f"{seen['home']} != {os.environ['EXPECTED_HOME']}"
    """)
    env = dict(os.environ, HERMES_HOME=str(science_home), EXPECTED_HOME=str(science_home))
    env.pop('SCI_TRANSITION_HOME', None)
    subprocess.run([sys.executable, '-c', script], env=env, check=True)
