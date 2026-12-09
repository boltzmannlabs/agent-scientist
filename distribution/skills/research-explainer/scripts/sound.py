"""Cut sounds for a research explainer, synthesised here so nothing needs a licence.

    python sound.py <storyboard.json>

Reads narration.wav and stage.json beside the storyboard and writes mix.wav: the narration plus a
breath of air on the showy cuts, a light tick when a number lands, and a low swell under the end card.
Every sound stays far below the voice.
"""
from __future__ import annotations

import argparse
import json
import math
import wave
from pathlib import Path
from typing import Any

import numpy

RATE = 24000
LEVELS = {'whoosh': 10 ** (-24 / 20), 'tick': 10 ** (-31 / 20), 'swell': 10 ** (-23 / 20)}
AIR_CUTS = {'push_through', 'whip_pan', 'match_cut', 'rack_focus'}


def _read(path: Path) -> numpy.ndarray:
    with wave.open(str(path), 'rb') as audio:
        assert audio.getframerate() == RATE and audio.getnchannels() == 1, 'mix.wav expects 24 kHz mono narration'
        return numpy.frombuffer(audio.readframes(audio.getnframes()), dtype='<i2').astype('float32') / 32768.0


def _write(path: Path, samples: numpy.ndarray) -> None:
    pcm = (numpy.clip(samples, -1.0, 1.0) * 32767).astype('<i2').tobytes()
    with wave.open(str(path), 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(RATE)
        audio.writeframes(pcm)


def _band_noise(seconds: float, centre: float, width: float) -> numpy.ndarray:
    noise = numpy.random.default_rng(7).standard_normal(int(seconds * RATE))
    spectrum = numpy.fft.rfft(noise)
    frequency = numpy.fft.rfftfreq(len(noise), 1 / RATE)
    spectrum *= numpy.exp(-0.5 * ((frequency - centre) / width) ** 2)
    return numpy.fft.irfft(spectrum, n=len(noise)).astype('float32')


def whoosh() -> numpy.ndarray:
    """Filtered noise that peaks at the cut and dies away on both sides."""
    seconds = 0.6
    sound = _band_noise(seconds, 1100.0, 650.0)
    time = numpy.linspace(0.0, seconds, len(sound), dtype='float32')
    envelope = numpy.exp(-0.5 * ((time - seconds * 0.5) / 0.085) ** 2)
    return sound * envelope


def tick() -> numpy.ndarray:
    seconds = 0.07
    time = numpy.linspace(0.0, seconds, int(seconds * RATE), dtype='float32')
    return numpy.sin(2 * math.pi * 1900 * time) * numpy.exp(-time / 0.012)


def swell() -> numpy.ndarray:
    seconds = 2.4
    time = numpy.linspace(0.0, seconds, int(seconds * RATE), dtype='float32')
    tone = sum(numpy.sin(2 * math.pi * frequency * time) * weight
               for frequency, weight in ((110.0, 0.5), (165.0, 0.3), (220.0, 0.2)))
    envelope = numpy.minimum(time / 0.9, 1.0) * numpy.exp(-numpy.maximum(time - 0.9, 0.0) / 0.7)
    return tone * envelope


def build(storyboard_path: Path) -> dict[str, Any]:
    folder = storyboard_path.parent
    stage = json.loads((folder / 'stage.json').read_text(encoding='utf-8'))
    narration = _read(folder / 'narration.wav')
    bus = numpy.zeros(len(narration), dtype='float32')
    events = []

    def place(sound: numpy.ndarray, at: float, kind: str) -> None:
        start = int(max(0.0, at) * RATE)
        sound = sound[:max(0, len(bus) - start)]
        bus[start:start + len(sound)] += sound * LEVELS[kind] / (numpy.max(numpy.abs(sound)) or 1.0)
        events.append({'kind': kind, 'at': round(at, 3)})

    for cut in stage['transitions']:
        if cut['type'] in AIR_CUTS:
            place(whoosh(), cut['at'] - 0.3, 'whoosh')
    for cue in stage['cues']:
        if cue['action'] == 'count':
            place(tick(), cue['at'] + cue.get('within', 0.6), 'tick')
    for shot in stage['shots']:
        if shot['kind'] == 'end':
            place(swell(), shot['start'], 'swell')
    mix = narration + bus
    _write(folder / 'mix.wav', mix)
    peak = float(numpy.max(numpy.abs(mix))) if len(mix) else 0.0
    return {'events': events, 'seconds': round(len(mix) / RATE, 3), 'peak_dbfs': round(20 * math.log10(peak or 1e-9), 1),
            'mix': str(folder / 'mix.wav')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('storyboard', type=Path)
    arguments = parser.parse_args()
    print(json.dumps(build(arguments.storyboard.resolve(strict=True)), indent=2))
