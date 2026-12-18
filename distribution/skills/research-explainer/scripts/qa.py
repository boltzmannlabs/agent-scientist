"""Check a rendered explainer on its own frames and audio.

    python qa.py <video.mp4> <stage.json>

Writes verification.json beside the video and raises when a check fails. The checks look at what was
actually encoded: stream durations, loudness, frozen and black frames, and whether each shot moves
at least once and fills the frame. A picture may hold once it has built, the way the reference
explainers do, so only a shot that never moves fails; the deliberate hold on the end card and on
statement cards is excluded from both checks.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

import numpy

STILL_STEP = 0.2       # mean pixel change below this over 0.6 seconds counts as still (0 to 255)
MAX_STILL = 0.95       # a shot may hold for nearly all of its time once it has built; the check is a backstop
MIN_STIR = 0.003       # a shot moves when this share of pixels changes clearly once: a slow push counts, noise does not
HOLDS = {'statement', 'end'}   # cards are allowed to be still and mostly black
PANELS = {'cards', 'pipeline'}  # a panel that has built on its words may then hold
SPARSE = PANELS | {'dot', 'scatter', 'matrix', 'number'}   # a mostly empty stage is their design
MIN_INK_SPARSE = 0.004 # so they are held to a lower floor; a blank or lost picture sits far below it
MIN_INK = 0.02         # share of pixels that must be clearly brighter than the backdrop
MIN_INK_STRUCTURE = 0.05
LOUDNESS = (-16.0, -14.0)


def _run(ffmpeg: str, arguments: list[str]) -> str:
    result = subprocess.run([ffmpeg, '-hide_banner', *arguments], capture_output=True, text=True)
    return result.stderr


def _duration(line: str) -> float:
    hours, minutes, seconds = line.split(':')
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def _stream_seconds(ffmpeg: str, video: Path, selector: str) -> float | None:
    text = _run(ffmpeg, ['-i', str(video), '-map', selector, '-f', 'null', '-'])
    found = re.findall(r'time=(\d+:\d+:\d+\.\d+)', text)
    return round(_duration(found[-1]), 3) if found else None


def _frames(ffmpeg: str, video: Path, fps: int = 5) -> numpy.ndarray:
    raw = subprocess.run([ffmpeg, '-v', 'error', '-i', str(video), '-vf', f'fps={fps},scale=320:180,format=gray',
                          '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True, check=True).stdout
    frames = numpy.frombuffer(raw, numpy.uint8).reshape(-1, 180, 320).astype(numpy.int16)
    if not len(frames):
        raise ValueError('the video has no decodable frames')
    return frames


def shot_metrics(frames: numpy.ndarray, shots: list[dict[str, Any]], seconds: float, fps: int = 5,
                 transitions: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Per shot: how still it is, whether it moves at all, and how much of its last frame is drawn on.

    Stillness compares each frame with the frame 0.6 seconds later, so a slow camera drift counts
    as motion while a held frame does not. The cut into a shot moves by itself, so whether the
    shot moves is asked of its body: one window after the cut has ended (a dissolve is 0.9 seconds
    unless the timeline says otherwise), or halfway through a shorter shot. A picture that builds
    and then holds still moves, because its building happened in its own body.
    """
    window = max(1, round(0.6 * fps))
    delta = numpy.abs(frames[window:].astype(numpy.int16) - frames[:-window])
    change = delta.mean(axis=(1, 2))
    stir = (delta > 12).mean(axis=(1, 2))
    moving = (change >= STILL_STEP) | (stir >= MIN_STIR)
    times = (numpy.arange(len(change)) + window) / fps
    metrics = []
    for shot in shots:
        inside = (times > shot['start']) & (times <= min(shot['end'], seconds))
        if not inside.any():
            continue
        cut = max([float(item.get('duration') or 0) for item in transitions or [] if item.get('to') == shot['id']], default=0.9)
        body = inside & (times > shot['start'] + min(cut + window / fps, (shot['end'] - shot['start']) / 2))
        if not body.any():
            body = inside
        last = frames[max(0, min(int((shot['end'] - 0.2) * fps), len(frames) - 1))]   # the shot's own last frame, not the next shot's first
        metrics.append({'id': shot['id'], 'kind': shot['kind'], 'still': round(float((change[inside] < STILL_STEP).mean()), 3),
                        'moves': bool(moving[body].any()),
                        'ink': round(float((last > 60).mean()), 3)})
    return metrics


def check(video: Path, stage_path: Path, ffmpeg: str) -> dict[str, Any]:
    stage = json.loads(stage_path.read_text(encoding='utf-8'))
    problems: list[str] = []
    report: dict[str, Any] = {'video': str(video), 'checks': {}}

    head = _run(ffmpeg, ['-i', str(video)])
    found = re.search(r'Duration:\s+(\d+:\d+:\d+\.\d+)', head)
    seconds = _duration(found.group(1)) if found else 0.0
    has_video, has_audio = 'Video:' in head, 'Audio:' in head
    if not has_video or not has_audio:
        problems.append('the file needs both a video and an audio stream')
    if abs(seconds - stage['duration']) > 0.25:
        problems.append(f"the file lasts {seconds:.2f} s but the timeline is {stage['duration']:.2f} s")
    video_seconds = _stream_seconds(ffmpeg, video, '0:v:0')
    audio_seconds = _stream_seconds(ffmpeg, video, '0:a:0')
    if video_seconds is None or audio_seconds is None or abs(video_seconds - audio_seconds) > 0.15:
        problems.append(f'picture ({video_seconds} s) and sound ({audio_seconds} s) differ in length by more than 0.15 s')
    report['checks']['streams'] = {'seconds': round(seconds, 3), 'video': video_seconds, 'audio': audio_seconds}

    loud = re.findall(r'\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS', _run(ffmpeg, ['-i', str(video), '-af', 'ebur128', '-f', 'null', '-']))
    integrated = float(loud[-1]) if loud else None
    if integrated is None or not LOUDNESS[0] <= integrated <= LOUDNESS[1]:
        problems.append(f'integrated loudness is {integrated} LUFS; it must be between {LOUDNESS[0]} and {LOUDNESS[1]}')
    report['checks']['loudness_lufs'] = integrated

    black = _run(ffmpeg, ['-i', str(video), '-vf', 'blackdetect=d=0.5:pix_th=0.10', '-an', '-f', 'null', '-'])
    holds = [(shot['start'], shot['end']) for shot in stage['shots'] if shot.get('kind') in HOLDS]
    for start, end, length in re.findall(r'black_start:(\S+) black_end:(\S+) black_duration:(\S+)', black):
        start, end, length = float(start), float(end), float(length)
        inside = sum(max(0.0, min(end, b) - max(start, a)) for a, b in holds)
        if inside < 0.5 * length:                        # black outside the cards is a fault; a card on black is not
            problems.append(f'black frames of half a second or more at {start:.2f} s')
            break

    frames = _frames(ffmpeg, video)
    shots = []
    for metrics in shot_metrics(frames, stage['shots'], seconds, transitions=stage.get('transitions')):
        shots.append(metrics)
        kind = metrics['kind']
        floor = (MIN_INK_STRUCTURE if kind in {'structure', 'structure_data'}
                 else MIN_INK_SPARSE if kind in SPARSE else MIN_INK)
        if kind not in HOLDS | PANELS and not metrics['moves']:
            problems.append(f"shot {metrics['id']} never moves")
        if metrics['kind'] not in HOLDS and metrics['still'] > MAX_STILL:
            problems.append(f"shot {metrics['id']} is still for {metrics['still']:.0%} of its time")
        if metrics['kind'] not in HOLDS and metrics['ink'] < floor:
            problems.append(f"shot {metrics['id']} fills only {metrics['ink']:.0%} of the frame")
    report['checks']['shots'] = shots

    captions = video.with_suffix('.vtt')
    if not captions.is_file():
        captions = stage_path.with_name('captions.vtt')
    if captions.is_file():
        ends = re.findall(r'-->\s*(\d+):(\d+):(\d+\.\d+)', captions.read_text(encoding='utf-8'))
        last = max(int(h) * 3600 + int(m) * 60 + float(s) for h, m, s in ends) if ends else None
        if last is None or not seconds - float(stage.get('end_hold', 0.0)) - 1.0 <= last <= seconds + 0.2:
            problems.append(f'captions end at {last} s, not with the speech')
        report['checks']['caption_end'] = last
    else:
        problems.append('captions.vtt is missing beside the video')

    report['status'] = 'passed' if not problems else 'failed'
    report['problems'] = problems
    video.with_name('verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if problems:
        raise ValueError('; '.join(problems))
    return report


if __name__ == '__main__':
    import imageio_ffmpeg
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path)
    parser.add_argument('stage', type=Path)
    arguments = parser.parse_args()
    try:
        print(json.dumps(check(arguments.video.resolve(strict=True), arguments.stage.resolve(strict=True),
                               imageio_ffmpeg.get_ffmpeg_exe()), indent=2))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit('Verification failed: ' + str(error))
