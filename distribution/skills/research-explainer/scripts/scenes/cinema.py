"""Cinema scene pack: the film's opening.

A cinematic three.js pass over the real molecule of the run - a protein or nucleic acid from a
PDB/mmCIF file, or a small molecule from the SDF the pipeline wrote for a SMILES structure. The
geometry is built from the actual coordinates (`shapes.py`), never an invented shape.

Storyboard shot schema (see README.md in the pack root for the full story):

    {"kind": "cinema", "structure": "fab", "look": "pearl", "focus": ["A/58"],
     "camera": [[0, {"angle": -30, "zoom": 1.0, "slide": 0}],
                [1, {"angle": 20, "zoom": 1.25, "slide": 0.2}]]}

`look` is one of `pearl` (ivory and gold), `ice` (icy blue with white sparkles), `dusk` (warm
rose and violet) or `slate` (neutral grey and blue, for proteins). `focus` names residues
("chain/number") drawn as lit sticks. `camera` keys take seconds or a fraction of the shot when
1 or less, with `angle` in degrees, `zoom` and `slide` (a dolly toward the focused residues).
"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

KINDS = ('cinema',)
LOOKS = ('pearl', 'ice', 'dusk', 'slate')
COORDINATES = {'.pdb', '.ent', '.cif', '.mmcif', '.sdf'}
RESIDUE = re.compile(r'^[A-Za-z0-9]{1,4}/\d{1,5}$')
# the hero slot rectangles, mirroring SLOTS in stage/stage.js, for the layer's canvas size
FRAME = (1920, 1080)            # the opening fills the whole frame, as footage does

for _parent in (Path(__file__).resolve().parent.parent,):
    if str(_parent) not in sys.path:                       # shapes.py lives beside scenes/
        sys.path.insert(0, str(_parent))


def _camera_keys(shot) -> list:
    """Camera keys for the stage: [[seconds, {angle (radians), zoom, slide}], ...]."""
    length = max(0.4, shot['end'] - shot['start'])
    keys = []
    for time, state in shot.get('camera') or []:
        at = time * length if time <= 1 else time
        keys.append([round(at, 3), {'angle': math.radians(state.get('angle', 0)),
                                    'zoom': state.get('zoom', 1),
                                    'slide': state.get('slide', 0)}])
    if not keys:
        keys = [[0, {'angle': math.radians(-30), 'zoom': 1.0, 'slide': 0.0}],
                [round(length, 3), {'angle': math.radians(25), 'zoom': 1.25, 'slide': 0.1}]]
    return keys


def layers(shot, beat, kit, env) -> None:
    """Build the cinema layer for one shot: geometry from the real coordinates, plus camera keys."""
    ref = shot.get('structure')
    spec = (env['structures'] or {}).get(ref)
    if not spec:
        raise ValueError(f"shot {shot['id']}: structure {ref!r} is not defined in storyboard.structures")
    file = Path(spec['file'])
    if not file.is_file():
        raise ValueError(f"shot {shot['id']}: structure file is missing: {spec['file']}")
    import shapes
    geometry = shapes.build(file, shot.get('focus') or [])
    length = round(shot['end'] - shot['start'], 3)
    key = f"cinema:{shot['id']}"
    env['layers'][key] = {'type': 'cinema', 'geometry': geometry,
                          'look': shot.get('look') or 'pearl',
                          'camera': {'keys': _camera_keys(shot)},
                          'length': length, 'start': round(shot['start'], 3),
                          'width': FRAME[0], 'height': FRAME[1]}
    shot['layers'].append({'key': key, 'type': 'cinema', 'slot': 'frame'})


def check(shot, tag, add, storyboard, claims) -> None:
    """Gate rules: a known structure with a coordinate file, a known look, sane camera keys."""
    ref = shot.get('structure')
    structures = storyboard.get('structures') or {}
    if ref not in structures:
        add(f'{tag}: structure {ref!r} is not defined in storyboard.structures')
        return
    spec = structures[ref] or {}
    if not spec.get('smiles'):                             # SMILES become an SDF before the stage runs
        name = str(spec.get('file') or '')
        suffix = Path(name).suffix.lower()
        if suffix not in COORDINATES:
            add(f'{tag}: structure {ref!r} is not a coordinate file '
                f'(want {sorted(COORDINATES)}, got {suffix or "no suffix"})')
        elif not (Path(name).is_file() or Path(name).expanduser().is_file()):
            add(f'{tag}: structure file is missing: {name}')
    look = shot.get('look') or 'pearl'
    if look not in LOOKS:
        add(f'{tag}: look {look!r} is not one of {sorted(LOOKS)}')
    for name in shot.get('focus') or []:
        if not RESIDUE.fullmatch(str(name)):
            add(f'{tag}: focus entry {name!r} is not a chain/number residue name like "A/58"')
    keys = shot.get('camera') or []
    malformed = any(len(cue) != 2 or not isinstance(cue[1], dict) for cue in keys)
    if malformed:
        add(f'{tag}: camera keys are [time, {{angle, zoom, slide}}] pairs')
    if len(keys) < 2:
        add(f'{tag}: a cinema shot needs at least two camera keys')
    elif not malformed:
        for time, _state in keys:
            if not isinstance(time, (int, float)) or isinstance(time, bool) or time < 0:
                add(f'{tag}: camera key times must be seconds or a fraction of the shot, from 0')
                break
