"""Protocol 2 research explainers: claims are confirmed in their files, cuts follow the spoken words,
and the film command runs every step in order."""
import importlib
import json
from pathlib import Path
import subprocess
import sys
import wave

import pytest

numpy = pytest.importorskip('numpy')


def scripts():
    import science_layer
    root = Path(science_layer.__file__).resolve().parent.parent
    folder = root / 'skills/sci-distribution/research-explainer/scripts'
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    return {name: importlib.import_module(name) for name in ('plan', 'timing', 'speech', 'sound', 'qa')}


def storyboard():
    return {
        'protocol': 'sci-explainer/2', 'preset': '15s', 'style': 'documentary',
        'story': {'question': 'Which candidate binds best?', 'stakes': 'A close call would need more tests.',
                  'travelling_fact': 'One candidate stands apart.', 'next_step': 'Test the lead candidate in the lab.'},
        'beats': [
            {'id': 'B1', 'function': 'hook',
             'narration': 'Could a model pick the better binder? One candidate scored far above the rest.',
             'claims': ['score'], 'headline': 'One candidate stands apart',
             'shots': [{'kind': 'number', 'claim': 'score', 'unit': 'ipSAE', 'label': 'interface confidence'}],
             'cues': [{'on_word': 'scored', 'action': 'count', 'target': 'number'}],
             'transition_out': {'type': 'cross_dissolve'}},
            {'id': 'B2', 'function': 'limit_next',
             'narration': 'It is still a prediction, not a measured binder. Next: test it in the lab.',
             'claims': ['caveat', 'next'], 'headline': 'A prediction, not a binder',
             'shots': [{'kind': 'cards', 'cards': ['Predicted, not measured', 'Next · lab test']}]},
        ],
    }


def claims(score=0.875871):
    return {'claims': [
        {'id': 'score', 'label': 'lead interface score', 'value': score, 'say': 'zero point eight eight', 'show': '0.876',
         'source_file': 'scores.csv', 'locator': 'csv:model=lead:score', 'epistemic_status': 'predicted'},
        {'id': 'caveat', 'label': 'the scores are predictions', 'value': 'predictions',
         'source_file': 'scores.csv', 'epistemic_status': 'limitation'},
        {'id': 'next', 'label': 'test the lead in the lab', 'value': 'lab',
         'source_file': 'scores.csv', 'epistemic_status': 'next_step'},
    ]}


def write(folder, data, ledger=None):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'scores.csv').write_text('model,score\nlead,0.875871\nother,0.196937\n')
    (folder / 'claims.json').write_text(json.dumps(ledger or claims()))
    path = folder / 'storyboard.json'
    path.write_text(json.dumps(data))
    return path


def test_plan_gate_confirms_each_claim_in_its_file_and_rejects_bad_scripts(science_home):
    plan = scripts()['plan']
    good = write(science_home / 'good', storyboard())
    report = plan.plan(good)
    assert report['status'] == 'passed' and report['spoken_words'] == 29 and report['preset'] == '15s'

    wrong = write(science_home / 'wrong', storyboard(), claims(score=0.9))
    with pytest.raises(ValueError, match='does not match'):
        plan.plan(wrong)

    plumbing = storyboard()
    plumbing['beats'][1]['narration'] = 'It is still a prediction, not a measured binder. Credits ran out before the rest.'
    with pytest.raises(ValueError, match='plumbing'):
        plan.plan(write(science_home / 'plumbing', plumbing))

    long = storyboard()
    long['beats'][0]['narration'] += ' And again it scored higher than every other candidate in the whole set once more.'
    with pytest.raises(ValueError, match='28 to 34 words'):
        plan.plan(write(science_home / 'long', long))

    unclaimed = storyboard()
    unclaimed['beats'][0]['shots'][0].pop('claim')
    with pytest.raises(ValueError, match='number shot takes its value from a claim'):
        plan.plan(write(science_home / 'unclaimed', unclaimed))


def test_timeline_pins_cuts_and_cues_to_spoken_words(science_home, monkeypatch):
    timing = scripts()['timing']
    path = write(science_home / 'video', storyboard())
    (science_home / 'video' / 'speech').mkdir()
    for beat in ('B1', 'B2'):
        with wave.open(str(science_home / 'video' / 'speech' / f'{beat}.wav'), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
            audio.writeframes(b'\x00\x00' * 24000)
    monkeypatch.setattr(timing, 'master_audio', lambda *args: None)
    report = timing.build(path, 'ffmpeg')

    stage = json.loads((science_home / 'video' / 'stage.json').read_text())
    assert report['duration'] == 3.3 and stage['end_hold'] == 1.0
    first, second = stage['shots']
    assert (first['start'], first['end'], second['start'], second['end']) == (0.0, 1.05, 1.05, 3.3)
    assert stage['transitions'] == [{'type': 'cross_dissolve', 'at': 1.05, 'from': 'B1.1', 'to': 'B2.1', 'duration': 0.5}]
    number = next(c for c in stage['cues'] if c['action'] == 'count')
    spoken = timing._spread(timing.words_of(storyboard()['beats'][0]['narration']), 1.0)
    assert number['at'] == round(spoken[9][0] - timing.LEAD, 3)      # on "scored", less the lead
    assert [line['text'] for line in stage['beats'][0]['captions']] == [
        'Could a model pick the better binder?', 'One candidate scored far above the rest.']
    assert 'One candidate scored far above the rest.' in (science_home / 'video' / 'captions.vtt').read_text()


def test_caption_lines_keep_sentences_whole_and_punctuation():
    timing = scripts()['timing']
    words = [{'w': word, 's': 0.1 * index, 'e': 0.1 * index + 0.09}
             for index, word in enumerate('H05L05 docks onto PD-L1 with an interface confidence of zero point eight eight.'.split())]
    lines = timing.caption_lines(words, 'H05L05 docks onto PD-L1 with an interface confidence of zero point eight eight.')
    assert [line['text'] for line in lines] == ['H05L05 docks onto PD-L1 with an interface', 'confidence of zero point eight eight.']
    assert [line['group'] for line in lines] == [0, 0] and lines[0]['size'] == 2


def test_cut_sounds_sit_under_the_voice(science_home):
    sound = scripts()['sound']
    samples = (numpy.sin(numpy.arange(36000) * 0.1) * 0.3 * 32767).astype('<i2').tobytes()
    with wave.open(str(science_home / 'narration.wav'), 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sound.RATE)
        audio.writeframes(samples)
    (science_home / 'stage.json').write_text(json.dumps({
        'transitions': [{'type': 'whip_pan', 'at': 0.5}], 'cues': [{'action': 'count', 'at': 0.3, 'within': 0.6}], 'shots': []}))
    (science_home / 'storyboard.json').write_text('{}')
    report = sound.build(science_home / 'storyboard.json')
    assert sorted(event['kind'] for event in report['events']) == ['tick', 'whoosh']
    assert -12 < report['peak_dbfs'] < -8 and report['seconds'] == 1.5
    assert (science_home / 'mix.wav').is_file()


def test_shot_metrics_flag_still_and_empty_shots():
    qa = scripts()['qa']
    still = numpy.full((5, 180, 320), 200, dtype=numpy.uint8)
    moving = numpy.stack([numpy.full((180, 320), (40 * index) % 256, dtype=numpy.uint8) for index in range(15)])
    metrics = qa.shot_metrics(numpy.concatenate([still, moving]), [{'id': 'a', 'kind': 'chart', 'start': 0, 'end': 0.8},
                                                                     {'id': 'b', 'kind': 'chart', 'start': 1.0, 'end': 2.0}], 2.0)
    assert metrics[0]['still'] == 1.0 and metrics[0]['ink'] == 1.0
    assert metrics[1]['still'] == 0.0


def test_film_runs_every_step_in_order_and_surfaces_failures(science_home, monkeypatch):
    from science_layer import explain_video_backend as backend
    storyboard = science_home / 'storyboard.json'
    storyboard.write_text(json.dumps({'protocol': 'sci-explainer/2'}))
    (science_home / 'stage.json').write_text(json.dumps({'duration': 3.0}))
    (science_home / 'captions.vtt').write_text('WEBVTT\n')
    output = science_home / 'explainer.mp4'
    calls = []
    monkeypatch.setattr(backend, 'prepare', lambda: Path('/render/python'))
    monkeypatch.setattr(backend, 'voice_python', lambda: Path('/voice/python'))
    monkeypatch.setattr(backend, '_skill_script', lambda name: Path('/scripts') / name)
    monkeypatch.setattr(backend, '_skill_file', lambda relative: Path('/skill') / relative)
    monkeypatch.setattr(backend, 'video_tools', lambda: {'ffmpeg': Path('/ffmpeg'), 'node': Path('/node'), 'web': Path('/web'),
                                                           'browsers': Path('/browsers'), 'python': Path('/render/python')})
    monkeypatch.setattr(backend, 'voice_models', lambda: Path('/voice/models'))
    monkeypatch.setattr(backend, '_run', lambda command, **options: calls.append([str(c) for c in command])
                        or json.dumps({'checks': {}, 'step': Path(command[-1]).name}))
    monkeypatch.setattr(backend.subprocess, 'run', lambda command, **options: calls.append([str(c) for c in command])
                        or subprocess.CompletedProcess(command, 0, stdout='rendered'))

    report = backend.film(storyboard, output)
    assert [Path(call[-2]).name for call in calls[:4]] == ['plan.py', 'speech.py', 'timing.py', 'sound.py']
    assert calls[1][0] == '/voice/python' and calls[2][0] == '/render/python'
    assert calls[4][1].endswith('stage.mjs') and str(science_home / 'mix.wav') in calls[4] and str(output) in calls[4]
    assert Path(calls[-1][1]).name == 'qa.py' and calls[-1][-2] == str(output) and output.with_suffix('.vtt').read_text() == 'WEBVTT\n'
    assert report['video'] == str(output.resolve())

    output.write_bytes(b'finished')
    with pytest.raises(ValueError, match='Output already exists'):
        backend.film(storyboard, output)
    storyboard.write_text(json.dumps({'protocol': 'sci-explainer/1'}))
    with pytest.raises(ValueError, match='needs a storyboard'):
        backend.film(storyboard, science_home / 'other.mp4')


def test_speech_respells_identifiers_and_reuses_unchanged_beats(science_home, monkeypatch):
    modules = scripts()
    speech, timing = modules['speech'], modules['timing']
    assert speech.engine() == 'kokoro-onnx'
    data = storyboard()
    data['beats'][0]['say'] = {'candidate': 'can did ate'}
    path = write(science_home / 'voice', data)
    spoken = []
    monkeypatch.setitem(speech.SPEAKERS, 'kokoro-onnx', lambda text, target, voice, speed: spoken.append(text)
                        or speech._write(target, [0.0] * speech.RATE))
    first = speech.synthesize(path)
    second = speech.synthesize(path)
    assert spoken == [timing.spoken_text(data['beats'][0]), data['beats'][1]['narration']]
    assert 'can did ate' in spoken[0] and 'candidate' not in spoken[0].replace('can did ate', '')
    assert first['spoken'] == ['B1', 'B2'] and second['reused'] == ['B1', 'B2'] and not second['spoken']


def test_voice_models_are_downloaded_once_into_the_profile_cache(science_home, monkeypatch):
    from science_layer import explain_video_backend as backend
    import io
    from hermes_cli import urllib_security
    monkeypatch.setattr(backend, '_home', lambda: science_home / 'home')
    monkeypatch.setattr(backend, 'MODEL_BYTES', 10)
    monkeypatch.setattr(backend, 'VOICE_MODELS', {'model.bin': 'https://models.example.test/kokoro-v1.0.onnx'})
    fetched = []
    def serve(request, *, timeout):
        fetched.append(request.full_url)
        return io.BytesIO(b'x' * 64)
    monkeypatch.setattr(urllib_security, 'open_credentialed_url', serve)
    folder = backend.voice_models()
    folder = backend.voice_models()
    assert fetched == ['https://models.example.test/kokoro-v1.0.onnx']      # the second call reuses the file
    assert (folder / 'model.bin').read_bytes() == b'x' * 64 and folder == science_home / 'home' / 'cache' / 'research-video' / 'kokoro'
    (folder / 'model.bin').write_bytes(b'')                 # a truncated file is fetched again
    backend.voice_models()
    assert (folder / 'model.bin').stat().st_size == 64 and len(fetched) == 2
    def fail(request, *, timeout):
        raise OSError('connection reset')
    monkeypatch.setattr(urllib_security, 'open_credentialed_url', fail)
    (folder / 'model.bin').write_bytes(b'')
    with pytest.raises(ValueError, match='could not be downloaded'):
        backend.voice_models()
    assert not list(folder.glob('*.part'))                 # nothing half-downloaded is left behind


def test_a_failed_step_reports_its_own_reason():
    from science_layer import explain_video_backend as backend
    with pytest.raises(ValueError, match='the reason it printed'):
        backend._run([sys.executable, '-c', 'import sys; sys.stderr.write("the reason it printed\\n"); sys.exit(2)'])
    assert backend._json('noise\n{"ok": true}')['ok'] is True
