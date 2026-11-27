"""The SCI exit menu separates interrupt from detaching the native gateway owner."""
from types import SimpleNamespace

from science_layer import task_controls
from science_layer.cli import ScientistCLI


def fixture_cli():
    calls=[]
    cli=object.__new__(ScientistCLI)
    cli.agent=SimpleNamespace(interrupt=lambda *a,**kw:calls.append('interrupt'))
    cli._agent_running=True;cli._attached_images=[];cli._side_surface=False
    cli._should_exit=False;cli._detach_on_exit=False
    cli._capture_modal_input_snapshot=lambda:calls.append('capture')
    cli._restore_modal_input_snapshot=lambda:calls.append('restore')
    cli._invalidate=lambda:None;cli._sci_save_view=lambda:calls.append('saved')
    cli._app=SimpleNamespace(exit=lambda:calls.append('exit'))
    event=SimpleNamespace(app=SimpleNamespace(current_buffer=SimpleNamespace(text='')))
    return cli,event,calls


def test_background_does_not_interrupt_and_cancelled_menu_does_not_authorize_exit(science_home):
    cli,event,calls=fixture_cli()
    for choice in ('cancel','background'):
        assert task_controls.show(cli,event)
        ScientistCLI._submit_slash_confirm_response(cli,choice)
        assert 'interrupt' not in calls
        if choice=='cancel':assert not cli._should_exit and not cli._detach_on_exit
    assert cli._should_exit and cli._detach_on_exit and calls[-2:]==['saved','exit']
    assert cli._slash_confirm_state is None


def test_cancel_exit_stop_task_and_native_modal_draft_voice_priority_survives(science_home):
    cli,event,calls=fixture_cli()
    for choice in ('cancel_task','exit'):
        assert task_controls.show(cli,event)
        ScientistCLI._submit_slash_confirm_response(cli,choice)
    assert calls.count('interrupt')==2 and cli._should_exit and not cli._detach_on_exit
    for field,value in (('_clarify_state',{'question':'Explicit approval'}),('_voice_recording',True),
                        ('_gateway_command_wait',object()),('_sci_wizard_open',True),('_side_surface',True)):
        setattr(cli,field,value);before=list(calls)
        assert not task_controls.show(cli,event) and calls==before
        setattr(cli,field,None)
    event.app.current_buffer.text='unfinished correction'
    assert not task_controls.show(cli,event)
