"""Gateway usage stays outside SCI answers, using exact reported values."""
from copy import deepcopy
from types import SimpleNamespace


def _ui():
    from science_layer.cli import ScientistCLI
    from plugins.boltzmann.host import get_home
    from science_layer.skin_defaults import DEFAULT_COLORS
    from hermes_cli.skin_engine import set_active_skin
    import json
    skin=get_home()/'skins/neon-theme.yaml';skin.parent.mkdir(parents=True,exist_ok=True)
    skin.write_text(json.dumps({'name':'neon-theme','colors':DEFAULT_COLORS,'branding':{'response_label':' ☤ Sci '}}))
    set_active_skin('neon-theme')
    ui = ScientistCLI.__new__(ScientistCLI)
    ui._side_surface = False
    ui._modern_layout = False
    ui._last_turn_interrupted = False
    ui._streamed_text_this_turn = ''
    ui._stream_started = ui._stream_box_opened = False
    ui.final_response_markdown = 'raw'
    ui._scrollback_box_width = lambda: 114
    ui.show_timestamps = False
    return ui


def test_gateway_response_footer_is_outside_the_answer_and_profile_scoped(science_home, monkeypatch):
    from plugins.boltzmann import onboarding, presentation
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import profile_scope
    from plugins.boltzmann.model_response import remember_response
    from plugins.boltzmann.model_gateway import endpoint
    from science_layer.response_presentation import split_gateway_footer
    from rich.ansi import AnsiDecoder
    import cli as facade

    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'verified'))
    homes = [science_home/'a', science_home/'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home): onboarding.login(token='fixture-'+home.name)
    decoder = AnsiDecoder()
    for home in (homes[0], homes[1], homes[0]):
        with profile_scope(home):
            amount = 8498.67 if home == homes[0] else 12.34
            reply = SimpleNamespace(id='controlled-'+home.name,
                usage=SimpleNamespace(prompt_tokens=18725, completion_tokens=24, total_tokens=18749),
                billing={'input_credits':'1.76', 'output_credits':'0.01', 'total_credits':'1.77'},
                account={'credits':amount,'email':'private@example.test','freezedCredits':5})
            presentation.before_turn(session_id='s', turn_id='t')
            remember_response(home, endpoint(), 'fixture-'+home.name, 'codex', reply)
            presentation.after_request(provider='boltzmann_models', session_id='s', turn_id='t')
            answer = 'Hi, I’m Sci Agent from Boltzmann Labs.'
            response = presentation.finish_reply(answer,session_id='s',turn_id='t')
            result={'provider':'boltzmann_models','response_transformed':True,
                    'pre_transform_response':answer,'final_response':response,'messages':[{'role':'assistant','content':answer}]}
            before=deepcopy(result)
            lines=[];monkeypatch.setattr(facade,'_cprint',lines.append)
            ui=_ui()
            turn=SimpleNamespace(result=result,use_streaming_tts=False,box_opened=False)
            ui._chat_print_response_panel(turn,response)
            plain='\n'.join(text.plain for text in decoder.decode('\n'.join(lines)))
            assert plain.count(answer)==1
            assert plain.count('Token usage: input 18,725 · output 24 · total 18,749')==1
            assert f'Input credits: 1.76 · Output credits: 0.01 · Total credits: 1.77 Available Credits: {amount:,.2f}' in plain
            assert plain.count('Type /usage')==1
            assert 'private@example.test' not in plain and 'Frozen credits' not in plain
            answer_end=plain.index(answer)+len(answer)
            footer_start=plain.index('Token usage:')
            assert '─'*20 in plain[answer_end:footer_start]
            assert plain.rstrip().endswith('Type /usage to view detailed token usage, credits, and account information.')
            assert result==before
            assert split_gateway_footer(response,{**result,'response_transformed':False})==(response,())
            assert split_gateway_footer(response,{**result,'provider':'custom'})==(response,())
            assert split_gateway_footer(response,{**result,'pre_transform_response':'Another answer'})==(response,())


def test_streaming_response_chrome_and_footer_do_not_repeat_the_answer(science_home, monkeypatch):
    from plugins.boltzmann.model_response import USAGE_HINT
    from science_layer.response_presentation import split_gateway_footer
    from rich.ansi import AnsiDecoder
    import cli as facade
    ui=_ui();ui._reset_stream_state()
    ui._stream_started=True
    ui._close_reasoning_box=lambda:None
    ui._release_held_status_lines=lambda:None
    lines=[];monkeypatch.setattr(facade,'_cprint',lines.append)
    ui._emit_stream_line=lines.append
    answer='A streamed answer.'
    ui._emit_stream_text(answer+'\n')
    ui._flush_stream()
    usage='Token usage: input 18,725 · output 24 · total 18,749'
    credits='Input credits: 1.76 · Output credits: 0.01 · Total credits: 1.77 Available Credits: 8,498.67'
    response=answer+'\n\n'+'\n'.join((usage,credits,USAGE_HINT))
    result={'provider':'boltzmann_models','response_transformed':True,'pre_transform_response':answer}
    turn=SimpleNamespace(result=result,use_streaming_tts=False,box_opened=False)
    ui._chat_print_response_panel(turn,response)
    plain='\n'.join(text.plain for text in AnsiDecoder().decode('\n'.join(lines)))
    assert plain.count(answer)==1 and plain.count(usage)==1 and plain.count(credits)==1
    assert '☤ Sci' in plain and '╭' not in plain and '╰' not in plain
    assert not ui._stream_box_live
    assert split_gateway_footer(response,{**result,'pre_transform_response':None})==(answer,(usage,credits,USAGE_HINT))
    assert split_gateway_footer(response,{**result,'failed':True})==(response,())
