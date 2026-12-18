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
LEVELS = {'whoosh': 10 ** (-24 / 20), 'tick': 10 ** (-31 / 20), 'swell': 10 ** (-23 / 20),
           'card': 10 ** (-29 / 20), 'pad': 10 ** (-33 / 20)}
LONG = {'5m', '10m'}          # presets that carry a music bed
AIR_CUTS = {'push_through', 'whip_pan', 'match_cut', 'rack_focus', 'handover'}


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


def pad(seconds: float) -> numpy.ndarray:
    """A low sustained chord that breathes slowly: the bed of a long film, faded in and out."""
    time = numpy.linspace(0.0, seconds, int(seconds * RATE), dtype='float32')
    tone = numpy.zeros_like(time)
    for frequency, weight, breathing in ((55.0, 0.42, 0.050), (82.5, 0.26, 0.071), (110.0, 0.18, 0.093), (164.8, 0.14, 0.061)):
        tone += numpy.sin(2 * math.pi * frequency * time) * weight * (0.8 + 0.2 * numpy.sin(2 * math.pi * breathing * time))
    tone += _band_noise(seconds, 420.0, 260.0)[:len(time)] * 0.05
    edge = numpy.minimum(time / 2.0, 1.0) * numpy.clip((seconds - time) / 2.5, 0.0, 1.0)
    return tone * edge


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
        if shot['kind'] == 'statement':                 # a card between chapters gets a softer swell
            place(swell(), shot['start'], 'card')
    storyboard = json.loads((folder / 'storyboard.json').read_text(encoding='utf-8'))
    if storyboard.get('preset') in LONG or storyboard.get('music') is True:
        place(pad(len(bus) / RATE), 0.0, 'pad')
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
