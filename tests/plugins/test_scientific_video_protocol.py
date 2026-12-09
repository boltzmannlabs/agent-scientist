"""Protocol v3 keeps scientific video claims grounded and narration compact."""
import importlib.util
import json
from pathlib import Path

import pytest


def helpers():
    import science_layer
    root = Path(science_layer.__file__).resolve().parent.parent
    folder = root / 'skills/sci-distribution/research-explainer/scripts'
    loaded = {}
    for name in ('build_manifest', 'lint_explain_video'):
        spec = importlib.util.spec_from_file_location(name, folder / f'{name}.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        loaded[name] = module
    return loaded


def storyboard(claims):
    return {
        'protocol_version': 3,
        'scenes': [
            {
                'scene_id': 'S01', 'purpose': 'question_and_fold',
                'on_screen_headline': 'A predicted fold emerges',
                'narration': 'The generated sequence produces a predicted fold, giving us a structure to inspect before any biological conclusion is possible.',
                'visual': {'layout': 'single_focus', 'component': 'molstar', 'molstar_preset': 'global_secondary_structure'},
                'evidence': ['C001'], 'scientific_status': 'computational_prediction', 'transition': 'cut',
            },
            {
                'scene_id': 'S02', 'purpose': 'limitations_and_next_step',
                'on_screen_headline': 'Prediction guides the next test',
                'narration': 'The structure remains computational evidence; next, test the assembled candidate experimentally to measure binding and stability.',
                'visual': {'layout': 'dual_panel', 'component': 'next_step', 'molstar_preset': 'region_focus_zoom'},
                'evidence': ['C002'], 'scientific_status': 'recommended_next_step', 'transition': 'cross_dissolve',
            },
        ],
    }


def test_manifest_and_claims_are_written_from_evidence(science_home):
    modules = helpers()
    evidence = science_home / 'evidence.json'
    evidence.write_text(json.dumps({'request': 'Assess a protein fold', 'evidence': [
        {'source_file': 'prediction_result.json', 'text': '231 residues predicted by ESMFold'},
    ]}))
    manifest, claims = modules['build_manifest'].build(evidence)
    assert manifest['story_spine']['traveling_fact']
    assert claims['claims'][0]['value'] == '231'
    modules['build_manifest'].write(evidence, science_home)
    assert (science_home / 'case_study_manifest.json').is_file()
    assert (science_home / 'claims.json').is_file()


def test_manifest_detects_tabular_comparison_and_negative_result(science_home):
    modules = helpers()
    evidence = science_home / 'evidence.json'
    evidence.write_text(json.dumps({'request': 'Compare training benchmarks', 'evidence': [
        {'source_file': 'benchmark.csv', 'text': 'baseline accuracy 0.81 versus model accuracy 0.88'},
        {'source_file': 'verification.json', 'text': 'partial run: validation output missing'},
    ]}))
    manifest, claims = modules['build_manifest'].build(evidence)
    assert {'quantitative_tabular', 'comparative_ablation', 'negative_or_partial_result'} <= set(manifest['study_modality'])
    assert all({'label', 'value', 'unit', 'source_file', 'epistemic_status'} <= set(claim) for claim in claims['claims'])


def test_protocol_linter_accepts_compact_grounded_story(science_home):
    modules = helpers()
    (science_home / 'case_study_manifest.json').write_text(json.dumps({'study_modality': ['structural_3d'], 'story_spine': {'traveling_fact': 'A predicted fold is ready for testing.'}}))
    (science_home / 'claims.json').write_text(json.dumps({'claims': [
        {'claim_id': 'C001', 'label': 'residue_count', 'metric_name': 'residue_count', 'value': '231', 'unit': '', 'source_file': 'prediction_result.json', 'epistemic_status': 'computational_prediction'},
        {'claim_id': 'C002', 'label': 'next_step', 'metric_name': 'next_step', 'value': 'binding', 'unit': '', 'source_file': 'next-step', 'epistemic_status': 'next_step'},
    ]}))
    path = science_home / 'storyboard.json'
    path.write_text(json.dumps(storyboard([])))
    result = modules['lint_explain_video'].lint(path)
    assert result['target_duration_sec'] == 30
    assert result['status'] == 'passed'


def test_protocol_linter_rejects_duplicate_presets_and_unregistered_numbers(science_home):
    modules = helpers()
    (science_home / 'case_study_manifest.json').write_text(json.dumps({'study_modality': ['quantitative_tabular'], 'story_spine': {'traveling_fact': 'A result.'}}))
    (science_home / 'claims.json').write_text(json.dumps({'claims': [{'claim_id': 'C001', 'label': 'count', 'metric_name': 'count', 'value': '1', 'unit': '', 'source_file': 'x', 'epistemic_status': 'observed_data'}]}))
    data = storyboard([])
    data['scenes'][0]['narration'] = 'The result contains 999 residues and this number is not registered in the evidence ledger.'
    data['scenes'][1]['visual']['molstar_preset'] = 'global_secondary_structure'
    path = science_home / 'storyboard.json'
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match=r'duplicate Mol\* preset|unregistered number'):
        modules['lint_explain_video'].lint(path)
