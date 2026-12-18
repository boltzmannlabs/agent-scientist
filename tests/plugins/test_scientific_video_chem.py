"""Small molecules in research explainers: 2D drawings, 3D conformers, per-atom palettes, and the
scheme and table shots built on them. The chemistry tests need RDKit and skip where it is absent;
the gate and table tests run everywhere."""
import importlib
import json
from pathlib import Path
import sys

import pytest


def scripts():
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
    return root


def load(name):
    folder = scripts()
    spec = importlib.util.spec_from_file_location(f'sci_video_{name}', folder / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module            # timing and speech import their siblings by name
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def chem():
    pytest.importorskip('rdkit', reason='the render environment gains RDKit through prepare-video')
    return load('chem')


def test_drawings_are_made_for_the_dark_stage_and_highlight_the_named_atoms(chem):
    import base64
    import re
    svg = base64.b64decode(chem.depict('CC(=O)Nc1ccc(O)cc1', 'NC=O').split(',', 1)[1]).decode()
    assert svg.lstrip().startswith("<?xml") and '<svg' in svg
    black = re.findall(r'.{0,60}#000000.{0,20}', svg, flags=re.I)
    assert not black, black
    assert re.search(chem.ACCENT_2D, svg, flags=re.I) and chem.INK in svg
    plain = base64.b64decode(chem.depict('CC(=O)Nc1ccc(O)cc1').split(',', 1)[1]).decode()
    assert not re.search(chem.ACCENT_2D, plain, flags=re.I)


def test_conformers_are_deterministic_and_3d(chem):
    first, second = chem.conformer('CC(=O)Nc1ccc(O)cc1'), chem.conformer('CC(=O)Nc1ccc(O)cc1')
    def coordinates(mol):
        conformer = mol.GetConformer()
        return [tuple(round(v, 4) for v in conformer.GetAtomPosition(atom.GetIdx())) for atom in mol.GetAtoms()]
    a, b = coordinates(first), coordinates(second)
    assert a == b and len(a) == 11
    assert len({pos[2] for pos in a}) > 1                 # not flat


def test_each_highlight_becomes_a_palette_and_a_camera_point(chem):
    mol = chem.conformer('CC(=O)Nc1ccc(O)cc1')
    palettes = chem.palettes(mol, {'amide': 'NC=O', 'tracked': '[!#1]'})
    assert [len(colours) for colours in palettes.values()] == [11] * 4
    assert sum(colours == list(chem.ACCENT) for colours in palettes['amide']) == 3
    assert all(colours == list(chem.ACCENT) for colours in palettes['tracked'])
    assert [round(v, 2) for v in chem.focus_points(mol, {'amide': 'NC=O'})['amide']] != [0.0, 0.0, 0.0]
    assert sorted(item['label'] for item in chem.legend(mol)) == ['Carbon', 'Nitrogen', 'Oxygen']


def test_a_pair_of_reactants_joins_into_one_object(chem):
    pair = chem.join(chem.conformer('Nc1ccc(O)cc1'), chem.conformer('C=C(C)OC(C)=O'))
    assert pair.GetNumAtoms() == 7 + 8
    left = chem.focus_points(pair, {'amine': '[NX3;H2]'})['amine']
    right = chem.focus_points(pair, {'acetyl': 'CC(=O)O'})['acetyl']
    assert left[0] < 0 < right[0]
    assert '$$$$' in chem.block(pair)


def test_invalid_smiles_and_highlights_are_named_in_the_error(chem):
    with pytest.raises(ValueError, match='not a valid SMILES'):
        chem.parse('CC(C)(=O)not-a-smiles')
    with pytest.raises(ValueError, match='matches nothing'):
        chem._match(chem.parse('CCO'), '[Au]')


def test_gate_checks_small_molecules_schemes_and_tables(tmp_path):
    pytest.importorskip('rdkit', reason='the render environment gains RDKit through prepare-video')
    plan = load('plan')
    claims = {'claims': [
        {'id': 'score', 'label': 'score', 'value': 0.9, 'source_file': 'scores.csv', 'locator': 'csv:model=lead:score', 'epistemic_status': 'predicted'},
        {'id': 'caveat', 'label': 'caveat', 'value': 'predicted', 'source_file': 'scores.csv', 'epistemic_status': 'limitation'},
        {'id': 'next', 'label': 'next', 'value': 'bench', 'source_file': 'scores.csv', 'epistemic_status': 'next_step'},
        {'id': 'yield', 'label': 'yield', 'value': 64.4, 'show': '64', 'source_file': 'scores.csv', 'locator': 'csv:model=lead:yield', 'epistemic_status': 'predicted'},
    ]}
    (tmp_path / 'scores.csv').write_text('model,score,yield\nlead,0.9,64.4\n')
    good = {
        'protocol': 'sci-explainer/2', 'preset': '15s', 'style': 'documentary',
        'story': {'question': 'Which candidate wins?', 'stakes': 'A close call needs more tests.',
                  'travelling_fact': 'One candidate stands apart.', 'conclusion': 'One candidate stands apart.',
                  'next_step': 'Test the lead at the bench.'},
        'structures': {'product': {'smiles': 'CC(=O)Nc1ccc(O)cc1', 'highlights': {'amide': 'NC=O'}}},
        'charts': {'rank': {'title': 'Ranking', 'rows': [{'label': 'Lead', 'claim': 'score', 'smiles': 'CCO'}]}},
        'beats': [
            {'id': 'B1', 'function': 'hook',
             'narration': 'Could a model pick the better product? One candidate scored far above the rest.',
             'claims': ['score'], 'headline': 'One candidate stands apart',
             'shots': [{'kind': 'scheme',
                        'reactants': [{'smiles': 'Nc1ccc(O)cc1', 'label': 'aminophenol'}],
                        'product': {'smiles': 'CC(=O)Nc1ccc(O)cc1', 'label': 'paracetamol', 'highlight': 'NC=O'}},
                       {'kind': 'chart', 'chart': 'rank', 'enter': {'type': 'hard_cut', 'on_word': 'scored'}}],
             'transition_out': {'type': 'cross_dissolve'}},
            {'id': 'B2', 'function': 'limit_next',
             'narration': 'It is still a prediction, not a measured result. Next: test it in the lab.',
             'claims': ['caveat', 'next'], 'headline': 'A prediction, not a result',
             'shots': [{'kind': 'table', 'columns': ['Solvent', 'Yield'],
                        'rows': [{'cells': ['THF', '64 %'], 'lead': True}]}]},
        ],
    }
    (tmp_path / 'claims.json').write_text(json.dumps(claims))
    path = tmp_path / 'storyboard.json'

    def rejected(change, reason):
        data = json.loads(json.dumps(good))
        change(data)
        path.write_text(json.dumps(data))
        with pytest.raises(ValueError, match=reason):
            plan.plan(path)

    path.write_text(json.dumps(good))
    assert plan.plan(path)['status'] == 'passed'
    rejected(lambda d: d['structures']['product'].__setitem__('smiles', 'C1CC'), 'not a valid SMILES')
    rejected(lambda d: d['structures']['product']['highlights'].__setitem__('amide', '[Au]'), 'matches nothing')
    rejected(lambda d: d['beats'][0]['shots'][0]['product'].__setitem__('highlight', 'CCCCCCCC'), 'product highlight')
    rejected(lambda d: d['beats'][0]['shots'][0].pop('product'), 'one to three reactants and a product')
    rejected(lambda d: d['beats'][1]['shots'][0]['rows'][0]['cells'].__setitem__(1, '65 %'), 'table number 65')


def test_timeline_builds_small_molecule_layers(tmp_path):
    pytest.importorskip('rdkit', reason='the render environment gains RDKit through prepare-video')
    timing = load('timing')
    import wave
    data = {
        'protocol': 'sci-explainer/2', 'preset': '15s', 'style': 'documentary',
        'story': {'question': 'Which candidate wins?', 'stakes': 'x', 'travelling_fact': 'One candidate stands apart.',
                  'conclusion': 'It is still a prediction.', 'next_step': 'Bench.'},
        'structures': {'product': {'smiles': 'CC(=O)Nc1ccc(O)cc1', 'highlights': {'amide': 'NC=O'}}},
        'charts': {'rank': {'title': 'Ranking', 'rows': [{'label': 'Lead', 'claim': 'score', 'smiles': 'CCO'}]}},
        'beats': [
            {'id': 'B1', 'function': 'hook',
             'narration': 'Could a model pick the better product? One candidate scored far above the rest.',
             'shots': [{'kind': 'scheme', 'reactants': [{'smiles': 'Nc1ccc(O)cc1', 'label': 'aminophenol'}],
                        'product': {'smiles': 'CC(=O)Nc1ccc(O)cc1', 'label': 'paracetamol', 'highlight': 'NC=O'}},
                       {'kind': 'structure', 'structure': 'product', 'focus': 'amide',
                        'enter': {'type': 'push_through', 'on_word': 'scored'},
                        'camera': [[0, {'angle': 0, 'zoom': 1}], [1, {'angle': 40, 'zoom': 1.2}]]},
                       {'kind': 'chart', 'chart': 'rank', 'enter': {'type': 'hard_cut', 'on_word': 'rest'}}],
             'transition_out': {'type': 'cross_dissolve'}},
            {'id': 'B2', 'function': 'limit_next', 'narration': 'It is still a prediction. Next: test it in the lab.',
             'shots': [{'kind': 'table', 'columns': ['Solvent', 'Yield'], 'rows': [{'cells': ['THF', '64 %'], 'lead': True}]}]},
        ],
    }
    (tmp_path / 'claims.json').write_text(json.dumps({'claims': [
        {'id': 'score', 'value': 0.9, 'source_file': 'scores.csv', 'locator': 'csv:row[1]:score', 'epistemic_status': 'predicted'}]}))
    (tmp_path / 'scores.csv').write_text('model,score\nlead,0.9\n')
    (tmp_path / 'speech').mkdir()
    for beat in ('B1', 'B2'):
        with wave.open(str(tmp_path / 'speech' / f'{beat}.wav'), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
            audio.writeframes(b'\x00\x00' * 72000)        # three seconds, so the shots have room
    path = tmp_path / 'storyboard.json'
    path.write_text(json.dumps(data))
    timing.master_audio = lambda *args: None
    timing.build(path, 'ffmpeg')
    stage = json.loads((tmp_path / 'stage.json').read_text())
    product = stage['structures'][0]
    assert product['style'] == 'ball_and_stick' and product['format'] == 'sdf' and (tmp_path / 'chem' / 'product.sdf').is_file()
    assert set(product['palettes']) == {'cpk', 'muted', 'amide'} and product['zoomFit'] == 1.8 and 'amide' in product['focus']
    scheme = stage['layers']['scheme:B1']
    assert [compound['label'] for compound in scheme['compounds']] == ['aminophenol', 'paracetamol']
    assert all(compound['image'].startswith('data:image/svg+xml;base64,') for compound in scheme['compounds'])
    assert stage['layers']['chart:rank']['chart']['rows'][0]['image'].startswith('data:image/svg+xml;base64,')
    assert [shot['kind'] for shot in stage['shots']] == ['scheme', 'structure', 'chart', 'table', 'end']
    assert [cut['type'] for cut in stage['transitions']] == ['push_through', 'hard_cut', 'cross_dissolve', 'cross_dissolve']
    assert stage['layers']['end:B2']['text'] == 'It is still a prediction.' and stage['end_hold'] == 1.0
    focus = next(layer for layer in stage['shots'][1]['layers'] if layer['type'] == 'structure')
    assert focus['focus'] == 'amide'
