"""Video speech setup follows the owning home and never switches speech providers, and the
narration is respelled for the voice: an expert's reading of the science, in a female voice."""
import importlib
from pathlib import Path
import sys
import pytest
from science_layer import explain_video_backend as backend


def load(name):
    """Load a research-explainer script from the installed skill."""
    root = Path(__file__).resolve().parents[2] / 'distribution/skills/research-explainer/scripts'
    try:
        import science_layer
        root = Path(science_layer.__file__).resolve().parent.parent / 'skills/sci-distribution/research-explainer/scripts'
    except ImportError:
        pass
    if not root.is_dir():
        pytest.skip('research-explainer scripts are not installed in this build')
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location(f'sci_video_{name}', root / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module            # speech imports its siblings by name
    spec.loader.exec_module(module)
    return module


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


def test_explicit_say_respellings_win_and_are_never_reworded():
    pronounce = load('pronounce')
    assert pronounce.spoken('CRISPR works', {'CRISPR': 'the bacterial immune system'}) == 'the bacterial immune system works'
    assert pronounce.spoken('Cas9 cuts DNA', {'Cas9': 'the enzyme'}) == 'the enzyme cuts D N A'
    assert pronounce.spoken('CRISPR works', {'CRISPR': 'CRISPR'}) == 'CRISPR works'   # an explicit identity is kept


def test_the_dictionary_respells_whole_scientific_words_only():
    pronounce = load('pronounce')
    assert pronounce.spoken('CRISPR-Cas9 cuts the target') == 'crisper-cas nine cuts the target'
    assert pronounce.spoken('a CRISPR') == 'a crisper' and pronounce.spoken('crispr') == 'crisper'
    assert 'D N A' in pronounce.spoken('the DNA bends') and pronounce.spoken('DNase cuts') == 'DNase cuts'
    assert pronounce.spoken('sgRNA guides') == 'S G R N A guides'
    assert pronounce.spoken('in vitro and de novo') == 'in vee tro and day novo'


def test_plain_numbers_survive_but_dose_codes_are_read():
    pronounce = load('pronounce')
    for number in ('2024', '40', '9.6', '1234'):
        assert pronounce.spoken(f'about {number} samples') == f'about {number} samples'
    assert pronounce.spoken('an IC50 of 40 nanomolar') == 'an I C fifty of 40 nanomolar'
    assert pronounce.spoken('EC99') == 'E C ninety nine'


def test_structure_entries_and_gene_names_are_read_like_a_researcher_reads_them():
    pronounce = load('pronounce')
    assert pronounce.spoken('PDB entry 4OO8') == 'P D B entry four O O eight'
    assert pronounce.spoken('1UBQ') == 'one U B Q'
    assert pronounce.spoken('Ki-67 and p53') == 'K i sixty seven and p fifty three'


def test_greek_and_units_read_case_aware():
    pronounce = load('pronounce')
    assert pronounce.spoken('a ΔG of minus 9') == 'a delta G of minus 9'
    assert pronounce.spoken('α-helix and β-sheet') == 'alpha-helix and beta-sheet'
    assert pronounce.spoken('10 nM and 10 nm') == '10 nanomolar and 10 nanometres'
    assert pronounce.spoken('40 μM') == '40 micromolar'
    assert pronounce.spoken('0.8 ångström') == '0.8 angstrom'


def test_the_default_narrator_is_a_female_voice_at_a_measured_pace():
    speech = load('speech')
    assert speech.DEFAULT_VOICE['kokoro-onnx'].startswith(('af_', 'bf_'))
    assert speech.DEFAULT_VOICE['kokoro'] == speech.DEFAULT_VOICE['kokoro-onnx']
    assert speech.DEFAULT_VOICE['piper'] == 'en_US-lessac-medium'   # unchanged; no female piper voice is installed here
    assert 0.7 <= speech.DEFAULT_SPEED <= 1.5
