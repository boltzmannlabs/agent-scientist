"""Optional instruction edits preserve saved content; pasted placeholders never become instructions."""
from types import SimpleNamespace
from plugins.boltzmann.specialists.store import Specialist
from science_layer.specialist_editor_state import SpecialistUI
from science_layer.specialist_source_setup import edit_instructions


def test_instruction_navigation_append_file_and_clear_keep_other_definition_fields(science_home):
    item=Specialist('reader','Review evidence.',instructions='Original instructions',output='Evidence table')
    class UI:
        action='Back';text=''
        def choose(self,*args):return self.action
        def ask(self,*args,**kwargs):return self.text
        def show(self,text):pass
    ui=UI()
    for action in ('Back','Done','Keep current instructions','Replace instructions'):
        ui.action=action
        assert edit_instructions(ui,item)==item
    source=science_home/'instructions.md';source.write_text('# Extra review\nPreserve row identifiers.\n')
    ui.action='Append instructions';ui.text=str(source)
    changed=edit_instructions(ui,item)
    assert changed.instructions=='Original instructions\n\n'+source.read_text()
    assert changed.purpose==item.purpose and changed.output==item.output
    ui.action='Clear instructions'
    cleared=edit_instructions(ui,changed)
    assert cleared.instructions=='' and cleared.purpose==item.purpose


def test_paste_expansion_retries_unavailable_content_and_blank_only_skips_free_text(science_home,capsys):
    replies=iter([
        {'outcome':'submitted','answers':{'specialist':'[Pasted text #1]'}},
        {'outcome':'submitted','answers':{'specialist':'[Pasted text #2]'}},
        {'outcome':'submitted','answers':{'specialist':None}},
        {'outcome':'submitted','answers':{'specialist':None}},
        {'outcome':'submitted','answers':{'specialist':'Back'}},
    ])
    messages=[]
    cli=SimpleNamespace(_app=SimpleNamespace(is_running=True),_console_print=messages.append,
        _clarify_callback=lambda questions:next(replies),
        _expand_paste_references=lambda value:'Complete pasted instructions' if value.endswith('#2]') else value)
    ui=SpecialistUI(cli)
    assert ui.ask('Instructions')=='Complete pasted instructions'
    assert 'Could not load pasted text' in capsys.readouterr().out
    assert ui.ask('Optional reference',allow_blank=True)==''
    assert ui.ask('Choose an action',['Back'],allow_blank=True)=='Back'
