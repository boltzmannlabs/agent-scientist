"""The pose scene pack: a ligand inside its pocket in 3D, with every contact read from a file."""
import importlib
import json
from pathlib import Path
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
    return {name: importlib.import_module(name) for name in ('plan', 'timing')}


# a pocket of two residues and one ligand: methionine 769 touches the ligand, alanine 770 is far away
COMPLEX = """ATOM      1  N   MET A 769      10.000  10.000  10.000  1.00  0.00           N
ATOM      2  CA  MET A 769      11.500  10.200  10.100  1.00  0.00           C
ATOM      3  C   MET A 769      11.800  11.600   9.700  1.00  0.00           C
ATOM      4  O   MET A 769      11.100  12.200   8.900  1.00  0.00           O
ATOM      5  N   ALA A 770      40.000  10.000  10.000  1.00  0.00           N
ATOM      6  CA  ALA A 770      41.400  10.300  10.400  1.00  0.00           C
HETATM    7  C1  LIG A 900      12.600  11.000  10.500  1.00  0.00           C
HETATM    8  N1  LIG A 900      13.900  11.200  10.600  1.00  0.00           N
HETATM    9  O1  LIG A 900      12.300  12.200   9.600  1.00  0.00           O
END
"""
CONTACTS = 'ligand: residues within 4 A: MET769.A\n'


def pose_shot(**changes):
    shot = {'kind': 'pose', 'complex': 'pocket.pdb', 'ligand': {'label': 'the probe', 'chain': 'A', 'residue': 'LIG'},
            'contacts': [{'name': 'MET769', 'chain': 'A', 'claim': 'contact_met769'}],
            'camera': [[0, {'angle': -20, 'zoom': 4, 'slide': 1}], [1, {'angle': 15, 'zoom': 4.6, 'slide': 1}]],
            'note': 'contacts within 4 A'}
    shot.update(changes)
    return shot


def storyboard(**changes):
    data = {
        'protocol': 'sci-explainer/2', 'preset': '15s', 'style': 'documentary',
        'story': {'question': 'Which residue touches the ligand?', 'stakes': 'A missed contact misleads the design.',
                  'travelling_fact': 'Methionine 769 touches the ligand.',
                  'conclusion': 'A methionine holds the ligand, and nothing was measured here.',
                  'next_step': 'Measure the binding in the lab.'},
        'beats': [
            {'id': 'B1', 'function': 'hook',
             'narration': 'Which residue touches the ligand? Methionine MET769 sits at its edge.',
             'say': {'MET769': 'seven six nine'}, 'claims': ['contact_met769'],
             'headline': 'One residue at the edge', 'shots': [pose_shot()], 'transition_out': {'type': 'cross_dissolve'},
             'cues': [{'on_word': 'Methionine', 'action': 'show', 'target': 'the probe/MET769.A'}]},
            {'id': 'B2', 'function': 'limit_next',
             'narration': 'One frozen pose is not a measurement, and a picture cannot give a strength. Next: measure the binding in the lab.',
             'claims': ['limit', 'next'], 'headline': 'A pose, not a measurement',
             'shots': [{'kind': 'statement', 'text': 'Drawn, not measured'}]},
        ],
    }
    data.update(changes)
    return data


def ledger(**extra):
    claims = [
        {'id': 'contact_met769', 'label': 'residues the ligand touches', 'value': 'MET769.A',
         'source_file': 'contacts.txt', 'locator': r'text:(MET769\.A)', 'epistemic_status': 'observed'},
        {'id': 'limit', 'label': 'a pose is not a measurement', 'value': 'measurement',
         'source_file': 'contacts.txt', 'epistemic_status': 'limitation'},
        {'id': 'next', 'label': 'measure the binding', 'value': 'lab', 'source_file': 'contacts.txt',
         'epistemic_status': 'next_step'},
    ]
    for claim in extra.get('claims', []):
        claims.append(claim)
    return {'claims': claims}


def write(folder: Path, data, claims=None, complex=COMPLEX):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'pocket.pdb').write_text(complex)
    (folder / 'contacts.txt').write_text(CONTACTS)
    (folder / 'claims.json').write_text(json.dumps(claims or ledger()))
    path = folder / 'storyboard.json'
    path.write_text(json.dumps(data))
    return path


def test_the_pose_gate_reads_the_complex_and_the_contacts_from_files(science_home):
    plan, timing = scripts()['plan'], scripts()['timing']
    assert 'pose' in timing.scene_modules()
    assert plan.plan(write(science_home / 'pose', storyboard()))['status'] == 'passed'

    missing = write(science_home / 'missing', storyboard())
    missing.with_name('pocket.pdb').unlink()
    with pytest.raises(ValueError, match='complex file not found'):
        plan.plan(missing)

    far = storyboard()
    far['beats'][0]['shots'][0]['contacts'] = [{'name': 'ALA770', 'chain': 'A', 'claim': 'contact_ala770'}]
    with pytest.raises(ValueError, match='contact ALA770.A has no atom within 6 A of the ligand'):
        plan.plan(write(science_home / 'far', far, ledger(claims=[
            {'id': 'contact_ala770', 'label': 'residue', 'value': 'ALA770.A', 'source_file': 'contacts.txt',
             'locator': r'text:(ALA770\.A)', 'epistemic_status': 'observed'}])))

    ungrounded = storyboard()
    ungrounded['beats'][0]['shots'][0]['contacts'] = [{'name': 'MET769', 'chain': 'A'}]
    with pytest.raises(ValueError, match='contact MET769.A takes its contact from a claim'):
        plan.plan(write(science_home / 'ungrounded', ungrounded))

    wrong_chain = storyboard()
    wrong_chain['beats'][0]['shots'][0]['ligand']['chain'] = 'B'
    with pytest.raises(ValueError, match="the ligand chain 'B' is not in the complex"):
        plan.plan(write(science_home / 'chain', wrong_chain))

    still = storyboard()
    still['beats'][0]['shots'][0]['camera'] = [[0, {'angle': 0, 'zoom': 4, 'slide': 1}], [1, {'angle': 2, 'zoom': 4, 'slide': 1}]]
    with pytest.raises(ValueError, match='the camera must move between its first and last key'):
        plan.plan(write(science_home / 'still', still))


def test_the_pose_timeline_lights_each_residue_on_its_word_in_spoken_order(science_home, monkeypatch):
    timing = scripts()['timing']
    data = storyboard()
    shot = data['beats'][0]['shots'][0]
    shot['contacts'] = [{'name': 'MET769', 'chain': 'A', 'claim': 'contact_met769'},
                        {'name': 'ALA770', 'chain': 'A', 'claim': 'contact_ala770'}]
    shot['camera'] = shot['camera'][:1] + [[1, {'angle': 15, 'zoom': 4.6, 'slide': 1}]]
    # alanine is spoken before methionine although it is listed second: it must light first
    data['beats'][0]['cues'] = [{'on_word': 'Methionine', 'action': 'show', 'target': 'the probe/ALA770.A'},
                                {'on_word': 'sits', 'action': 'show', 'target': 'the probe/MET769.A'}]
    path = write(science_home / 'timeline', data, ledger(claims=[
        {'id': 'contact_ala770', 'label': 'residue', 'value': 'ALA770.A', 'source_file': 'contacts.txt',
         'locator': r'text:(ALA770\.A)', 'epistemic_status': 'observed'}]))
    (science_home / 'timeline' / 'pocket.pdb').write_text(COMPLEX.replace('40.000', '13.000').replace('41.400', '14.200'))
    claims = json.loads(path.with_name('claims.json').read_text())
    claims['claims'][1]['label'] = 'residue near the ligand'
    path.with_name('claims.json').write_text(json.dumps(claims))
    (science_home / 'timeline' / 'speech').mkdir()
    for beat in ('B1', 'B2'):
        with wave.open(str(science_home / 'timeline' / 'speech' / f'{beat}.wav'), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
            audio.writeframes(b'\x00\x00' * 24000)
    monkeypatch.setattr(timing, 'master_audio', lambda *args: None)
    timing.build(path, 'ffmpeg')
    stage = json.loads((science_home / 'timeline' / 'stage.json').read_text())

    entry = next(structure for structure in stage['structures'] if structure.get('pose'))
    assert entry['file'].endswith('pocket.pdb') and set(entry['focus']) == {'ligand', 'pocket'}
    panel = stage['layers']['pose:B1.1']
    assert panel['type'] == 'pose' and [contact['id'] for contact in panel['contacts']] == ['MET769.A', 'ALA770.A']
    assert stage['layers']['hl:B1']['type'] == 'headline'                      # the headline sits over the pocket as usual
    lit = [cue for cue in stage['cues'] if cue['action'] == 'palette']
    assert [cue['value'] for cue in lit] == ['lit1', 'lit2']                   # in the order they are spoken
    assert entry['residuePalettes']['lit2'] == {'default': entry['residuePalettes']['plain']['default'],
                                               'ALA770.A': list(timing.scene_modules()['pose'].ACCENT),
                                               'MET769.A': list(timing.scene_modules()['pose'].ACCENT)}
    assert entry['residuePalettes']['lit1']['ALA770.A'] == list(timing.scene_modules()['pose'].ACCENT)
    assert 'MET769.A' not in entry['residuePalettes']['lit1']
