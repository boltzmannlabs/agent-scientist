"""Turn a planned storyboard and its spoken beats into one timeline.

Builds the master narration, aligns every script word to the audio, and resolves the storyboard
into the exact stage configuration the renderer executes: shot times, cuts, cues and captions.
Every picture change is pinned to a spoken word here, before a single frame is rendered.

    python timing.py <storyboard.json>

Reads  speech/<beat id>.wav beside the storyboard (written by speech.py).
Writes narration.wav, captions.vtt, stage.json and timeline.json beside the storyboard.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import tempfile
import wave
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import pronounce

LEAD = 0.25            # the picture leads the word it belongs to
GAP = 0.30             # silence between beats
LOUDNESS = 'loudnorm=I=-15:TP=-1.5:LRA=11'
WORD = re.compile(r"[\w’'-]+", re.UNICODE)
BAR_WITHIN = 0.6


def words_of(text: str) -> list[str]:
    return WORD.findall(text or '')


def spoken_text(beat: dict[str, Any]) -> str:
    """The narration as the voice engine sees it: the beat's "say" respellings first, then the
    automatic respellings of science terms (pronounce.py), so CRISPR is said as "crisper"."""
    import pronounce
    return pronounce.spoken(str(beat.get('narration') or ''), beat.get('say') or {})


def wav_duration(path: Path) -> float:
    with wave.open(str(path), 'rb') as audio:
        return audio.getnframes() / audio.getframerate()


# ------------------------------------------------------------------- alignment

def _norm(token: str) -> str:
    return re.sub(r'[^a-z0-9]', '', token.lower())


def _ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio() if a and b else 0.0


def place_words(script: list[str], heard: list[tuple[str, float, float]], total: float) -> list[tuple[float, float] | None]:
    """Where the recogniser heard each script word: (start, end), or None where it could not place it.

    The recogniser may merge, split or rename words, so matching is sequential and fuzzy. It also
    sometimes stamps a run of words with one instant, hears them out of order, or invents a phrase
    (it may "hear" the end of a sentence before the start). Such stamps would pile several words
    onto one moment, so they are dropped and the words are interpolated later between the stamps
    that can be trusted.
    """
    found: list[tuple[float, float] | None] = [None] * len(script)
    cursor = 0
    for index, word in enumerate(script):
        target = _norm(word)
        if not target:
            continue
        for span in (1, 2, 3):
            if cursor + span > len(heard):
                break
            joined = ''.join(_norm(h[0]) for h in heard[cursor:cursor + span])
            if joined == target or _ratio(joined, target) >= 0.75:
                found[index] = (heard[cursor][1], heard[cursor + span - 1][2])
                cursor += span
                break
        else:
            if cursor + 1 < len(heard) and _ratio(_norm(heard[cursor + 1][0]), target) >= 0.75:
                cursor += 1
                found[index] = (heard[cursor][1], heard[cursor][2])
                cursor += 1
    previous_end = -1.0
    for index, stamp in enumerate(found):
        if stamp is None:
            continue
        start, end = stamp
        # an instant, earlier than the word before it, or nowhere near its own place in the beat
        # (speech runs at a roughly even pace, so the fourth quarter of the words is not heard first)
        if (end - start < 0.02 or start < previous_end - 0.05
                or abs(start / max(total, 1e-6) - index / max(len(script), 1)) > 0.5):
            found[index] = None
            continue
        previous_end = end
    return found


def match_words(script: list[str], heard: list[tuple[str, float, float]], total: float) -> list[tuple[float, float]]:
    """Times of every script word: where the recogniser placed them, the others interpolated between."""
    found = place_words(script, heard, total)
    index = 0
    while index < len(script):
        if found[index] is not None:
            index += 1
            continue
        end = index
        while end < len(script) and found[end] is None:
            end += 1
        start_time = found[index - 1][1] if index > 0 else 0.0
        end_time = found[end][0] if end < len(script) else total
        weights = [max(1, len(script[i])) for i in range(index, end)]
        running = start_time
        for offset, weight in enumerate(weights):
            step = (end_time - start_time) * weight / sum(weights)
            found[index + offset] = (running, running + step)
            running += step
        index = end
    return [f for f in found if f is not None]


def align_beat(wav: Path, expanded: list[str]) -> tuple[list[tuple[float, float]], str]:
    """Start and end of each expanded word inside the beat's audio, plus how they were found."""
    total = wav_duration(wav)
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return _spread(expanded, total), 'estimated (faster-whisper is not installed)'
    try:
        model = WhisperModel(os.environ.get('AGSCI_WHISPER_MODEL', 'base'), device='cpu', compute_type='int8')
        segments, _ = model.transcribe(str(wav), word_timestamps=True, language='en', beam_size=5,
                                       initial_prompt=' '.join(expanded), condition_on_previous_text=False,
                                       vad_filter=False)
        heard = [(w.word.strip(), float(w.start), float(w.end)) for segment in segments for w in (segment.words or [])]
    except Exception as error:  # a recogniser failure must not stop the video; it is reported instead
        return _spread(expanded, total), f'estimated (recogniser failed: {str(error)[:120]})'
    if len(heard) < len(expanded) * 0.5:
        return _spread(expanded, total), 'estimated (recogniser returned too little)'
    return match_words(expanded, heard, total), 'aligned'


def _spread(expanded: list[str], total: float) -> list[tuple[float, float]]:
    weights = [max(1, len(w)) for w in expanded] or [1]
    running = 0.0
    out = []
    for weight in weights:
        step = total * weight / sum(weights)
        out.append((running, running + step))
        running += step
    return out


def beat_words(beat: dict[str, Any], start: float, wav: Path) -> list[dict[str, Any]]:
    """Original narration words with absolute times; a respelled word spans all its spoken parts."""
    original = words_of(str(beat.get('narration') or ''))
    expanded = words_of(spoken_text(beat))
    groups: list[list[int]] = []
    position = 0
    for word in original:
        spoken = words_of(pronounce.spoken((beat.get('say') or {}).get(word, word)))
        groups.append(list(range(position, position + len(spoken))))
        position += len(spoken)
    if position != len(expanded):   # a respelling overlapped another; fall back to the original words
        expanded, groups = original, [[i] for i in range(len(original))]
    times, quality = align_beat(wav, expanded)
    words = [{'w': word, 's': round(start + times[g[0]][0], 3), 'e': round(start + times[g[-1]][1], 3)}
             for word, g in zip(original, groups)]
    return words, quality


CAPTION_TOKEN = re.compile(r"[\w’'-]+[.,;:!?…]*", re.UNICODE)
CAPTION_LIMIT = 46


def _break(tokens: list[str], limit: int) -> list[list[str]]:
    """Break a sentence into lines of at most `limit` characters, as even as possible."""
    size = len(tokens)
    best: list[tuple[float, int]] = [(0.0, 0)] * (size + 1)
    for end in range(1, size + 1):
        options = []
        for start in range(end - 1, -1, -1):
            span = len(' '.join(tokens[start:end]))
            if span > limit:
                break
            options.append((best[start][0] + (limit - span) ** 2, start))
        best[end] = min(options) if options else (best[end - 1][0] + limit ** 2, end - 1)
    lines, end = [], size
    while end > 0:
        start = best[end][1]
        lines.append(tokens[start:end])
        end = start
    return lines[::-1]


def caption_lines(words: list[dict[str, Any]], narration: str) -> list[dict[str, Any]]:
    """Caption lines from the spoken words: one sentence at a time, split evenly when it is long.

    Words keep their punctuation. Each line carries the sentence it belongs to, so the stage can show
    a sentence as two lines and slide long sentences upward as they are spoken.
    """
    tokens = CAPTION_TOKEN.findall(narration)
    if len(tokens) != len(words):
        tokens = [w['w'] for w in words]
    boundaries, start = [], 0
    for index, token in enumerate(tokens):
        if re.search(r'[.!?]$', token) or index == len(tokens) - 1:
            boundaries.append((start, index + 1))
            start = index + 1
    shown = [{'w': token, 's': word['s'], 'e': word['e']} for token, word in zip(tokens, words)]
    lines = []
    for group, (first, last) in enumerate(boundaries):
        pieces = _break(tokens[first:last], CAPTION_LIMIT)
        position = first
        for index, piece in enumerate(pieces):
            span = shown[position:position + len(piece)]
            lines.append({'text': ' '.join(piece), 'words': span, 'start': span[0]['s'], 'end': span[-1]['e'],
                          'group': group, 'index': index, 'size': len(pieces)})
            position += len(piece)
    return lines


# --------------------------------------------------------------------- audio

def master_audio(wavs: list[Path], gaps: list[float], tail: float, target: Path, ffmpeg: str) -> None:
    """Concatenate the beats with their pauses and normalise loudness in two passes."""
    with tempfile.TemporaryDirectory(prefix='sci-video-audio-') as temp:
        temp_path = Path(temp)
        raw = temp_path / 'raw.wav'
        parts, listing = [], []
        for index, wav in enumerate(wavs):
            parts.append(wav)
            silence = temp_path / f'silence-{index}.wav'
            seconds = gaps[index] if index < len(gaps) else 0.0
            subprocess.run([ffmpeg, '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono', '-t', f'{seconds:.3f}',
                            '-c:a', 'pcm_s16le', '-y', str(silence)], check=True)
            listing += [wav, silence]
        tail_wav = temp_path / 'tail.wav'
        subprocess.run([ffmpeg, '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono', '-t', f'{tail:.3f}',
                        '-c:a', 'pcm_s16le', '-y', str(tail_wav)], check=True)
        listing.append(tail_wav)
        concat = temp_path / 'list.txt'
        concat.write_text(''.join(f"file '{p}'\n" for p in listing), encoding='utf-8')
        subprocess.run([ffmpeg, '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(concat), '-ar', '24000', '-ac', '1',
                        '-c:a', 'pcm_s16le', '-y', str(raw)], check=True)
        measured = subprocess.run([ffmpeg, '-hide_banner', '-i', str(raw), '-af', LOUDNESS + ':print_format=json',
                                   '-f', 'null', '-'], capture_output=True, text=True, check=True).stderr
        block = measured[measured.rfind('{'):measured.rfind('}') + 1]
        values = json.loads(block)
        filters = (f'{LOUDNESS}:measured_I={values["input_i"]}:measured_TP={values["input_tp"]}'
                   f':measured_LRA={values["input_lra"]}:measured_thresh={values["input_thresh"]}'
                   f':offset={values["target_offset"]}:linear=true')
        subprocess.run([ffmpeg, '-v', 'error', '-i', str(raw), '-af', filters, '-ar', '24000', '-ac', '1',
                        '-c:a', 'pcm_s16le', '-y', str(target)], check=True)


def stamp(seconds: float) -> str:
    ms = round(seconds * 1000)
    minutes, ms = divmod(ms, 60000)
    hours, ms = divmod(ms, 3600000)
    return f'{hours:02}:{minutes:02}:{ms // 1000:02}.{ms % 1000:03}'


# ------------------------------------------------------------------- timeline

CUTS = {'hard_cut': 0.0, 're_layout': 0.6, 'push_through': 0.5, 'match_cut': 0.45,
        'split_slide': 0.6, 'whip_pan': 0.4, 'rack_focus': 0.45, 'cross_dissolve': 0.9,
        'handover': 1.3}
MAX_PAUSE = 12             # seconds of silence a beat may ask for after it


def scene_modules():
    """Shot kinds added by scene packs: {kind: module}. Each pack lives in scripts/scenes/."""
    try:
        from scenes import scene_modules as find
    except ImportError:
        return {}
    return find()


def _colour(value: Any) -> int:
    return value if isinstance(value, int) else int(str(value).lstrip('#'), 16)


def _centroid(points: list[tuple[float, float, float]]) -> list[float]:
    return [sum(p[i] for p in points) / len(points) for i in range(3)] if points else [0.0, 0.0, 0.0]


def structure_geometry(path: Path, focus: dict[str, Any]) -> dict[str, Any]:
    """Chain order, the centre of the structure and one focus point per named interface."""
    import gemmi
    model = gemmi.read_structure(str(path))[0]
    chains = [chain.name for chain in model]
    alpha: dict[str, list[tuple[float, float, float]]] = {}
    atoms: dict[str, list[tuple[float, float, float]]] = {}
    for chain in model:
        for residue in chain:
            for atom in residue:
                point = (atom.pos.x, atom.pos.y, atom.pos.z)
                atoms.setdefault(chain.name, []).append(point)
                if atom.name.strip() == 'CA':
                    alpha.setdefault(chain.name, []).append(point)
    centre = _centroid([p for points in alpha.values() for p in points])
    points = {}
    for name, spec in (focus or {}).items():
        near = [p for p in alpha.get(spec.get('b'), [])
                if any(math.dist(p, q) <= float(spec.get('within', 5.5)) for q in atoms.get(spec.get('a'), []))]
        points[name] = _centroid(near) if near else centre
    return {'chains': chains, 'centre': centre, 'focus': points}


def _word(beat: dict[str, Any], name: str | None) -> dict[str, Any] | None:
    return next((w for w in beat['words'] if w['w'] == name), None)


def _time_on(beat: dict[str, Any], spec: dict[str, Any], lead: float, clamp: bool = True) -> float:
    """A time taken from a word of the beat: its start less the lead, or its end.

    Without a named word it falls on the beat's first word. Cues are held inside their beat; a cut
    is not, because the picture of the next beat leads its first word.
    """
    word = _word(beat, spec.get('on_word')) or (beat['words'][0] if beat['words'] else None)
    if word is None:
        return beat['start']
    at = word['e'] if spec.get('at') == 'end' else word['s'] - (0.0 if spec.get('at') == 'word' else lead)
    return round(max(beat['start'], at) if clamp else at, 3)


def _target(cue: dict[str, Any]) -> str:
    return str(cue.get('target') or cue.get('to') or cue.get('value') or '')


def _cue(cues: list[dict[str, Any]], identifier: str, at: float, key: str, action: str, within: float = 0.45) -> str:
    if not any(c['id'] == identifier for c in cues):
        cues.append({'id': identifier, 'at': round(at, 3), 'key': key, 'action': action, 'within': within})
    return identifier


def build(storyboard_path: Path, ffmpeg: str) -> dict[str, Any]:
    folder = storyboard_path.parent
    storyboard = json.loads(storyboard_path.read_text(encoding='utf-8'))
    from plan import PRESETS
    conclusion = ' '.join(str(storyboard['story'].get('conclusion') or '').split())
    hold = PRESETS[storyboard['preset']][4]
    # A conclusion the narrator has just said needs only the preset's hold; one that is only read
    # stays on screen until it can be read.
    if conclusion and not any(conclusion in ' '.join(str(beat.get('narration') or '').split())
                              for beat in storyboard['beats'][-1:]):
        hold = max(hold, round(1.0 + 0.33 * len(words_of(conclusion)), 1))

    # 1. Beats in time, with every word placed on the audio.
    beats, wavs, gaps, cursor = [], [], [], 0.0
    for index, beat in enumerate(storyboard['beats']):
        wav = folder / 'speech' / f"{beat['id']}.wav"
        if not wav.is_file():
            raise ValueError(f"speech for beat {beat['id']} is missing: run speech first")
        length = wav_duration(wav)
        words, quality = beat_words(beat, cursor, wav)
        beats.append({**beat, 'start': round(cursor, 3), 'end': round(cursor + length, 3), 'words': words, 'alignment': quality})
        wavs.append(wav)
        pause = max(GAP, float(beat.get('pause') or 0.0))      # a chapter break asks for silence
        if index + 1 < len(storyboard['beats']):
            gaps.append(pause)
        cursor += length + (pause if index + 1 < len(storyboard['beats']) else 0.0)
    duration = round(cursor + hold, 3)
    for beat in beats:
        beat['captions'] = caption_lines(beat['words'], str(beat.get('narration') or ''))
        beat['layout'] = beat.get('layout') or ('lower' if beat['shots'][0]['kind'] == 'structure' else 'top')

    # 2. Shots in time. A shot begins on a word: its own "enter" word, or the next beat's first word.
    shots: list[dict[str, Any]] = []
    for index, beat in enumerate(beats):
        for number, shot in enumerate(beat['shots']):
            entry = {**shot, 'beat': beat['id'], 'beat_index': index, 'number': number,
                     'id': shot.get('id') or f"{beat['id']}.{number + 1}"}
            if index == 0 and number == 0:
                entry['start'] = 0.0
            elif number > 0:
                if not (shot.get('enter') or {}).get('on_word'):
                    raise ValueError(f"shot {entry['id']}: enter needs the word it begins on")
                entry['start'] = _time_on(beat, shot['enter'], 0.0 if shot['enter'].get('at') else LEAD, clamp=False)
            else:
                cut = beats[index - 1].get('transition_out') or {}
                entry['start'] = (_time_on(beats[index - 1], cut, LEAD, clamp=False) if cut.get('on_word')
                                  else _time_on(beat, {}, LEAD, clamp=False))
            entry['start'] = max(0.0, entry['start'])          # a lead before the first word never precedes the video
            shots.append(entry)
    if shots and shots[-1]['kind'] != 'end':
        # Every video ends on its conclusion: without an end shot, the card follows the last word.
        last = shots[-1]
        beat = beats[last['beat_index']]
        shots.append({'id': f"end:{beat['id']}", 'kind': 'end', 'beat': beat['id'], 'beat_index': last['beat_index'],
                      'number': len(beat['shots']), 'enter': {'type': 'cross_dissolve'}, 'start': round(cursor, 3)})
    for index, shot in enumerate(shots):
        shot['end'] = shots[index + 1]['start'] if index + 1 < len(shots) else duration
        if shot['end'] - shot['start'] < 0.4:
            raise ValueError(f"shot {shot['id']} lasts less than 0.4 seconds; move its cut word")

    # The dashboard is an illustration: it may not take over the film.
    shown = sum(shot['end'] - shot['start'] for shot in shots if shot['kind'] == 'dashboard')
    if shown > 0.2 * duration:
        raise ValueError(f'dashboard shots take {shown:.1f} of {duration:.1f} seconds; they may take at most a fifth of the video')

    # 3. Layers, cues and cuts for the stage.
    structures = {}
    for ref, spec in (storyboard.get('structures') or {}).items():
        if spec.get('smiles'):
            structures[ref] = _small_molecule(ref, spec, folder)
            continue
        path = Path(spec['file'])
        geometry = structure_geometry(path, spec.get('focus') or {})
        structures[ref] = {'ref': ref, 'file': str(path.resolve()), 'format': path.suffix.lstrip('.'),
                           'chains': geometry['chains'], 'centre': geometry['centre'], 'focus': geometry['focus'],
                           'defaultPalette': spec.get('default_palette') or next(iter(spec.get('palettes') or {}), None),
                           'palettes': {name: {chain: _colour(value) for chain, value in colours.items()}
                                        for name, colours in (spec.get('palettes') or {}).items()}}
    claims = {str(c.get('id')): c for c in _ledger(storyboard_path)}
    provenance = storyboard.get('provenance') or sorted({Path(c.get('source_file', '')).name for c in _ledger(storyboard_path)})
    packs = scene_modules()
    layers: dict[str, Any] = {}
    cues: list[dict[str, Any]] = []
    transitions: list[dict[str, Any]] = []
    targeted = {_target(cue) for beat in beats for cue in (beat.get('cues') or [])}
    for index, shot in enumerate(shots):
        beat = beats[shot['beat_index']]
        explicit = beat.get('cues') or []
        shot['layers'] = []
        if shot['kind'] in {'structure', 'structure_data'}:
            _structure_layers(shot, beat, storyboard, structures, layers, beat['layout'] == 'lower' and shot['number'] == 0)
        if shot['kind'] in {'structure_data', 'chart'}:
            _chart_layers(shot, beat, storyboard, layers, cues, explicit, targeted, claims)
        if shot['kind'] == 'number':
            key = f"number:{beat['id']}"
            cue = next((c for c in explicit if c.get('action') == 'count' and _target(c) in {shot.get('value'), 'number'}), None)
            layers[key] = {'type': 'number', 'value': float(claims[shot['claim']]['value']), 'decimals': shot.get('decimals', 0),
                           'unit': shot.get('unit', ''), 'label': shot.get('label', ''),
                           'cue': _cue(cues, f"number:{beat['id']}", _time_on(beat, cue, LEAD) if cue else shot['start'] + LEAD,
                                       key, 'count', BAR_WITHIN)}
            shot['layers'].append({'key': key, 'type': 'number', 'slot': 'full'})
        if shot['kind'] == 'cards':
            _item_layers(shot, beat, layers, cues, explicit, targeted, 'cards', shot['cards'],
                         lambda text, cue: {'title': text, 'cue': cue})
        if shot['kind'] == 'scheme':
            _scheme_layers(shot, beat, layers, cues, explicit, targeted)
        if shot['kind'] == 'table':
            _table_layers(shot, beat, layers, cues, explicit, targeted)
        if shot['kind'] == 'statement':
            key = f"statement:{beat['id']}"
            layers[key] = {'type': 'statement', 'text': shot['text']}
            shot['layers'].append({'key': key, 'type': 'statement', 'slot': 'full'})
        if shot['kind'] in packs:                      # a scene pack builds its own layers
            import sys
            packs[shot['kind']].layers(shot, beat, sys.modules[__name__],
                                      {'storyboard': storyboard, 'structures': structures, 'layers': layers, 'cues': cues,
                                       'explicit': explicit, 'targeted': targeted, 'claims': claims, 'folder': folder})
        if shot['kind'] == 'pipeline':
            _item_layers(shot, beat, layers, cues, explicit, targeted, 'pipeline', shot['steps'],
                         lambda step, cue: {'name': step['name'], 'sub': step.get('sub', ''), 'cue': cue},
                         name=lambda step: step['name'])
        if shot['kind'] == 'end':
            key = f"end:{beat['id']}"
            layers[key] = {'type': 'end', 'text': shot.get('text') or conclusion or storyboard['story']['travelling_fact'],
                           'sign': shot.get('sign', 'AGENT SCIENTIST'), 'note': shot.get('note', storyboard.get('credit', '')),
                           'sources': [str(name) for name in provenance][:12]}
            shot['layers'].append({'key': key, 'type': 'end', 'slot': 'full'})
        elif beat.get('headline') and shot['kind'] != 'statement':
            layers.setdefault(f"hl:{beat['id']}", {'type': 'headline', 'text': beat['headline']})
            shot['layers'].append({'key': f"hl:{beat['id']}", 'type': 'headline', 'slot': 'headline'})
        for cue in explicit:                      # palette changes belong to the structure on screen
            if cue.get('action') == 'palette':
                for layer in shot['layers']:
                    if layer['type'] == 'structure':
                        _cue(cues, f"{beat['id']}:palette:{len(cues)}", _time_on(beat, cue, 0.0), layer['key'], 'palette')
                        cues[-1]['value'] = cue.get('to')
        if index > 0:
            transitions.append(_transition(shots[index - 1], shot, beats[shot['beat_index'] - 1] if index else beat,
                                            beat, cues))

    master_audio(wavs, gaps, hold, folder / 'narration.wav', ffmpeg)
    stage = {
        'captions': storyboard.get('captions') == 'burn',          # captions are a file unless asked for on screen
        'drift': bool(storyboard.get('drift', False)),
        'status': storyboard.get('status', 'Computational prediction'),
        'schema': 'sci-stage/1', 'width': 1920, 'height': 1080, 'fps': 30, 'duration': duration, 'end_hold': hold,
        'chrome': ({'kicker': storyboard.get('kicker', 'AGENT SCIENTIST · RESEARCH EXPLAINER'),
                    'status': storyboard.get('status', 'Computational prediction'),
                    'provenance': provenance, 'credit': storyboard.get('credit', '')}
                   if storyboard.get('chrome') else None),                 # bars and footer only on request
        'structures': list(structures.values()), 'beats': beats, 'shots': shots, 'layers': layers,
        'cues': sorted(cues, key=lambda c: c['at']), 'transitions': transitions,
        'fx': {'sweep': [{'at': t['at'], 'duration': t['duration']} for t in transitions
                         if t['type'] in {'push_through', 'whip_pan', 'match_cut'}]},
    }
    (folder / 'stage.json').write_text(json.dumps(stage, indent=1), encoding='utf-8')
    (folder / 'captions.vtt').write_text(_vtt(beats), encoding='utf-8')
    report = {'duration': duration, 'beats': len(beats), 'shots': len(shots), 'cues': len(cues), 'cuts': len(transitions),
              'beats_aligned_by_speech': sum(1 for b in beats if b['alignment'] == 'aligned'),
              'narration': str(folder / 'narration.wav'), 'captions': str(folder / 'captions.vtt'),
              'stage': str(folder / 'stage.json')}
    (folder / 'timeline.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


def _structure_layers(shot, beat, storyboard, structures, layers, opening):
    spec = storyboard['structures'][shot['structure']]
    slot = 'hero' if shot['kind'] == 'structure' else 'left'
    length = shot['end'] - shot['start']
    keys = []
    for time, state in shot.get('camera') or []:
        at = time * length if time <= 1 else time
        keys.append([round(at, 3), {'angle': math.radians(state.get('angle', 0)), 'zoom': state.get('zoom', 1),
                                    'slide': state.get('slide', 0)}])
    if not keys:
        keys = [[0, {'angle': -0.3, 'zoom': 1.1, 'slide': 0}], [round(length, 3), {'angle': 0.3, 'zoom': 1.25, 'slide': 0}]]
    focus = shot.get('focus')
    if focus and focus not in structures[shot['structure']]['focus']:
        raise ValueError(f"shot {shot['id']}: structure {shot['structure']} has no focus named {focus!r}")
    if opening:
        layers.setdefault(f"scrim:{beat['id']}", {'type': 'scrim'})
        shot['layers'].append({'key': f"scrim:{beat['id']}", 'type': 'scrim', 'slot': 'hero'})
    shot['layers'].append({'key': shot['structure'], 'type': 'structure', 'ref': shot['structure'], 'slot': slot,
                           'camera': {'keys': keys}, 'focus': focus})
    if spec.get('legend') and slot == 'left':
        layers.setdefault(f"legend:{shot['structure']}", {'type': 'legend', 'items': spec['legend']})
        shot['layers'].append({'key': f"legend:{shot['structure']}", 'type': 'legend', 'slot': 'under_left'})


def _chart_layers(shot, beat, storyboard, layers, cues, explicit, targeted, claims):
    """The chart keeps one layer across shots. Bars grow on their cue word the first time they appear."""
    chart_id = shot['chart']
    chart = storyboard['charts'][chart_id]
    key = f"chart:{chart_id}"
    if key not in layers:
        import chem
        decimals = chart.get('decimals', 0)
        layers[key] = {'type': 'chart', 'chart': {
            'title': chart.get('title', ''), 'max': chart.get('max', 1), 'ticks': chart.get('ticks') or ['0', str(chart.get('max', 1))],
            'rows': [{'label': row['label'], 'value': float(claims[row['claim']]['value']), 'decimals': decimals,
                      'lead': bool(row.get('lead')),
                      **({'image': chem.depict(row['smiles'], width=300, height=240)} if row.get('smiles') else {})}
                     for row in chart['rows']],
            'callouts': [{'html': c['html']} if 'html' in c else {'text': c['text']} for c in chart.get('callouts') or []],
            'note': chart.get('note', '')}}
    panel = layers[key]['chart']
    for order, row in enumerate(panel['rows']):
        label = row['label']
        row['cue'], row['valueCue'] = f"bar:{chart_id}:{label}", f"val:{chart_id}:{label}"
        if any(c['id'] == row['cue'] for c in cues):
            continue
        cue = next((c for c in explicit if c.get('action') == 'count' and _target(c) in {f"{chart_id}/{label}", label}), None)
        if cue is None and targeted & {f"{chart_id}/{label}", label}:
            continue                      # this bar is cued later in the storyboard
        at = _time_on(beat, cue, LEAD) if cue else shot['start'] + LEAD + 0.45 * order
        _cue(cues, row['cue'], at, key, 'count', BAR_WITHIN)
        _cue(cues, row['valueCue'], at, key, 'count', BAR_WITHIN)
    for index, callout in enumerate(panel['callouts']):
        callout['cue'] = f"callout:{chart_id}:{index}"
        if any(c['id'] == callout['cue'] for c in cues):
            continue
        cue = next((c for c in explicit if c.get('action') == 'show'
                    and _target(c) in {f"{chart_id}/{index}", callout.get('text', '')}), None)
        if cue is None and targeted & {f"{chart_id}/{index}", callout.get('text', '')}:
            continue                      # this callout is cued later in the storyboard
        at = _time_on(beat, cue, 0.0) if cue else shot['start'] + LEAD + 0.45 * (len(panel['rows']) + index)
        _cue(cues, callout['cue'], at, key, 'show')
    shot['layers'].append({'key': key, 'type': 'chart', 'slot': 'right' if shot['kind'] == 'structure_data' else 'full', 'enter': 'right'})


def _small_molecule(ref, spec, folder):
    """A structure built from SMILES: an SDF written beside the storyboard, plus per-atom palettes."""
    import chem
    parts = spec['smiles'] if isinstance(spec['smiles'], list) else [spec['smiles']]
    parts = [parts[0]] if len(parts) == 1 else parts[:2]
    mol = chem.conformer(parts[0], spec.get('hydrogens', False))
    if len(parts) == 2:
        mol = chem.join(mol, chem.conformer(parts[1], spec.get('hydrogens', False)))
    path = folder / 'chem' / f'{ref}.sdf'
    path.parent.mkdir(exist_ok=True)
    path.write_text(chem.block(mol), encoding='utf-8')
    highlights = spec.get('highlights') or {}
    import shapes
    return {'ref': ref, 'file': str(path.resolve()), 'format': 'sdf', 'style': 'ball_and_stick', 'chains': [],
            'centre': [0.0, 0.0, 0.0], 'focus': chem.focus_points(mol, highlights),
            'geometry': shapes.build(path, hydrogens=bool(spec.get('hydrogens'))),   # the page draws it itself
            'defaultPalette': spec.get('default_palette') or 'cpk', 'palettes': chem.palettes(mol, highlights),
            'zoomFit': float(spec.get('zoom_fit', 1.8)),
            'legend': spec.get('legend') or chem.legend(mol)}


def _cue_or_stagger(cues, identifier, key, beat, explicit, targeted, shot, action, names, offset, step=0.45, lead=0.0):
    """A cue on its named word when the beat has one, else in sequence after the shot begins."""
    cue = next((c for c in explicit if c.get('action') == action and _target(c) in names), None)
    if cue is None and not explicit and targeted & set(names):
        return identifier                      # cued in another beat; nothing to add here
    at = _time_on(beat, cue, lead) if cue else shot['start'] + LEAD + 0.2 + step * offset
    return _cue(cues, identifier, at, key, action)


def _scheme_layers(shot, beat, layers, cues, explicit, targeted):
    """A reaction drawn with real structures: reactants, an arrow, the product with its new bond."""
    import chem
    key = f"scheme:{beat['id']}"
    if key not in layers:
        compounds = [{'image': chem.depict(item['smiles']), 'label': item['label'], 'role': 'reactant'}
                     for item in shot['reactants']]
        product = shot['product']
        compounds.append({'image': chem.depict(product['smiles'], product.get('highlight')), 'label': product['label'],
                          'role': 'product', 'note': product.get('note') or shot.get('note') or ''})
        layers[key] = {'type': 'scheme', 'compounds': compounds}
    for offset, compound in enumerate(layers[key]['compounds']):
        names = {compound['label'], f"scheme/{offset}", 'product' if compound['role'] == 'product' else f"reactant/{offset}"}
        compound['cue'] = _cue_or_stagger(cues, f"{key}:{offset}", key, beat, explicit, targeted, shot, 'show', names, offset)
    shot['layers'].append({'key': key, 'type': 'scheme', 'slot': 'full'})


def _table_layers(shot, beat, layers, cues, explicit, targeted):
    """A table whose rows appear in turn.

    A column may carry an inline bar, a heat tint or a structure thumbnail (`visual`); the rows may
    glide into order on a word (`sort`); a column lights on its word (`focus`); and a closing row
    shows the mean of named columns (`footer`), computed here from the rows.
    """
    import chem
    import tables
    key = f"table:{beat['id']}"
    if key not in layers:
        columns = [str(column) for column in shot['columns']]
        visual = shot.get('visual') or {}
        rows = []
        for offset, row in enumerate(shot['rows']):
            cue = next((c for c in explicit if c.get('action') == 'show'
                        and _target(c) in {str(row['cells'][0]), f"row/{offset}"}), None)
            at = _time_on(beat, cue, 0.0) if cue else shot['start'] + LEAD + 0.25 + 0.4 * offset
            cells = []
            for index, cell in enumerate(row['cells']):
                image = None
                if visual.get(columns[index]) == 'image':
                    try:
                        image = chem.depict(str(cell), width=300, height=230)
                    except ValueError:
                        image = None
                cells.append({'text': str(cell), 'image': image})
            rows.append({'cells': cells, 'lead': bool(row.get('lead')), 'struck': bool(row.get('struck')),
                         'cue': _cue(cues, f"{key}:{offset}", at, key, 'show')})
        panel = {'type': 'table', 'columns': [{'name': name, 'visual': visual.get(name)} for name in columns],
                 'rows': rows, 'caption': shot.get('caption', ''),
                 'rowHeight': 88 if 'image' in visual.values() else 62}
        footer = shot.get('footer')
        if footer:
            cells = tables.footer_row(columns, shot['rows'], footer)
            if cells:
                at = shot['start'] + LEAD + 0.25 + 0.4 * len(rows)
                panel['rows'].append({'cells': [{'text': cell} for cell in cells], 'footer': True,
                                      'cue': _cue(cues, f"{key}:footer", at, key, 'show')})
        sort = shot.get('sort')
        if sort and sort.get('by') in columns:
            cue = next((c for c in explicit if c.get('action') == 'show' and _target(c) in {'sort', f"sort/{sort.get('by')}"}), None)
            at = _time_on(beat, cue or sort, 0.0)
            order = tables.sort_order(columns, shot['rows'], sort['by'], sort.get('order', 'desc'))
            after = [0] * len(order)
            for position, index in enumerate(order):
                after[index] = position
            panel['sort'] = {'cue': _cue(cues, f"{key}:sort", at, key, 'show'), 'at': round(at, 3), 'after': after}
        panel['focus'] = []
        for item in shot.get('focus') or []:
            if item.get('column') in columns:
                at = _time_on(beat, item, 0.0)
                panel['focus'].append({'index': columns.index(item['column']),
                                       'cue': _cue(cues, f"{key}:focus:{len(panel['focus'])}", at, key, 'show'),
                                       'at': round(at, 3)})
        layers[key] = panel
    shot['layers'].append({'key': key, 'type': 'table', 'slot': 'full'})


def _item_layers(shot, beat, layers, cues, explicit, targeted, kind, items, wrap, name=lambda item: item):
    """Cards and pipeline steps rise in on their cue words, or in sequence after the shot begins."""
    key = f"{kind}:{beat['id']}"
    built = []
    for offset, item in enumerate(items):
        cue = next((c for c in explicit if c.get('action') == 'show' and _target(c) in {name(item), str(offset)}), None)
        if cue is None and not explicit and targeted & {name(item), str(offset)}:
            continue                      # this item is cued in another beat
        at = _time_on(beat, cue, 0.0) if cue else shot['start'] + LEAD + 0.25 * offset
        built.append(wrap(item, _cue(cues, f"{key}:{offset}", at, key, 'show')))
    layers[key] = {'type': kind, ('steps' if kind == 'pipeline' else 'cards'): built}
    shot['layers'].append({'key': key, 'type': kind, 'slot': 'full'})


def _anchor(name: str, beat: dict[str, Any]) -> str:
    """A named shape on screen: "headline", or "<chart>/<row>"."""
    if name == 'headline':
        return f"hl:{beat['id']}#underline"
    chart, _, label = name.partition('/')
    return f"chart:{chart}#bar:{label}"


def _transition(previous, shot, beat_before, beat, cues):
    """How a shot begins: a new beat follows the previous beat's transition_out; a later shot in a
    beat follows its own enter. Into the last beat a dissolve is the default."""
    if shot['number'] > 0:
        spec = dict(shot['enter'])
    else:
        spec = dict(beat_before.get('transition_out') or {})
        if spec.get('type') in (None, 'cross_dissolve') and previous.get('kind') == 'dashboard' and previous.get('zoom'):
            spec['type'] = 'handover'        # the dashboard's zoom carries straight on into the next picture
        spec.setdefault('type', 'cross_dissolve')                    # chapters join by dissolving, not by cutting
    kind = spec['type']
    cut = {'type': kind, 'at': shot['start'], 'from': previous['id'], 'to': shot['id'], 'duration': CUTS[kind]}
    if kind == 'match_cut':
        match = spec.get('match') or {}
        if match.get('from') and match.get('to'):
            cut['match'] = {'from': _anchor(match['from'], beat_before), 'to': _anchor(match['to'], beat)}
    return cut


def _ledger(storyboard_path: Path) -> list[dict[str, Any]]:
    path = storyboard_path.with_name('claims.json')
    if not path.is_file():
        return []
    ledger = json.loads(path.read_text(encoding='utf-8'))
    return ledger.get('claims') if isinstance(ledger, dict) else ledger


def _vtt(beats: list[dict[str, Any]]) -> str:
    lines = ['WEBVTT', '']
    for beat in beats:
        for line in beat['captions']:
            lines += [f"{stamp(line['start'])} --> {stamp(line['end'])}", line['text'], '']
    return '\n'.join(lines)


if __name__ == '__main__':
    import argparse
    import imageio_ffmpeg
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('storyboard', type=Path)
    arguments = parser.parse_args()
    try:
        print(json.dumps(build(arguments.storyboard.resolve(strict=True), imageio_ffmpeg.get_ffmpeg_exe()), indent=2))
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit('Timeline failed: ' + str(error))
