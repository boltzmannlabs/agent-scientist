"""Video speech setup follows the owning home and never switches speech providers."""
from pathlib import Path
import pytest
from science_layer import explain_video_backend as backend


def test_preparation_is_profile_scoped_and_never_removes_speech_dependencies(science_home,monkeypatch):
    import pm
    calls=[]
    monkeypatch.setattr(pm,'ensure_environment',lambda name,requirements,**kwargs:calls.append((requirements,kwargs)) or Path('/fixture/python'))
    import hermes_constants
    for name in ('a','b','a'):
        home=science_home/name
        monkeypatch.setattr(hermes_constants,'get_hermes_home',lambda:home)
        assert backend.prepare(speech=True)==Path('/fixture/python')
        requirements,options=calls[-1]
        assert 'faster-whisper==1.2.1' in requirements
        assert options['root']==home/'environments/research-video' and options['explicit']
    backend.prepare()
    assert calls[-1][0] == calls[-2][0]


def test_speech_refuses_a_different_selected_provider_before_install_or_network(science_home,monkeypatch):
    from hermes_cli import config
    monkeypatch.setattr(config,'load_config_readonly',lambda:{'tts':{'provider':'elevenlabs'}})
    monkeypatch.setattr(backend,'prepare',lambda **kw:pytest.fail('Provider switch installed dependencies'))
    with pytest.raises(ValueError,match='no provider was switched'):
        backend.speak(science_home/'storyboard.json')


def test_pipeline_uses_managed_python_and_stops_on_speech_failure(science_home, monkeypatch):
    storyboard = science_home/'storyboard.json'
    storyboard.write_text('{"scenes": []}')
    output = science_home/'explainer.mp4'
    calls = []
    monkeypatch.setattr(backend, 'speak', lambda path: calls.append(('speech', path)))
    monkeypatch.setattr(backend, 'prepare', lambda: Path('/managed/python'))
    monkeypatch.setattr(backend.subprocess, 'run', lambda command, **kw: calls.append(('render', command)))
    backend.render_video(storyboard, output)
    assert calls[0] == ('speech', storyboard.resolve())
    assert calls[1][1][0] == '/managed/python'
    assert calls[1][1][-2:] == [str(storyboard.resolve()), str(output.resolve())]
    def fail(path):
        raise ValueError('Speech unavailable')
    monkeypatch.setattr(backend, 'speak', fail)
    with pytest.raises(ValueError, match='Speech unavailable'):
        backend.render_video(storyboard, output)
    assert len(calls) == 2
