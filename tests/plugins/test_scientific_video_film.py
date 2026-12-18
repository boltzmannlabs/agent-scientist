"""Protocol 2 research explainers: claims are confirmed in their files, cuts follow the spoken words,
and the film command runs every step in order."""
import importlib
import json
import re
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
                  'travelling_fact': 'One candidate stands apart.',
                  'conclusion': 'It is still a prediction, not a measured binder.',
                  'next_step': 'Test the lead candidate in the lab.'},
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


def test_the_conclusion_is_checked_like_narration_and_may_be_the_users_own(science_home):
    plan = scripts()['plan']
    missing = storyboard()
    missing['story'].pop('conclusion')
    with pytest.raises(ValueError, match='story.conclusion is required'):
        plan.plan(write(science_home / 'missing', missing))

    overclaiming = storyboard()
    overclaiming['story']['conclusion'] = 'The lead candidate is proven to bind with a score of 0.99 in 12 trials.'
    with pytest.raises(ValueError) as caught:
        plan.plan(write(science_home / 'overclaiming', overclaiming))
    problems = str(caught.value)
    assert 'story.conclusion says "proven"' in problems and 'story.conclusion number 0.99' in problems
    assert 'story.conclusion number 12' in problems

    wordy = storyboard()
    wordy['story']['conclusion'] = ' '.join(['binding'] * 31)
    with pytest.raises(ValueError, match='story.conclusion is longer than 30 words'):
        plan.plan(write(science_home / 'wordy', wordy))

    chosen = storyboard()                                   # the request recorded what the user chose
    chosen['story']['conclusion'] = 'Something else entirely.'
    path = write(science_home / 'chosen', chosen)
    (path.parent / 'evidence.json').write_text(json.dumps(
        {'conclusion': {'text': 'It is still a  prediction, not a measured binder.', 'origin': 'user'}}))
    with pytest.raises(ValueError, match='word for word: "It is still a prediction, not a measured binder."'):
        plan.plan(path)
    chosen['story']['conclusion'] = ' It is still a prediction, not a measured binder. '
    report = plan.plan(write(science_home / 'chosen', chosen))
    assert report['conclusion'] == 'It is still a prediction, not a measured binder.' and report['conclusion_origin'] == 'user'

    card = storyboard()                                     # nobody swaps the end card for another line
    card['beats'][1]['shots'].append({'kind': 'end', 'enter': {'type': 'cross_dissolve'}, 'text': 'A different line'})
    with pytest.raises(ValueError, match='end card carries story.conclusion'):
        plan.plan(write(science_home / 'card', card))


def test_the_voice_never_spells_out_a_smiles_a_sequence_or_an_unrespelled_identifier(science_home):
    plan = scripts()['plan']
    read = plan.read_out_loud
    assert read({'narration': 'The product CC(=O)Nc1ccc(O)cc1 forms first, (Cc1ccccc1) second.'}) == [
        '"CC(=O)Nc1ccc(O)cc1" (a SMILES)', '"(Cc1ccccc1)" (a SMILES)']
    assert read({'narration': 'Variant MVHLTPEEKSAVTAL carries the change.'}) == ['"MVHLTPEEKSAVTAL" (a sequence)']
    assert read({'narration': 'H05L05 docks in 3D onto PD-L1.'}) == ['"H05L05" (respell it in "say")']   # PD-L1 the voice respells itself
    assert read({'narration': 'H05L05 docks in 3D.', 'say': {'H05L05': 'H five L five'}}) == []
    assert read({'narration': 'It binds twice as tightly in 3D at pH seven, with DNA and NADH present.'}) == []

    data = storyboard()
    data['beats'][0]['narration'] = 'Could a model pick the better binder? H05L05 candidate scored far above the rest.'
    with pytest.raises(ValueError, match='the voice would read out "H05L05"'):
        plan.plan(write(science_home / 'spelled', data))
    data['beats'][0]['narration'] = 'Could a model pick the better binder? The variant MVHLTPEEKSAVTAL scored far above all the rest.'
    with pytest.raises(ValueError, match='"MVHLTPEEKSAVTAL" \\(a sequence\\)'):
        plan.plan(write(science_home / 'sequence', data))


def test_statements_pause_and_quiet_defaults_come_from_the_storyboard(science_home, monkeypatch):
    plan, timing, speech = scripts()['plan'], scripts()['timing'], scripts()['speech']
    data = storyboard()
    data['beats'][0]['pause'] = 2
    data['beats'][0]['shots'].append({'kind': 'statement', 'text': "Only a model's best guess",
                                      'enter': {'type': 'cross_dissolve', 'on_word': 'rest'}})
    data.update(captions='burn', chrome=True, drift=True)
    path = write(science_home / 'statement', data)
    assert plan.plan(path)['status'] == 'passed'
    wrong = storyboard()
    wrong['beats'][0]['shots'].append({'kind': 'statement', 'text': 'Too long a statement for a card on black',
                                       'enter': {'type': 'cross_dissolve', 'on_word': 'rest'}})
    with pytest.raises(ValueError, match='a statement is 3 to 6 words'):
        plan.plan(write(science_home / 'statement-words', wrong))
    wrong = storyboard()
    wrong['beats'][0]['pause'] = 'two'
    with pytest.raises(ValueError, match='pause must be a number of seconds'):
        plan.plan(write(science_home / 'pause-type', wrong))
    wrong = storyboard()
    wrong['captions'] = 'sometimes'
    with pytest.raises(ValueError, match='storyboard.captions must be'):
        plan.plan(write(science_home / 'captions-value', wrong))

    (science_home / 'statement' / 'speech').mkdir()
    for beat in ('B1', 'B2'):
        with wave.open(str(science_home / 'statement' / 'speech' / f'{beat}.wav'), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
            audio.writeframes(b'\x00\x00' * 24000)
    monkeypatch.setattr(timing, 'master_audio', lambda *args: None)
    timing.build(path, 'ffmpeg')
    stage = json.loads((science_home / 'statement' / 'stage.json').read_text())
    assert stage['beats'][1]['start'] == 3.0                               # one second of speech, then the two-second pause
    assert [shot['kind'] for shot in stage['shots']] == ['number', 'statement', 'cards', 'end']
    card = stage['shots'][1]                                     # the card holds from the last word through the pause
    assert 0.6 < card['start'] < 1.0 and card['end'] == 2.75
    assert stage['layers']['statement:B1']['text'] == "Only a model's best guess"
    assert [layer['type'] for layer in card['layers']] == ['statement']
    assert stage['captions'] is True and stage['chrome']['kicker'] and stage['drift'] is True

    heard = []
    monkeypatch.setitem(speech.SPEAKERS, 'kokoro-onnx', lambda text, target, voice, speed: heard.append((voice, speed))
                        or speech._write(target, [0.0] * speech.RATE))
    data['story'].update(voice='af_heart', speed=1.15)
    speech.synthesize(write(science_home / 'voice-choice', data))
    assert heard == [('af_heart', 1.15)] * 2 and speech.DEFAULT_VOICE['kokoro-onnx'] != 'af_heart'
    heard.clear()
    speech.synthesize(write(science_home / 'voice-default', storyboard()))
    assert heard == [(speech.DEFAULT_VOICE['kokoro-onnx'], speech.DEFAULT_SPEED)] * 2


def test_tables_carry_bars_a_sorted_order_a_focus_and_a_summing_footer(science_home, monkeypatch):
    plan, timing = scripts()['plan'], scripts()['timing']
    ledger = claims()
    ledger['claims'] += [
        {'id': 'yield_thf', 'label': 'predicted yield in THF', 'value': 64, 'show': '64', 'source_file': 'yields.csv',
         'locator': 'csv:solvent=THF:yield', 'epistemic_status': 'predicted'},
        {'id': 'yield_dmf', 'label': 'predicted yield in DMF', 'value': 66, 'show': '66', 'source_file': 'yields.csv',
         'locator': 'csv:solvent=DMF:yield', 'epistemic_status': 'predicted'},
        {'id': 'mean_yield', 'label': 'mean predicted yield', 'value': 65, 'show': '65', 'source_file': 'yields.csv',
         'formula': '(yield_thf + yield_dmf) / 2', 'inputs': ['yield_thf', 'yield_dmf'], 'epistemic_status': 'derived'},
    ]
    data = storyboard()
    data['beats'][1]['shots'] = [{'kind': 'table', 'columns': ['Solvent', 'Yield'],
                                  'rows': [{'cells': ['THF', '64 %'], 'lead': True}, {'cells': ['DMF', '66 %']}],
                                  'visual': {'Yield': 'bar'}, 'footer': {'label': 'mean', 'columns': ['Yield']},
                                  'sort': {'on_word': 'prediction', 'by': 'Yield', 'order': 'desc'},
                                  'focus': [{'on_word': 'lab', 'column': 'Yield'}], 'caption': 'Predicted yields'}]

    def folder_for(name, change=lambda d: None):
        changed = json.loads(json.dumps(data))
        change(changed)
        path = write(science_home / name, changed, ledger)
        (path.parent / 'yields.csv').write_text('solvent,yield\nTHF,64\nDMF,66\n')
        return path

    assert plan.plan(folder_for('table'))['status'] == 'passed'
    def rejected(name, change, reason):
        with pytest.raises(ValueError, match=re.escape(reason)):
            plan.plan(folder_for(name, change))
    path = folder_for('table-mean')
    ledger2 = json.loads(json.dumps(ledger))
    ledger2['claims'] = [c for c in ledger2['claims'] if c['id'] != 'mean_yield']
    path = write(science_home / 'table-mean', data, ledger2)
    (path.parent / 'yields.csv').write_text('solvent,yield\nTHF,64\nDMF,66\n')
    with pytest.raises(ValueError, match='footer number 65 is not in the claims ledger'):
        plan.plan(path)
    rejected('table-visual', lambda d: d['beats'][1]['shots'][0].__setitem__('visual', {'Score': 'bar'}), 'visual names column')
    rejected('table-sort', lambda d: d['beats'][1]['shots'][0].__setitem__('sort', {'by': 'Solvent'}), 'sort needs "by"')
    rejected('table-sort-word', lambda d: d['beats'][1]['shots'][0]['sort'].__setitem__('on_word', 'ranking'), 'sort word')

    path = folder_for('table-timeline')
    (path.parent / 'speech').mkdir()
    for beat in ('B1', 'B2'):
        with wave.open(str(path.parent / 'speech' / f'{beat}.wav'), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
            audio.writeframes(b'\x00\x00' * 24000)
    monkeypatch.setattr(timing, 'master_audio', lambda *args: None)
    timing.build(path, 'ffmpeg')
    stage = json.loads((path.parent / 'stage.json').read_text())
    table = stage['layers']['table:B2']
    assert [column['visual'] for column in table['columns']] == [None, 'bar'] and table['rowHeight'] == 62
    assert [(row['cells'][0]['text'], row['cells'][1]['text']) for row in table['rows']] == [('THF', '64 %'), ('DMF', '66 %'), ('mean', '65')]
    assert table['rows'][0]['lead'] and table['rows'][-1]['footer']
    assert table['sort']['after'] == [1, 0]                       # DMF has the higher yield and rises to the top
    assert table['focus'][0]['index'] == 1 and table['focus'][0]['at'] > 0


def test_long_films_get_a_music_bed_and_cards_a_soft_swell(science_home):
    sound = scripts()['sound']
    samples = (numpy.sin(numpy.arange(72000) * 0.1) * 0.3 * 32767).astype('<i2').tobytes()
    with wave.open(str(science_home / 'narration.wav'), 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sound.RATE)
        audio.writeframes(samples)
    (science_home / 'stage.json').write_text(json.dumps({'transitions': [], 'cues': [],
                                                          'shots': [{'kind': 'statement', 'start': 0.5}]}))
    (science_home / 'storyboard.json').write_text(json.dumps({'preset': '5m'}))
    report = sound.build(science_home / 'storyboard.json')
    assert sorted(event['kind'] for event in report['events']) == ['card', 'pad']
    (science_home / 'storyboard.json').write_text(json.dumps({'preset': '30s'}))
    assert [event['kind'] for event in sound.build(science_home / 'storyboard.json')['events']] == ['card']


def test_the_depth_model_is_downloaded_once_into_the_profile_cache(science_home, monkeypatch):
    from science_layer import explain_video_backend as backend
    import io
    from hermes_cli import urllib_security
    monkeypatch.setattr(backend, '_home', lambda: science_home / 'home')
    monkeypatch.setattr(backend, 'DEPTH_BYTES', 10)
    monkeypatch.setattr(backend, 'DEPTH_MODEL', {'depth.onnx': 'https://models.example.test/depth-anything-v2-small.onnx'})
    fetched = []
    def serve(request, *, timeout):
        fetched.append(request.full_url)
        return io.BytesIO(b'x' * 64)
    monkeypatch.setattr(urllib_security, 'open_credentialed_url', serve)
    assert backend.depth_model() == science_home / 'home' / 'cache' / 'research-video' / 'depth'
    assert backend.depth_model().joinpath('depth.onnx').read_bytes() == b'x' * 64 and len(fetched) == 1
    def fail(request, *, timeout):
        raise OSError('connection reset')
    monkeypatch.setattr(urllib_security, 'open_credentialed_url', fail)
    backend.depth_model().joinpath('depth.onnx').write_bytes(b'')
    with pytest.raises(ValueError, match='could not be downloaded'):
        backend.depth_model()
    board = science_home / 'board.json'
    board.write_text(json.dumps({'beats': [{'shots': [{'kind': 'image', 'parallax': True}]}]}))
    assert backend.wants_depth(board) is True
    board.write_text(json.dumps({'beats': [{'shots': [{'kind': 'image', 'parallax': False}, {'kind': 'chart'}]}]}))
    assert backend.wants_depth(board) is False


def test_a_scene_pack_adds_a_shot_kind_to_the_gate_and_the_timeline(science_home, monkeypatch):
    plan, timing = scripts()['plan'], scripts()['timing']
    assert 'callout' in timing.scene_modules()                   # the reference pack in scripts/scenes/
    data = storyboard()
    data['beats'][0]['pause'] = 1
    data['beats'][0]['shots'].append({'kind': 'callout', 'text': 'Still a prediction',
                                      'enter': {'type': 'cross_dissolve', 'on_word': 'rest', 'at': 'end'}})
    path = write(science_home / 'pack', data)
    assert plan.plan(path)['status'] == 'passed'
    data['beats'][0]['shots'][1]['text'] = ' '.join(['word'] * 13)
    with pytest.raises(ValueError, match='a callout is at most twelve words'):
        plan.plan(write(science_home / 'pack-words', data))
    (science_home / 'pack' / 'speech').mkdir()
    for beat in ('B1', 'B2'):
        with wave.open(str(science_home / 'pack' / 'speech' / f'{beat}.wav'), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
            audio.writeframes(b'\x00\x00' * 24000)
    monkeypatch.setattr(timing, 'master_audio', lambda *args: None)
    timing.build(path, 'ffmpeg')
    stage = json.loads((science_home / 'pack' / 'stage.json').read_text())
    assert stage['layers']['callout:B1'] == {'type': 'callout', 'text': 'Still a prediction'}
    assert [shot['kind'] for shot in stage['shots']][:3] == ['number', 'callout', 'cards']


def test_the_dashboard_is_shown_only_when_the_user_asked_for_it(science_home, monkeypatch):
    plan, timing = scripts()['plan'], scripts()['timing']
    assert 'dashboard' in timing.scene_modules()
    data = storyboard()
    data['beats'][1]['shots'].insert(0, {'kind': 'dashboard', 'zoom': 'answer',
                                         'enter': {'type': 'cross_dissolve', 'on_word': 'prediction'}})
    path = write(science_home / 'dash', data)
    path.with_name('evidence.json').write_text(json.dumps({'evidence': []}))            # the user said no
    with pytest.raises(ValueError, match='chose not to show the dashboard'):
        plan.plan(path)
    path.with_name('evidence.json').write_text(json.dumps({'dashboard': True, 'evidence': []}))
    with pytest.raises(ValueError, match='dashboard'):                                   # no session to replay
        plan.plan(path)
    opening = storyboard()
    opening['beats'][0]['shots'].insert(0, {'kind': 'dashboard'})
    (science_home / 'open' / 'evidence.json').parent.mkdir(parents=True, exist_ok=True)
    path = write(science_home / 'open', opening)
    path.with_name('evidence.json').write_text(json.dumps({'dashboard': True, 'evidence': []}))
    with pytest.raises(ValueError) as caught:
        plan.plan(path)
    assert 'the film opens on 3D, never on the dashboard' in str(caught.value)


def test_numbers_are_few_and_carry_their_baseline(science_home):
    plan = scripts()['plan']
    ledger = claims()
    ledger['claims'].append({'id': 'other', 'label': 'runner-up score', 'value': 0.196937, 'say': 'zero point two',
                             'source_file': 'scores.csv', 'locator': 'csv:model=other:score', 'epistemic_status': 'predicted'})
    one = storyboard()
    one['beats'][0]['narration'] = 'Could a model pick the better binder? It scored zero point eight eight, against zero point two for the other.'
    with pytest.raises(ValueError, match='at most 1 number in total; this speaks 2'):
        plan.plan(write(science_home / 'two-numbers', one, ledger))
    one['beats'][0]['narration'] = 'Could a model pick the better binder? It scored zero point eight eight, far above the rest.'
    assert plan.plan(write(science_home / 'one-number', one, ledger))['status'] == 'passed'
    bare = storyboard()
    bare['beats'][1]['narration'] = 'The yield was 64 percent. Next: test it in the lab.'
    with pytest.raises(ValueError, match='needs its baseline in the same sentence'):
        plan.plan(write(science_home / 'bare-ratio', bare))
    bare['beats'][1]['narration'] = 'It binds twice as tightly as the textbook rule. Next: test it in the lab.'
    assert plan.plan(write(science_home / 'with-baseline', bare))['status'] == 'passed'


def long_film():
    """A valid five-minute storyboard: fourteen beats in four chapters, 45 words a beat."""
    filler = ('The swarm keeps learning from its own experiments. ' * 4 + 'Each round adds to the map. '
              + 'Each probe stays. The map keeps growing.')
    layout = [('thesis', ['hook']), ('how', ['approach', 'evidence']),
              ('what', ['evidence'] * 9), ('close', ['negative', 'limit_next'])]
    beats = []
    for chapter, functions in layout:
        for function in functions:
            last = chapter == 'close' and function == 'limit_next'
            beats.append({'id': f'B{len(beats) + 1}', 'chapter': chapter, 'function': function, 'narration': filler.strip(),
                          'claims': ['score', 'caveat', 'next'], 'headline': 'The swarm keeps learning',
                          'shots': [{'kind': 'cards', 'cards': ['Learning by doing']}],
                          'pause': 0 if last else 3,
                          **({} if last else {'transition_out': {'type': 'cross_dissolve'}})})
    beats[0]['narration'] = filler.strip().replace('The swarm keeps learning from its own experiments.',
                                                  'How does a swarm learn from its own experiments?', 1)   # it opens on the question
    return {'protocol': 'sci-explainer/2', 'preset': '5m', 'style': 'documentary',
            'story': {'question': 'How does a swarm learn?', 'stakes': 'A flat swarm discovers nothing.',
                      'travelling_fact': 'Difference drives discovery.',
                      'conclusion': 'Agents that keep learning and share what they find discover more.',
                      'next_step': 'Run the swarm on a harder problem.'},
            'beats': beats}


def test_long_films_are_written_in_chapters(science_home):
    plan = scripts()['plan']
    from science_layer import explain_video
    assert explain_video._seconds('5 minutes · chaptered film') == 300 and explain_video._preset('10 minutes · full film') == '10m'
    assert explain_video._seconds('90 seconds · in-depth explainer') == 90 and explain_video._preset('30 seconds · concise explainer') == '30s'
    report = plan.plan(write(science_home / 'long', long_film()))
    assert report['status'] == 'passed' and 600 <= report['spoken_words'] <= 720

    def broken(change, reason):
        data = long_film()
        change(data)
        with pytest.raises(ValueError, match=re.escape(reason)):
            plan.plan(write(science_home / ('long-' + re.sub(r'\W+', '-', reason)[:40]), data))
    broken(lambda d: d['beats'][3].pop('chapter'), 'names its chapter')
    broken(lambda d: d['beats'][2].__setitem__('pause', 0), "chapter how: its last beat ends with a pause of 2 seconds or more")
    broken(lambda d: d['beats'][3].__setitem__('narration', 'This is a long opening sentence that uses far more words than a signpost should ever need. ' + d['beats'][3]['narration']),
           'chapter what: its first sentence frames it in 14 words or fewer')
    broken(lambda d: [beat.__setitem__('chapter', 'one') for beat in d['beats']], '5m films have 4 to 8 chapters; this has 1')


def test_an_unspoken_conclusion_holds_the_end_card_until_it_is_read(science_home, monkeypatch):
    timing = scripts()['timing']
    data = storyboard()
    data['story']['conclusion'] = 'The lead candidate stands apart on every measure, and binding still has to be tested at the bench.'
    path = write(science_home / 'reading', data)
    (science_home / 'reading' / 'speech').mkdir()
    for beat in ('B1', 'B2'):
        with wave.open(str(science_home / 'reading' / 'speech' / f'{beat}.wav'), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
            audio.writeframes(b'\x00\x00' * 24000)
    monkeypatch.setattr(timing, 'master_audio', lambda *args: None)
    report = timing.build(path, 'ffmpeg')
    stage = json.loads((science_home / 'reading' / 'stage.json').read_text())
    words = len(timing.words_of(data['story']['conclusion']))
    assert words == 18 and stage['end_hold'] == round(1.0 + 0.33 * words, 1)
    assert report['duration'] == round(2.3 + stage['end_hold'], 3)
    assert stage['shots'][-1]['kind'] == 'end' and stage['layers']['end:B2']['text'] == data['story']['conclusion']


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
    assert report['duration'] == 3.3 and stage['end_hold'] == 1.0           # the conclusion was just spoken
    first, second, card = stage['shots']
    assert (first['start'], first['end'], second['start'], second['end'], card['start'], card['end']) == (0.0, 1.05, 1.05, 2.3, 2.3, 3.3)
    assert card['kind'] == 'end' and stage['layers']['end:B2']['text'] == 'It is still a prediction, not a measured binder.'
    assert stage['transitions'] == [{'type': 'cross_dissolve', 'at': 1.05, 'from': 'B1.1', 'to': 'B2.1', 'duration': 0.9},
                                    {'type': 'cross_dissolve', 'at': 2.3, 'from': 'B2.1', 'to': 'end:B2', 'duration': 0.9}]
    assert stage['captions'] is False and stage['chrome'] is None and stage['drift'] is False   # quiet by default
    assert stage['status'] == 'Computational prediction' and 'captions' in stage['beats'][0]    # the file still has its lines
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


def test_film_passes_on_what_the_render_says_about_the_device(science_home, monkeypatch, capsys):
    from science_layer import explain_video_backend as backend
    storyboard = science_home / 'storyboard.json'
    storyboard.write_text(json.dumps({'protocol': 'sci-explainer/2'}))
    (science_home / 'stage.json').write_text(json.dumps({'duration': 3.0}))
    (science_home / 'captions.vtt').write_text('WEBVTT\n')
    monkeypatch.setattr(backend, 'prepare', lambda: Path('/render/python'))
    monkeypatch.setattr(backend, 'voice_python', lambda: Path('/voice/python'))
    monkeypatch.setattr(backend, '_skill_script', lambda name: Path('/scripts') / name)
    monkeypatch.setattr(backend, '_skill_file', lambda relative: Path('/skill') / relative)
    monkeypatch.setattr(backend, 'video_tools', lambda: {'ffmpeg': Path('/ffmpeg'), 'node': Path('/node'), 'web': Path('/web'),
                                                           'browsers': Path('/browsers'), 'python': Path('/render/python')})
    monkeypatch.setattr(backend, 'voice_models', lambda: Path('/voice/models'))
    monkeypatch.setattr(backend, '_run', lambda command, **options: json.dumps({'checks': {}, 'step': Path(command[-1]).name}))
    monkeypatch.setattr(backend.subprocess, 'run', lambda command, **options: subprocess.CompletedProcess(command, 0, stdout='\n'.join([
        '[stage +6.1s] loaded 2 structure(s), 4 shot(s), gpu rendering, profile gpu',
        '[stage +40.0s] wrote /out/explainer.mp4 (90 frames, 210 ms per frame, 12 held frames reused)',
        '[stage +40.0s] note: graphics memory ran short 2 times; structures are drawn at 50% resolution',
        '[stage +40.0s] note: a picture did not arrive in time'])))
    backend.film(storyboard, science_home / 'explainer.mp4')
    printed = capsys.readouterr().out
    # The film is finished, but the agent must hear that the device made it a smaller one.
    assert printed.count('graphics memory ran short 2 times') == 1 and 'a picture did not arrive in time' in printed
    assert 'wrote /out/explainer.mp4' in printed


def test_a_shot_may_hold_once_it_has_built_but_it_must_move():
    qa = scripts()['qa']
    frames_of = lambda value, seconds: [value] * round(seconds * 5)               # five frames a second, as QA reads them
    values = frames_of(200, 8) + [40 + index for index in range(10)] + frames_of(49, 8)    # 0-8 s dead, 8-10 s building, then held
    values += [60 + index for index in range(6)] + frames_of(65, 7)                         # 18-19.2 s a dissolve and nothing more
    frames = numpy.stack([numpy.full((180, 320), value, dtype=numpy.uint8) for value in values])
    shots = [{'id': 'dead', 'kind': 'cards', 'start': 0, 'end': 7.0},
             {'id': 'held', 'kind': 'chart', 'start': 8.0, 'end': 17.0},
             {'id': 'dissolve only', 'kind': 'cards', 'start': 18.0, 'end': 25.0}]
    dead, held, dissolve = qa.shot_metrics(frames, shots, 25.0)
    assert dead['moves'] is False and dead['still'] == 1.0                      # a picture that never changes is a fault
    assert held['moves'] is True and held['still'] < qa.MAX_STILL               # a picture that built may hold
    assert dissolve['moves'] is False                                           # the cut into the shot is not the shot moving


def test_the_stage_steps_down_when_graphics_memory_runs_short():
    import science_layer
    root = Path(science_layer.__file__).resolve().parent.parent
    stage = root / 'skills/sci-distribution/research-explainer/stage'
    page = (stage / 'stage.js').read_text(encoding='utf-8')
    driver = (stage / 'stage.mjs').read_text(encoding='utf-8')
    # The page watches its WebGL contexts and builds itself again one step lighter; the driver
    # draws every 3D layer once before the first frame and starts over in software if that fails.
    assert all(mark in page for mark in ('async function warm(', 'async function recover(', 'webglcontextlost', 'STAGE_UNSTABLE'))
    assert all(mark in driver for mark in ('SciStage.warm()', "launch(SOFTWARE, 'software')", 'unstable(error)'))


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


def test_the_film_opens_on_its_question_and_never_announces_itself(science_home):
    plan = scripts()['plan']
    data = storyboard()
    data['beats'][0]['narration'] = 'One candidate scored far above the rest. The model ranked two binders.'
    with pytest.raises(ValueError, match='the first beat must ask the story question'):
        plan.plan(write(science_home / 'no-question', data))
    data = storyboard()
    data['beats'][1]['narration'] = 'The purpose here is a caveat: it is still a prediction. Next: test it in the lab.'
    with pytest.raises(ValueError, match='never announce the purpose'):
        plan.plan(write(science_home / 'agenda', data))


def test_a_film_may_ask_for_a_4k_picture(science_home):
    plan = scripts()['plan']
    data = storyboard()
    data['resolution'] = '4k'
    assert plan.plan(write(science_home / '4k', data))['status'] == 'passed'
    data['resolution'] = '8k'
    with pytest.raises(ValueError, match='resolution must be "1080p"'):
        plan.plan(write(science_home / '8k', data))


def test_a_small_molecule_carries_the_geometry_the_stage_draws(science_home, monkeypatch):
    timing = scripts()['timing']
    data = storyboard()
    data['structures'] = {'ligand': {'smiles': 'CCO'}}
    data['beats'][0]['shots'].append({'kind': 'structure', 'structure': 'ligand',
                                     'enter': {'type': 'cross_dissolve', 'on_word': 'far'}})
    path = write(science_home / 'model', data)
    (science_home / 'model' / 'speech').mkdir()
    for beat in ('B1', 'B2'):
        with wave.open(str(science_home / 'model' / 'speech' / f'{beat}.wav'), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
            audio.writeframes(b'\x00\x00' * 24000)
    monkeypatch.setattr(timing, 'master_audio', lambda *args: None)
    timing.build(path, 'ffmpeg')
    stage = json.loads((science_home / 'model' / 'stage.json').read_text())
    ligand = next(structure for structure in stage['structures'] if structure['ref'] == 'ligand')
    geometry = ligand['geometry']
    assert len(geometry['atoms']) == 3 == len(ligand['palettes']['cpk'])        # one colour per drawn atom
    assert len(geometry['bonds']) == 2 and all(len(bond) == 13 for bond in geometry['bonds'])   # each bond names its two atoms
    import chem
    import shapes
    explicit = science_home / 'model' / 'chem' / 'explicit.sdf'
    explicit.write_text(chem.block(chem.conformer('CCO', True)))
    with_hydrogens = shapes.build(explicit, hydrogens=True)                      # every atom of the file keeps its place
    assert len(with_hydrogens['atoms']) == 9 and {atom[4] for atom in with_hydrogens['atoms']} == {0, 2, 6}                                      # carbon, oxygen, hydrogen
    assert len(shapes.build(explicit)['atoms']) == 3                             # the opening draws heavy atoms only


def test_the_voice_hears_science_terms_spelled_the_way_an_expert_says_them():
    timing = scripts()['timing']
    spoken = timing.spoken_text({'narration': 'CRISPR-Cas9 cuts next to the PAM, with an IC50 of 40 nM.', 'say': {}})
    assert spoken.startswith('crisper-cas nine') and 'I C fifty' in spoken and 'nanomolar' in spoken
    kept = timing.spoken_text({'narration': 'Cas9 cut the site.', 'say': {'Cas9': 'case nine'}})
    assert kept == 'case nine cut the site.'                                 # the author's own respelling wins


def test_the_dashboard_zoom_hands_over_to_the_next_picture():
    timing = scripts()['timing']
    previous = {'id': 'B1.2', 'kind': 'dashboard', 'zoom': 'chart'}
    following = {'id': 'B2.1', 'number': 0, 'start': 4.0}
    cut = timing._transition(previous, following, {'transition_out': {'type': 'cross_dissolve'}}, {}, [])
    assert cut['type'] == 'handover' and cut['duration'] == 1.3        # the zoom into the card carries straight on
    plain = {**previous, 'zoom': None}
    assert timing._transition(plain, following, {'transition_out': {'type': 'cross_dissolve'}}, {}, [])['type'] == 'cross_dissolve'
    asked = timing._transition(plain, following, {'transition_out': {'type': 'push_through'}}, {}, [])
    assert asked['type'] == 'push_through'                             # a cut the author chose is kept


def test_a_4k_storyboard_is_rendered_at_twice_the_pixels(science_home, monkeypatch, capsys):
    from science_layer import explain_video_backend as backend
    storyboard = science_home / 'storyboard.json'
    storyboard.write_text(json.dumps({'protocol': 'sci-explainer/2', 'resolution': '4k'}))
    (science_home / 'stage.json').write_text(json.dumps({'duration': 3.0}))
    (science_home / 'captions.vtt').write_text('WEBVTT\n')
    calls = []
    monkeypatch.setattr(backend, 'prepare', lambda: Path('/render/python'))
    monkeypatch.setattr(backend, 'voice_python', lambda: Path('/voice/python'))
    monkeypatch.setattr(backend, 'voice_models', lambda: Path('/voice/models'))
    monkeypatch.setattr(backend, '_skill_script', lambda name: Path('/scripts') / name)
    monkeypatch.setattr(backend, '_skill_file', lambda relative: Path('/skill') / relative)
    monkeypatch.setattr(backend, 'contact_sheet', lambda *args: Path('/sheet.jpg'))
    monkeypatch.setattr(backend, 'video_tools', lambda: {'ffmpeg': Path('/ffmpeg'), 'node': Path('/node'), 'web': Path('/web'),
                                                           'browsers': Path('/browsers'), 'python': Path('/render/python')})
    monkeypatch.setattr(backend, '_run', lambda command, **options: json.dumps({'checks': {}}))
    monkeypatch.setattr(backend.subprocess, 'run', lambda command, **options: calls.append([str(c) for c in command])
                        or subprocess.CompletedProcess(command, 0, stdout='[stage +1.0s] wrote x.mp4 (1 frames, 9 ms per frame, 0 held frames reused)'))
    backend.film(storyboard, science_home / 'explainer.mp4')
    render = next(call for call in calls if call[1].endswith('stage.mjs'))
    assert '--4k' in render                                              # the stage is asked for the 4K picture


def test_an_invented_embryo_divides_on_its_words_and_says_it_is_invented(science_home, monkeypatch):
    plan, timing = scripts()['plan'], scripts()['timing']
    assert 'cells' in timing.scene_modules()
    data = storyboard()
    data['status'] = 'Illustrative model'
    data['beats'][0]['shots'] = [{'kind': 'cells', 'rounds': 2, 'on_words': ['better', 'scored']}]
    path = write(science_home / 'embryo', data)
    assert plan.plan(path)['status'] == 'passed'
    dishonest = storyboard()
    dishonest['beats'][0]['shots'] = [{'kind': 'cells', 'label': 'Mouse embryo, day two'}]
    with pytest.raises(ValueError, match='must say "illustrative" or "schematic"'):
        plan.plan(write(science_home / 'embryo-honest', dishonest))
    too_many = storyboard()
    too_many['beats'][0]['shots'] = [{'kind': 'cells', 'rounds': 6}]
    with pytest.raises(ValueError, match='rounds is a whole number from 1 to 4'):
        plan.plan(write(science_home / 'embryo-rounds', too_many))
    mismatch = storyboard()
    mismatch['beats'][0]['shots'] = [{'kind': 'cells', 'rounds': 3, 'on_words': ['better']}]
    with pytest.raises(ValueError, match='one word per division round, so 3 words'):
        plan.plan(write(science_home / 'embryo-words', mismatch))

    (science_home / 'embryo' / 'speech').mkdir()
    for beat in ('B1', 'B2'):
        with wave.open(str(science_home / 'embryo' / 'speech' / f'{beat}.wav'), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
            audio.writeframes(b'\x00\x00' * 24000 * 7)          # seven seconds a beat: room for two divisions
    monkeypatch.setattr(timing, 'master_audio', lambda *args: None)
    timing.build(path, 'ffmpeg')
    stage = json.loads((science_home / 'embryo' / 'stage.json').read_text())
    layer = stage['layers']['cells:B1.1']
    words = {word['w']: word for word in stage['beats'][0]['words']}
    assert layer['type'] == 'cells' and layer['label'] == 'Illustrative · schematic cleavage'
    assert [layer['divisions'][0], layer['divisions'][1]] == [words['better']['s'], words['scored']['s']]   # each round starts on its word
    assert stage['layers']['hl:B1']['type'] == 'headline'


def test_word_times_never_pile_onto_one_instant():
    timing = scripts()['timing']
    script = 'How does one cell become many An early embryo begins with the simplest arithmetic in biology it divides'.split()
    # a recogniser that invents a phrase first and stamps an instant in the middle
    heard = [('It', 0.0, 2.58), ('divides.', 2.58, 3.06), ('embryo', 3.12, 3.78), ('begins', 3.78, 4.1), ('with', 4.1, 4.48),
             ('the', 4.48, 4.66), ('simplest', 4.66, 5.22), ('arithmetic', 5.22, 6.04), ('in', 6.04, 6.38), ('biology', 6.4, 6.4),
             ('it', 7.72, 7.84), ('divides', 7.84, 8.3)]
    starts = [start for start, end in timing.match_words(script, heard, 9.24)]
    assert starts == sorted(starts) and starts[-1] > 8 and len(set(starts)) == len(starts)
