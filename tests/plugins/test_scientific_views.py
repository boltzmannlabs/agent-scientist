"""View transitions persist ownership/drafts and refuse busy profile switches."""
from pathlib import Path
from types import SimpleNamespace
from science_layer.cli import ScientistCLI
from science_layer import views
from plugins.boltzmann.host import profile_scope


def test_profile_transition_preserves_departing_view_and_targets_native_profile(science_home,monkeypatch):
    from plugins.boltzmann import profiles
    target=science_home/'profiles/b';target.mkdir(parents=True)
    monkeypatch.setattr(profiles,'list_profiles',lambda:[{'name':'main','path':str(science_home),'active':True},
        {'name':'b','path':str(target),'active':False}])
    with profile_scope(target):
        from hermes_state import SessionDB
        db=SessionDB(db_path=target/'state.db');db.create_session('b-existing','cli');db.close()
        views.save_view('main','b-existing','draft B')
    cli=ScientistCLI.__new__(ScientistCLI)
    cli._sci_view='main';cli.session_id='a-existing';cli._sci_input=SimpleNamespace(text='draft A')
    exits=[];cli._app=SimpleNamespace(exit=lambda:exits.append(True));cli._agent_running=True
    messages=[];cli._console_print=messages.append
    assert cli._sci_activate('b') is True and not exits
    cli._agent_running=False
    assert cli._sci_activate('b') is False and not exits
    assert views.read()['drafts']['a-existing']=='draft A'
    import json
    request=json.loads((science_home/'sci-next-view.json').read_text())
    assert request['home']==str(target) and request['session']=='b-existing'
    assert cli._detach_on_exit is True


def test_side_view_excluded_from_resume_and_hotkeys_registered(science_home):
    views.save_view('main','main-session','main draft')
    views.save_view('side','side-session','side draft')
    assert views.human_sessions([{'id':'main-session'},{'id':'side-session'}])==[{'id':'main-session'}]
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.widgets import TextArea
    cli=ScientistCLI.__new__(ScientistCLI);cli._sci_view='main';cli._sci_seed=''
    kb=KeyBindings();cli._register_extra_tui_keybindings(kb,input_area=TextArea())
    assert kb.get_bindings_for_keys(('c-_',)) and kb.get_bindings_for_keys(('f6',))
    assert views.read()['drafts']['main-session']=='main draft'


def test_wizard_sections_select_all_and_cancel_without_saving(science_home):
    from science_layer.wizards import Wizard,Cancelled
    replies=iter(['Select all','[selected] alpha — a','Done','Clear selection','Done'])
    cli=SimpleNamespace(_clarify_callback=lambda questions:{'answers':{'sci_setup':next(replies)},'outcome':'submitted'},_console_print=lambda text:None)
    ui=Wizard(cli)
    assert ui.many('Skills',{'alpha':'a','beta':'b'})==['beta']
    assert ui.many('Tools',{'terminal':'run'},['terminal'])==[]
    cli._clarify_callback=lambda questions:{'outcome':'cancelled','answers':{}}
    import pytest
    with pytest.raises(Cancelled):ui.ask('Name?')


def test_large_profile_picker_keeps_controls_visible_and_hidden_selections(science_home):
    from science_layer.wizards import Wizard
    options={f'skill-{index:03}':f'Protocol {index}' for index in range(120)}
    actions=iter(['Select all','Search','skill-077','[selected] skill-077 — Protocol 77','Done'])
    panels=[]
    def respond(questions):
        question=questions[0];panels.append(question)
        assert len(question['choices'])<=12,'The question and controls must fit without rendering the entire catalog.'
        return {'answers':{'sci_setup':next(actions)},'outcome':'submitted'}
    ui=Wizard(SimpleNamespace(_clarify_callback=respond,_console_print=lambda text:None))
    assert set(ui.many('Scientific skills',options))==set(options)-{'skill-077'}
    assert all('Select matching' not in panel['choices'] for panel in panels)
    assert any('page ' in panel['question'] for panel in panels)


def test_profile_editor_does_not_preselect_disabled_services_or_infrastructure_plugin(science_home,monkeypatch):
    from science_layer.service_wizard import selections
    from plugins.boltzmann import services
    options={'mcp:off':{'kind':'mcp','name':'off'},'mcp:on':{'kind':'mcp','name':'on'},
             'plugin:boltzmann':{'kind':'plugin','name':'boltzmann'}}
    monkeypatch.setattr(services,'catalog',lambda:options)
    chosen=[]
    def many(title,subset,selected):
        chosen.append(set(selected));return []
    ui=SimpleNamespace(many=many)
    cfg={'mcp_servers':{'off':{'enabled':False},'on':{'enabled':True}},
         'plugins':{'enabled':['boltzmann']},'science':{'services':[],'modules':[]}}
    assert selections(ui,cfg)==[] and chosen==[{'mcp:on'},set()]


def test_profile_wizard_rejects_invalid_targets_before_requesting_selections(science_home):
    from science_layer.wizards import profile_wizard
    messages=[]
    def unexpected(questions):raise AssertionError('Invalid targets must be rejected before the selection flow.')
    cli=SimpleNamespace(_clarify_callback=unexpected,_console_print=messages.append)
    assert profile_wizard(cli,'nonexistent-profile',update=True) is True
    assert 'does not exist' in messages[-1]
    assert profile_wizard(cli,'../../foreign',update=False) is True
    assert 'Setup stopped' in messages[-1]


def test_optional_wizard_input_accepts_native_skipped_answer_but_never_cancellation(science_home):
    import pytest
    from science_layer.wizards import Wizard,Cancelled
    from science_layer.specialist_editor_state import SpecialistUI
    outcome={'answers':{'sci_setup':None,'specialist':None},'outcome':'submitted'}
    cli=SimpleNamespace(_app=SimpleNamespace(is_running=True),_clarify_callback=lambda questions:outcome,
                        _console_print=lambda text:None)
    for editor in (Wizard(cli),SpecialistUI(cli)):
        assert editor.ask('Optional reference; blank skips',allow_blank=True)==''
        outcome['outcome']='cancelled'
        with pytest.raises(Cancelled):editor.ask('Optional reference',allow_blank=True)
        outcome['outcome']='submitted'


def test_creation_activation_distinguishes_native_main_name_from_root_alias(science_home,monkeypatch):
    from science_layer import wizards,service_wizard
    monkeypatch.setattr(wizards.Wizard,'many',lambda *args:[])
    def selections(ui,*args,**kwargs):ui.reviewed_services=[];return []
    monkeypatch.setattr(service_wizard,'selections',selections)
    activated=[]
    cli=SimpleNamespace(_clarify_callback=lambda questions:{'answers':{'sci_setup':questions[0]['choices'][0]},'outcome':'submitted'},
                        _console_print=lambda text:None,_sci_activate=lambda name:activated.append(name) or False)
    assert wizards.profile_wizard(cli,'main') is False
    assert activated==['profile:main']
    assert (science_home/'profiles/main/config.yaml').is_file()


def test_side_child_controls_dispatch_on_the_side_session_without_enabling_authoring(science_home):
    from prompt_toolkit.buffer import Buffer
    cli=ScientistCLI.__new__(ScientistCLI)
    cli._side_surface=True;cli._attached_images=[]
    messages=[];commands=[];invalidations=[]
    cli._side_owner=SimpleNamespace(_side_controller=SimpleNamespace(emit=messages.append))
    cli.session_id='side-owned-session'
    cli.process_command=lambda text:commands.append((cli.session_id,text))
    buffer=Buffer();buffer.text='/subagent stop live-child'
    event=SimpleNamespace(app=SimpleNamespace(current_buffer=buffer,invalidate=lambda:invalidations.append(True)))
    cli._tui_submit_buffer(event,buffer)
    assert commands==[('side-owned-session','/subagent stop live-child')]
    assert buffer.text=='' and invalidations
    buffer.text='/Create_profile private-work'
    cli._tui_submit_buffer(event,buffer)
    assert len(commands)==1 and 'Switch to main' in messages[-1]


def test_login_panel_distinguishes_rejection_and_cancellation_without_saving(science_home,monkeypatch):
    from plugins.boltzmann import onboarding
    from plugins.boltzmann.authentication import AuthenticationResult
    from science_layer.wizards import Wizard,Cancelled
    cli=ScientistCLI.__new__(ScientistCLI)
    messages=[];cli._console_print=messages.append
    monkeypatch.setattr(Wizard,'secret',lambda *args:'fixture-rejected')
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(False,'Invalid key; nothing saved.'))
    assert cli._sci_login('') is True
    assert messages[-1].border_style=='red' and messages[-1].title=='Boltzmann login failed'
    assert 'Invalid key' in messages[-1].renderable and not (science_home/'.env').exists()
    def cancel(*args):raise Cancelled()
    monkeypatch.setattr(Wizard,'secret',cancel)
    assert cli._sci_login('') is True and 'cancelled' in messages[-1]
    assert not (science_home/'.env').exists()


def test_side_turn_consumes_its_pending_image_once_without_changing_main_attachments(science_home):
    from science_layer.side_session import SideController
    image=science_home/'side.png';image.write_bytes(b'fixture image; no remote request')
    main_image=science_home/'main.png'
    calls=[]
    ui=SimpleNamespace(_attached_images=[image],chat=lambda message,images=None:calls.append((message,images)))
    parent=SimpleNamespace(_side_view=SimpleNamespace(surface=ui),_app=None,session_id='parent',_attached_images=[main_image])
    controller=SideController(parent);controller._opened=True
    assert controller.submit('Inspect the side image')
    controller.worker.join(timeout=5)
    assert not controller.worker.is_alive()
    assert calls and calls[0][1]==[image]
    assert ui._attached_images==[] and parent._attached_images==[main_image]
    assert controller.submit('Follow up without attaching again')
    controller.worker.join(timeout=5)
    assert not controller.worker.is_alive() and calls[1][1]==[]


def test_side_accepts_image_only_input_and_explicit_side_command_keeps_attachments(science_home):
    from prompt_toolkit.buffer import Buffer
    image=science_home/'input.png'
    submitted=[];opened=[]
    ui=ScientistCLI.__new__(ScientistCLI)
    ui._side_surface=True;ui._attached_images=[image];ui._sci_specialist_control=lambda *args:False
    ui._side_owner=SimpleNamespace(_side_controller=SimpleNamespace(submit=lambda text:submitted.append(text) or True))
    buffer=Buffer();event=SimpleNamespace(app=SimpleNamespace(current_buffer=buffer))
    ui._tui_submit_buffer(event,buffer)
    assert submitted==['']
    ui._side_surface=False
    ui._sci_toggle_side=lambda text,images:opened.append((text,images))
    buffer.text='/BTw Inspect this image'
    ui._tui_submit_buffer(event,buffer)
    assert opened==[('Inspect this image',[image])]
