"""SCI activity stays separate from the composer through native UI controllers."""
from io import StringIO
from types import SimpleNamespace


def test_classic_activity_and_footer_order_survive_a_b_a_without_config_writes(science_home,monkeypatch):
    from plugins.boltzmann.host import profile_scope,update_config
    from hermes_cli.config import load_config_readonly
    from hermes_cli.cli_config_load import _cli_config_defaults
    from hermes_cli.cli_modern_layout import diff_printer
    from science_layer.cli import ScientistCLI
    from science_layer.presentation import PresentationMixin
    from prompt_toolkit.layout import Window,FormattedTextControl
    import cli as facade

    assert _cli_config_defaults()['display']['busy_input_mode'] == 'queue'

    homes=[science_home/'a',science_home/'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            update_config(lambda cfg:cfg.update(display={'cli_layout':'modern','show_reasoning':False}))
            # Native first-load setup precedes the display-only constructor phase.
            load_config_readonly()
        (home/'.env').write_text('PRIVATE_FIXTURE_KEY=leave-in-place\n')
    before={p:p.read_bytes() for home in homes for p in home.rglob('*') if p.is_file()}
    for home in (homes[0],homes[1],homes[0]):
        with profile_scope(home):
            monkeypatch.setattr(facade,'CLI_CONFIG',load_config_readonly())
            ui=ScientistCLI.__new__(ScientistCLI)
            ui._init_display_options(None,None)
            assert not ui._modern_layout and not ui.show_reasoning
            output=[];diff_printer(output.append)('read-only fixture')
            assert output==['read-only fixture']
            ui._agent_running=True;ui._spinner_text='(¬‿¬) reasoning...'
            ui._spinner_token_flow_enabled=False;ui._tool_start_time=0
            ui._get_tui_terminal_width=lambda:140
            assert ui._spinner_widget_height(140)==1 and ui._agent_spacer_height(140)==1
            assert ui._spinner_widget_height(48)==0 and ui._agent_spacer_height(48)==0
            for name in ('_voice_recording','_voice_processing','_sudo_state','_secret_state','_connection_state',
                         '_approval_state','_slash_confirm_state','_clarify_state','_clarify_freetext',
                         '_command_running','_voice_mode'):
                setattr(ui,name,False)
            ui._prompt_stash=SimpleNamespace(placeholder_hint=lambda:'')
            assert 'reasoning' not in ''.join(text for _,text in ui._get_tui_prompt_fragments())
            assert ui.busy_input_mode == 'queue'
            assert 'Enter queues' in ui._tui_placeholder_text() and '/steer' in ui._tui_placeholder_text()
            from rich.text import Text
            ui.show_timestamps=False
            assert Text.from_markup(ui._format_submitted_user_message_preview('Read [sample]')).plain=='● You: Read [sample]'
            preview=Text.from_markup(ui._format_submitted_user_message_preview('one\ntwo\nthree\nfour\nfive\nsix')).plain
            assert preview.startswith('● You: one\ntwo\n') and preview.endswith('five\nsix')
            assert 'three' not in preview and 'four' not in preview
            widgets={name:Window(FormattedTextControl(name)) for name in (
                'sudo_widget','secret_widget','connection_widget','approval_widget','slash_confirm_widget',
                'clarify_widget','model_picker_widget','command_palette_widget','spinner_widget','spacer',
                'status_bar','input_rule_top','image_bar','input_area','input_rule_bot','voice_status_bar','completions_menu')}
            welcome=Window();extra=Window();ui._welcome_animation=SimpleNamespace(widget=welcome)
            ui._get_extra_tui_widgets=lambda:[extra]
            children=PresentationMixin._build_tui_layout_children(ui,**widgets)
            assert children.count(welcome)==1 and children.count(extra)==1
            assert children.index(widgets['spinner_widget'])<children.index(widgets['spacer'])<children.index(widgets['input_rule_top'])
            assert children.index(widgets['input_area'])<children.index(widgets['input_rule_bot'])<children.index(widgets['status_bar'])
            # The dynamic main/side wrapper must retain native overflow handling;
            # a plain nested HSplit can replace the whole composer mid-transition.
            from hermes_cli.cli_footer_split import FooterSplit
            ui._side_surface=False
            ScientistCLI._build_tui_layout_children(ui,**widgets)
            assert isinstance(ui._side_deck.footer,FooterSplit)
            ui._spinner_text='';ui._agent_running=False
            assert ui._spinner_widget_height(140)==0 and ui._agent_spacer_height(140)==0
    assert {p:p.read_bytes() for home in homes for p in home.rglob('*') if p.is_file()}==before


def test_terminal_activity_updates_title_only_and_restores_the_owning_viewer(monkeypatch):
    from science_layer.terminal_activity import TerminalActivity
    monkeypatch.setenv('TERM_PROGRAM','vscode')
    class TTY(StringIO):
        def isatty(self):return True
    calls=[]
    output=SimpleNamespace(stdout=TTY(),write_raw=lambda text:calls.append(('raw',text)),
        set_title=lambda title:calls.append(('title',title)),flush=lambda:None)
    ui=SimpleNamespace(_app=SimpleNamespace(is_running=True,output=output),_agent_running=False,
        _command_running=False,_side_controller=None)
    activity=TerminalActivity();activity.update(ui)
    idle=list(calls);activity.update(ui)
    assert calls==idle,'Idle chrome must not repaint on a timer'
    ui._agent_running=True;activity.update(ui)
    assert ('raw','\x1b]9;4;3;\x07') in calls
    busy=list(calls);activity.update(ui);assert calls==busy
    ui._clarify_state={'question':'Controlled fixture question'};activity.update(ui)
    assert calls[-1]==('raw','\x1b]9;4;0;\x07')
    assert [text for kind,text in calls if kind=='title']==['Agent Scientist']
    activity.restore(output)
    assert ('raw','\x1b[23;2t') in calls
    assert activity.title is None and activity.progress is None
    # A detached legacy worker cannot claim another viewer's terminal chrome.
    ui._background_managed=True;ui._background_terminal_activity=None
    other=TerminalActivity();before=list(calls);other.update(ui)
    assert calls==before
