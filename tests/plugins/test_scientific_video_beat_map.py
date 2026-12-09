"""Beat maps are derived from real scene audio and preserve metric timing."""
import importlib.util
import json
import wave
from pathlib import Path


def beat_module():
    import science_layer
    root = Path(science_layer.__file__).resolve().parent.parent
    path = root / 'skills/sci-distribution/research-explainer/scripts/beat_map.py'
    spec = importlib.util.spec_from_file_location('research_video_beat_map', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def test_beat_map_records_scene_and_metric_timestamps(science_home):
    module = beat_module()
    for name in ('one.wav', 'two.wav'):
        with wave.open(str(science_home / name), 'wb') as audio:
            audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(8000); audio.writeframes(b'\x00\x00' * 8000)
    storyboard = science_home / 'storyboard.json'
    storyboard.write_text(json.dumps({'scenes': [
        {'scene_id': 'S01', 'audio': 'one.wav', 'narration': 'The chain contains 121 residues.'},
        {'scene_id': 'S02', 'audio': 'two.wav', 'narration': 'Confidence reaches 0.97.'},
    ]}))
    result = module.build(storyboard)
    assert result['scenes'][1]['start_sec'] == 1.35
    assert {item['keyword'] for item in result['metric_beats']} == {'121', '0.97'}
    assert result['alignment'] == 'deterministic_word_distribution'
