"""Speak the beats of a storyboard with a local neural voice.

    python speech.py <storyboard.json> [--voice af_heart] [--speed 1.1]

Writes speech/<beat id>.wav (24 kHz mono PCM) and a receipt beside each file, so unchanged beats are
reused on a rerun. Only local engines are used and nothing is sent to a hosted service:

  kokoro-onnx  Kokoro-82M through ONNX (default). Needs the two model files in AGSCI_KOKORO_MODELS.
  kokoro       Kokoro-82M through torch.
  piper        Piper; needs downloaded voices in AGSCI_PIPER_VOICES.

"speak" entries in a beat respell identifiers for the voice ("H05L05": "H five L five").
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

from timing import spoken_text

RATE = 24000
DEFAULT_VOICE = {'kokoro-onnx': 'af_heart', 'kokoro': 'af_heart', 'piper': 'en_US-lessac-medium'}
DEFAULT_ENGINE = 'kokoro-onnx'
_MODELS: dict[str, Any] = {}


def engine() -> str:
    name = (os.environ.get('AGSCI_TTS_ENGINE') or DEFAULT_ENGINE).strip().lower()
    if name not in DEFAULT_VOICE:
        raise ValueError(f'unknown speech engine {name!r}; use one of {sorted(DEFAULT_VOICE)}')
    return name


def _write(path: Path, samples: Any, rate: int = RATE) -> None:
    import numpy
    data = numpy.clip(numpy.asarray(samples, dtype='float32'), -1.0, 1.0)
    pcm = (data * 32767).astype('<i2').tobytes()
    with wave.open(str(path), 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(pcm)
    if len(data) < RATE // 10:
        raise ValueError('the voice engine returned less than 0.1 s of audio')


def _speak_kokoro_onnx(text: str, target: Path, voice: str, speed: float) -> str:
    folder = Path(os.environ.get('AGSCI_KOKORO_MODELS') or '')
    model, voices = folder / 'kokoro-v1.0.onnx', folder / 'voices-v1.0.bin'
    if not model.is_file() or not voices.is_file():
        raise ValueError(f'the Kokoro model files are missing from {folder or "AGSCI_KOKORO_MODELS"}; '
                         'run prepare-video to download them')
    if 'onnx' not in _MODELS:
        from kokoro_onnx import Kokoro
        _MODELS['onnx'] = Kokoro(str(model), str(voices))
    samples, rate = _MODELS['onnx'].create(text, voice=voice, speed=speed, lang='en-gb' if voice.startswith('b') else 'en-us')
    _write(target, samples, int(rate))
    return 'kokoro-onnx'


def _speak_kokoro(text: str, target: Path, voice: str, speed: float) -> str:
    import torch
    from kokoro import KPipeline
    if 'torch' not in _MODELS:
        _MODELS['torch'] = KPipeline(lang_code='b' if voice.startswith('b') else 'a', repo_id='hexgrad/Kokoro-82M', device='cpu')
    chunks = [result.audio for result in _MODELS['torch'](text, voice=voice, speed=speed) if result.audio is not None]
    if not chunks:
        raise ValueError('the voice engine returned no audio')
    _write(target, torch.cat(chunks).cpu().numpy())
    return 'kokoro'


def _speak_piper(text: str, target: Path, voice: str, speed: float) -> str:
    data_dir = os.environ.get('AGSCI_PIPER_VOICES')
    if not data_dir or not Path(data_dir).is_dir():
        raise ValueError('piper needs AGSCI_PIPER_VOICES, a folder holding downloaded voice models')
    subprocess.run([sys.executable, '-m', 'piper', '-m', voice, '--data-dir', data_dir, '--no-normalize',
                    '-f', str(target)], input=text, text=True, check=True, capture_output=True, timeout=180)
    return 'piper'


SPEAKERS = {'kokoro-onnx': _speak_kokoro_onnx, 'kokoro': _speak_kokoro, 'piper': _speak_piper}


def synthesize(storyboard_path: Path, voice: str | None = None, speed: float = 1.1) -> dict[str, Any]:
    storyboard = json.loads(storyboard_path.read_text(encoding='utf-8'))
    name = engine()
    voice = voice or os.environ.get('AGSCI_TTS_VOICE') or DEFAULT_VOICE[name]
    if not 0.7 <= speed <= 1.5:
        raise ValueError('speed must be between 0.7 and 1.5')
    folder = storyboard_path.parent / 'speech'
    folder.mkdir(exist_ok=True)
    made, reused = [], []
    for beat in storyboard['beats']:
        text = spoken_text(beat).strip()
        identity = hashlib.sha256(json.dumps([text, name, voice, speed]).encode()).hexdigest()
        target, receipt = folder / f"{beat['id']}.wav", folder / f"{beat['id']}.speech.json"
        if target.is_file() and receipt.is_file():
            record = json.loads(receipt.read_text(encoding='utf-8'))
            if record.get('input_sha256') == identity and record.get('audio_sha256') == hashlib.sha256(target.read_bytes()).hexdigest():
                reused.append(beat['id'])
                continue
        SPEAKERS[name](text, target, voice, speed)
        record = {'provider': name, 'voice': voice, 'speed': speed, 'input_sha256': identity,
                  'audio_sha256': hashlib.sha256(target.read_bytes()).hexdigest()}
        receipt.write_text(json.dumps(record, indent=2), encoding='utf-8')
        made.append(beat['id'])
    return {'engine': name, 'voice': voice, 'speed': speed, 'spoken': made, 'reused': reused,
            'folder': str(folder)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('storyboard', type=Path)
    parser.add_argument('--voice')
    parser.add_argument('--speed', type=float, default=1.1)
    arguments = parser.parse_args()
    try:
        print(json.dumps(synthesize(arguments.storyboard.resolve(strict=True), arguments.voice, arguments.speed), indent=2))
    except (ValueError, OSError, KeyError, ImportError, subprocess.SubprocessError) as error:
        raise SystemExit('Speech failed: ' + str(error))
