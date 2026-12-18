"""Image scene pack: a still illustration that moves.

The `image` shot shows one still picture (a DNA helix, a cell, an embryo) the way glossy stock
footage would: a slow camera move over the still, optional depth parallax, a few soft particles,
a breathing light bloom, and the "Illustrative" label the pipeline keeps on invented artwork.

Storyboard shot:

    {"kind": "image", "file": "dna-pearl.jpg",
     "move": {"from": [0.5, 0.5, 1.0], "to": [0.62, 0.42, 1.18]},
     "parallax": true, "particles": 40, "light": [0.72, 0.22], "label": "Illustrative"}

`file` is a plain name in `<skill>/assets/illustrations/` (served to the page at
`/assets/illustrations/<name>`) or an absolute path, which is embedded into stage.json as a data
URL. `move` gives the camera centre (fractions of the picture) and scale at the shot's start and
end; scale 1 frames the whole picture (the page letterboxes it and mirrors the bars outward, so a
frame is never empty), scale 2 shows the middle half of each axis. The easing is smooth in and out.
`parallax` needs a depth map: computed here with an ONNX monocular depth model when one is on the
machine (see `_depth_model`) and embedded in the layer as a small greyscale PNG data URL; without a
model the layer simply omits it and the page performs a flat move.

Page side: stage/scenes/images.js registers `window.SciStage.scenes.image`.
"""
from __future__ import annotations

import base64
import io
import math
import os
import re
from pathlib import Path
from typing import Any

KINDS = ('image',)

NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._ -]*$')
MIN_EDGE = 64                 # a picture smaller than this cannot carry a camera move
SCALE_RANGE = (1.0, 4.0)      # 1 shows the whole picture, 4 a quarter of each axis
CENTRE_RANGE = (0.0, 1.0)     # the camera centre stays on the artwork
LIGHT_RANGE = (-0.25, 1.25)   # the bloom may sit just off the edge, not anywhere
PARTICLES_RANGE = (0, 120)
COVERAGE_FLOOR = 0.35         # of the frame that must show the artwork itself, at every moment
MOVE_SAMPLES = 17
LABEL_LIMIT = 24
EMBED_LIMIT = 16 * 1024 * 1024
DEFAULT_MOVE = {'from': [0.5, 0.5, 1.0], 'to': [0.54, 0.46, 1.12]}
# hero slot sizes, in stage pixels; keep in sync with S.util.SLOTS in stage/stage.js. The page is
# the authority for placement; these feed only the plan gate's geometry rules.
HERO = {'top': (1744.0, 600.0), 'lower': (1352.0, 836.0)}
MIME = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png',
        '.webp': 'image/webp', '.gif': 'image/gif', '.bmp': 'image/bmp'}
MAGIC = ((b'\xff\xd8\xff', 'image/jpeg'), (b'\x89PNG\r\n\x1a\n', 'image/png'),
         (b'RIFF', 'image/webp'), (b'GIF8', 'image/gif'))
DEPTH_INPUT = 518             # Depth Anything V2 works on 518 px squares (a multiple of 14)
DEPTH_WIDTH = 128             # the embedded map's width; the page reads nearness from it


# --------------------------------------------------------------------- file

def _assets() -> Path:
    # this file is <skill>/scripts/scenes/images.py, so the skill root is two folders up
    return Path(__file__).resolve().parents[2] / 'assets' / 'illustrations'


def _resolve(name: str) -> Path:
    """A plain name resolves inside the pack's illustrations folder; absolute paths pass through."""
    text = str(name or '').strip()
    path = Path(text).expanduser()
    if path.is_absolute():
        return path
    if not NAME.match(text):
        raise ValueError(f'image file name {text!r} must be a plain file name in assets/illustrations '
                         '(no slashes), or an absolute path')
    return _assets() / text


def _mime_of(path: Path) -> str | None:
    suffix = path.suffix.lower()
    if suffix in MIME:
        return MIME[suffix]
    try:
        head = path.open('rb').read(12)
    except OSError:
        return None
    for signature, mime in MAGIC:
        if head.startswith(signature):
            return mime
    return None


def _probe(path: Path) -> tuple[int, int] | None:
    """The picture's size in pixels, or None when the file is not a readable image."""
    try:
        from PIL import Image
        with Image.open(path) as picture:
            picture.load()
            return picture.size
    except Exception:
        return None


def _embed(path: Path) -> str:
    """A picture the stage cannot serve by URL travels inside stage.json as a data URL."""
    data = path.read_bytes()
    if len(data) > EMBED_LIMIT:
        raise ValueError(f'image {path.name} is {len(data) // (1024 * 1024)} MB; put pictures in '
                         f'assets/illustrations/ or keep them under {EMBED_LIMIT // (1024 * 1024)} MB')
    mime = _mime_of(path) or 'application/octet-stream'
    return f'data:{mime};base64,' + base64.b64encode(data).decode('ascii')


# -------------------------------------------------------------------- depth

_DEPTH_CACHE: dict[tuple[str, int], str] = {}


def _depth_model() -> Path | None:
    """The ONNX monocular depth model on this machine, or None.

    AGSCI_DEPTH_MODEL names one explicitly; otherwise the first *.onnx in the cache folder is used.
    Depth Anything V2 Small (Apache-2.0) is the model this hook was built for.
    """
    named = os.environ.get('AGSCI_DEPTH_MODEL')
    if named:
        path = Path(named).expanduser()
        return path if path.is_file() else None
    root = Path(os.environ.get('AGSCI_DEPTH_DIR') or
                Path.home() / '.sci' / 'cache' / 'research-video' / 'depth')
    for path in sorted(root.glob('*.onnx')):
        if path.is_file() and path.stat().st_size > 1_000_000:
            return path
    return None


def _depth_png(path: Path, width: int, height: int) -> str:
    """A small greyscale nearness map (bright means near) as a PNG data URL, or '' without a model."""
    try:
        key = (str(path), path.stat().st_mtime_ns)
    except OSError:
        return ''
    if key in _DEPTH_CACHE:
        return _DEPTH_CACHE[key]
    url = ''
    model = _depth_model()
    if model is not None:
        try:
            import numpy as np
            import onnxruntime as ort
            from PIL import Image
            session = ort.InferenceSession(str(model), providers=['CPUExecutionProvider'])
            picture = Image.open(path).convert('RGB').resize((DEPTH_INPUT, DEPTH_INPUT), Image.LANCZOS)
            mean = np.array([0.485, 0.456, 0.406], np.float32)
            std = np.array([0.229, 0.224, 0.225], np.float32)
            pixels = (np.asarray(picture, np.float32) / np.float32(255.0) - mean) / std
            feed = {session.get_inputs()[0].name: pixels.transpose(2, 0, 1)[None].astype(np.float32)}
            depth = session.run(None, feed)[0][0]
            low, high = np.percentile(depth, [1.0, 99.0])
            span = max(float(high - low), 1e-6)
            near = np.clip((depth - low) / span, 0.0, 1.0)      # the model reads disparity: bright is near
            small = Image.fromarray((near * 255).astype(np.uint8))
            small = small.resize((DEPTH_WIDTH, max(8, round(DEPTH_WIDTH * height / width))), Image.BILINEAR)
            buffer = io.BytesIO()
            small.save(buffer, 'PNG', optimize=True)
            url = 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode('ascii')
        except Exception:
            url = ''                                             # no model, no runtime, no problem
    _DEPTH_CACHE[key] = url
    return url


# ----------------------------------------------------------------- picture

def _subject_box(path: Path) -> list[float]:
    """Where the subject lives, as fractions [x0, y0, x1, y1]: the bounds of most edge energy."""
    try:
        import numpy as np
        from PIL import Image, ImageFilter
        with Image.open(path) as picture:
            grey = picture.convert('L')
        grey.thumbnail((256, 256))
        pixels = np.asarray(grey.filter(ImageFilter.GaussianBlur(1.0)), np.float32) / np.float32(255.0)
        gy, gx = np.gradient(pixels)
        energy = np.hypot(gx, gy)
        ys, xs = np.nonzero(energy >= np.quantile(energy, 0.88))
        if len(xs) < 16:
            raise ValueError('flat picture')
        rows, columns = pixels.shape
        pad = 0.02
        return [round(max(0.0, float(xs.min()) / columns - pad), 3),
                round(max(0.0, float(ys.min()) / rows - pad), 3),
                round(min(1.0, (float(xs.max()) + 1.0) / columns + pad), 3),
                round(min(1.0, (float(ys.max()) + 1.0) / rows + pad), 3)]
    except Exception:
        return [0.15, 0.15, 0.85, 0.85]


def _brightest(path: Path) -> list[float]:
    """The picture's brightest spot in fractions: the default home of the light bloom."""
    try:
        import numpy as np
        from PIL import Image, ImageFilter
        with Image.open(path) as picture:
            grey = picture.convert('L')
            width = 64
            grey = grey.resize((width, max(4, round(width * grey.height / grey.width))))
        pixels = np.asarray(grey.filter(ImageFilter.GaussianBlur(2.0)), np.float32)
        row, column = np.unravel_index(int(np.argmax(pixels)), pixels.shape)
        return [round(float(column + 0.5) / pixels.shape[1], 3), round(float(row + 0.5) / pixels.shape[0], 3)]
    except Exception:
        return [0.5, 0.4]


# ----------------------------------------------------------------- geometry

def _ease_in_out(p: float) -> float:
    return 4 * p * p * p if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def _camera(move: dict[str, Any], p: float) -> tuple[float, float, float]:
    start, end = move['from'], move['to']
    e = _ease_in_out(p)
    return tuple(a + (b - a) * e for a, b in zip(start, end))          # type: ignore[return-value]


def _window(move: dict[str, Any], p: float, w0: float, h0: float, slot_w: float, slot_h: float) -> tuple[float, float, float, float]:
    """The camera's frame in picture pixels: x0, y0, x1, y1."""
    cx, cy, scale = _camera(move, p)
    fit = min(slot_w / w0, slot_h / h0)
    half_x, half_y = slot_w / (2 * fit * scale), slot_h / (2 * fit * scale)
    x, y = cx * w0, cy * h0
    return (x - half_x, y - half_y, x + half_x, y + half_y)


def _coverage(frame: tuple[float, float, float, float], w0: float, h0: float) -> float:
    """The share of the frame that shows the artwork itself (bars and mirror filler do not count)."""
    across = max(0.0, min(frame[2], w0) - max(frame[0], 0.0))
    down = max(0.0, min(frame[3], h0) - max(frame[1], 0.0))
    area = max((frame[2] - frame[0]) * (frame[3] - frame[1]), 1e-6)
    return across * down / area


def _beat_layout(shot: dict[str, Any], storyboard: dict[str, Any]) -> str:
    for beat in storyboard.get('beats') or []:
        for candidate in beat.get('shots') or []:
            if candidate is shot or (candidate.get('id') and candidate.get('id') == shot.get('id')):
                return str(beat.get('layout') or 'top')
    return 'top'


# -------------------------------------------------------------------- gate

def check(shot: dict[str, Any], tag: str, add, storyboard: dict[str, Any], claims: dict[str, dict[str, Any]]) -> None:
    name = str(shot.get('file') or '').strip()
    path: Path | None = None
    if not name:
        add(f'{tag}: an image shot needs "file" (a name in assets/illustrations/ or an absolute path)')
    else:
        try:
            path = _resolve(name)
        except ValueError as error:
            add(f'{tag}: {error}')
    size = None
    if path is not None:
        if not path.is_file():
            add(f'{tag}: image file not found: {name}')
        else:
            size = _probe(path)
            if size is None:
                add(f'{tag}: {name} is not an image file')
            elif min(size) < MIN_EDGE:
                add(f'{tag}: {name} is only {size[0]}x{size[1]} px; the camera needs at least {MIN_EDGE} px on each side')

    move = shot.get('move') or DEFAULT_MOVE
    move_ok = isinstance(move, dict)
    if not move_ok:
        add(f'{tag}: move is {{from: [x, y, scale], to: [x, y, scale]}}')
    else:
        for which in ('from', 'to'):
            state = move.get(which)
            good = isinstance(state, (list, tuple)) and len(state) == 3
            if not good:
                add(f'{tag}: move.{which} is [centre x, centre y, scale], three numbers')
            if good:
                x, y, scale = state
                for part, value in (('x', x), ('y', y), ('scale', scale)):
                    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                        add(f'{tag}: move.{which}.{part} must be a number')
                        good = False
            if good and not SCALE_RANGE[0] - 1e-9 <= state[2] <= SCALE_RANGE[1] + 1e-9:
                add(f'{tag}: move.{which} scale {state[2]} is outside {SCALE_RANGE[0]} to {SCALE_RANGE[1]} '
                    '(scale 1 frames the whole picture, 4 the closest push)')
                good = False
            if good and not (CENTRE_RANGE[0] <= state[0] <= CENTRE_RANGE[1]
                             and CENTRE_RANGE[0] <= state[1] <= CENTRE_RANGE[1]):
                add(f'{tag}: move.{which} centre ({state[0]}, {state[1]}) is off the artwork; '
                    'keep both between 0 and 1')
                good = False

    if size is not None and move_ok:
        w0, h0 = size
        slot_w, slot_h = HERO.get(_beat_layout(shot, storyboard), HERO['top'])
        try:
            worst = min(_coverage(_window(move, step / (MOVE_SAMPLES - 1), w0, h0, slot_w, slot_h), w0, h0)
                        for step in range(MOVE_SAMPLES))
        except (TypeError, ValueError, IndexError):
            worst = 1.0                      # a broken move is reported above; geometry has nothing to add
        if worst < COVERAGE_FLOOR:
            add(f'{tag}: the move would leave the frame mostly past the artwork (at the worst moment it '
                f'keeps only {worst:.0%} of the picture in frame); zoom out or keep the centre nearer the middle')
        if path is not None and path.is_file():
            try:
                box = _subject_box(path)
                sx, sy = (box[0] + box[2]) / 2 * w0, (box[1] + box[3]) / 2 * h0
                for which, p in (('from', 0.0), ('to', 1.0)):
                    frame = _window(move, p, w0, h0, slot_w, slot_h)
                    if not (frame[0] <= sx <= frame[2] and frame[1] <= sy <= frame[3]):
                        add(f'{tag}: move.{which} crops the subject away (its centre of interest '
                            f'({sx / w0:.2f}, {sy / h0:.2f}) falls outside the frame)')
            except (TypeError, ValueError, IndexError):
                pass                         # reported above with the move's own problem

    particles = shot.get('particles', 40)
    if isinstance(particles, bool) or not isinstance(particles, int) or not PARTICLES_RANGE[0] <= particles <= PARTICLES_RANGE[1]:
        add(f'{tag}: particles must be a whole number from {PARTICLES_RANGE[0]} to {PARTICLES_RANGE[1]}')
    light = shot.get('light')
    if light is not None:
        good = (isinstance(light, (list, tuple)) and len(light) == 2
                and all(not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v) for v in light))
        if not good:
            add(f'{tag}: light is [x, y], two numbers in picture fractions')
        elif not all(LIGHT_RANGE[0] <= v <= LIGHT_RANGE[1] for v in light):
            add(f'{tag}: light ({light[0]}, {light[1]}) is too far off the picture; keep both values '
                f'between {LIGHT_RANGE[0]} and {LIGHT_RANGE[1]}')
    label = shot.get('label')
    if label is not None and not (isinstance(label, str) and 0 < len(label.strip()) <= LABEL_LIMIT):
        add(f'{tag}: label is a short string (at most {LABEL_LIMIT} characters) or nothing for the default')
    if not isinstance(shot.get('parallax', True), bool):
        add(f'{tag}: parallax is true or false')


# ------------------------------------------------------------------ layers

def layers(shot: dict[str, Any], beat: dict[str, Any], kit, env: dict[str, Any]) -> None:
    identifier = shot.get('id') or f"{beat['id']}"
    name = str(shot.get('file') or '').strip()
    path = _resolve(name)
    if not path.is_file():
        raise ValueError(f'shot {identifier}: image file not found: {name or "(no file given)"}')
    size = _probe(path)
    if size is None:
        raise ValueError(f'shot {identifier}: {name} is not an image file')
    w0, h0 = size
    move = shot.get('move') or DEFAULT_MOVE
    layout = beat.get('layout') or 'top'
    parallax = bool(shot.get('parallax', True))
    depth = _depth_png(path, w0, h0) if parallax else ''
    light = shot.get('light') or _brightest(path)
    key = f'image:{identifier}'
    external = Path(name).expanduser().is_absolute()
    definition = {'type': 'image', 'src': _embed(path) if external else f'/assets/illustrations/{path.name}',
                  'w': w0, 'h': h0, 'move': move, 'ease': 'inout',
                  'parallax': parallax and bool(depth), 'subject': _subject_box(path),
                  'particles': int(shot.get('particles', 40)),
                  'light': [round(float(light[0]), 3), round(float(light[1]), 3)],
                  'label': str(shot.get('label') or 'Illustrative'),
                  'start': float(shot.get('start') or 0.0),
                  'len': round(float(shot.get('end') or 0.0) - float(shot.get('start') or 0.0), 3),
                  'layout': str(layout)}
    if depth:
        definition['depth'] = depth                    # omitted when no model: the page moves flat
    env['layers'][key] = definition
    shot['layers'].append({'key': key, 'type': 'image', 'slot': 'frame'})
