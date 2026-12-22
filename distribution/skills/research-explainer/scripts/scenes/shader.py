"""Generic procedural GLSL shader scene pack.

Allows any shot with ``{"kind": "shader", "frag": "..."}`` or
``{"kind": "shader", "frag_path": "relative/to/storyboard.frag"}`` to render
bespoke procedural WebGL visuals on the stage.
"""
from pathlib import Path

KINDS = ('shader',)


def _resolve_frag(shot, folder=None):
    frag = str(shot.get('frag') or '').strip()
    if frag:
        return frag
    frag_path = str(shot.get('frag_path') or '').strip()
    if not frag_path or folder is None:
        return ''
    target = (Path(folder) / frag_path).resolve()
    if not target.is_file():
        return ''
    return target.read_text(encoding='utf-8').strip()


def layers(shot, beat, kit, env):
    key = f"shader:{beat['id']}"
    frag = _resolve_frag(shot, env.get('folder'))
    duration = max(0.01, float(beat.get('end', 1) - beat.get('start', 0)))
    env['layers'][key] = {
        'type': 'shader',
        'frag': frag,
        'seed': float(shot.get('seed') or 0.0),
        'duration': duration,
    }
    shot['layers'].append({
        'key': key,
        'type': 'shader',
        'slot': shot.get('slot') or 'full',
        'start': float(beat.get('start', 0)),
    })


def check(shot, tag, add, storyboard, claims, folder=None):
    frag = _resolve_frag(shot, folder)
    if not frag:
        add(f'{tag}: a shader shot needs non-empty `frag` GLSL source or a valid `frag_path`')
