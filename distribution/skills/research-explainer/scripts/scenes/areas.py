"""Scene packs for research areas the pipeline does not serve yet.

One module, five shot kinds, so a run from any field can become a full video:

    route     a reaction route as a tree rooted at the target: compounds drawn from SMILES,
              steps as edges with condition labels and a ledger score beside each step; the
              tree grows step by step, and a rejected branch is dimmed and struck
    spectrum  a two-column data file drawn as a trace that grows while the narration speaks,
              its top peaks labelled on cue with values read from the file
    tracks    sequence and annotation tracks: coloured segments from an annotation table, a
              position ruler, mutation markers, a window that pans and zooms on cue; letters
              appear only inside a zoomed-in window
    lattice   a crystal lattice from a cell and an atom list: unit cell edges, atoms as circles
              sized by element, an oblique projection that turns slowly, a legend by element
    panel     result images shown honestly: no camera move, a scale bar when the storyboard
              gives micrometres per pixel, a small caption, an optional zoom on cue

Every number a kind prints is either the value of a claim in the ledger or is read from the
result file the shot names; every result file a shot names is read by at least one claim in
the ledger, so the ledger verification in plan.py confirms the file and its columns before
anything renders. `check` rejects the rest: unknown claims, bad SMILES, windows outside the
file's coordinates, and more items than fit the frame.
"""
from __future__ import annotations

import csv
import math
import re
from pathlib import Path
from typing import Any

NUMBER = re.compile(r'\d+(?:\.\d+)?')
IDENTIFIER = re.compile(r'\S*(?:[A-Za-z]+\d|\d+[A-Za-z])\S*')
WORD = re.compile(r"[\w’'-]+", re.UNICODE)
# a locant inside a chemical name ("4-methoxybiphenyl", "2,6-disubstituted") is nomenclature, not a quantity
LOCANT = re.compile(r"(?<![\w.])\d+(?:,\d+)*'?-(?=[A-Za-z])")


def words_of(text: str) -> list[str]:
    return WORD.findall(str(text or ''))

# the frame the kinds draw in: the `full` slot of a top-layout beat (x 188, y 250, w 1544, h 610)
FRAME_W, FRAME_H = 1544, 610


# ---------------------------------------------------------------- shared helpers

def _numbers_in(text: Any) -> list[str]:
    cleaned = IDENTIFIER.sub(' ', str(text or ''))
    return NUMBER.findall(LOCANT.sub(' ', cleaned))


def _shown_forms(claims: dict[str, dict[str, Any]]) -> set[str]:
    """Every string form of a ledger value the storyboard may print."""
    forms = set()
    for claim in claims.values():
        for key in ('show', 'value'):
            if claim.get(key) is not None:
                forms.add(str(claim[key]))
    return forms


def _check_numbers(text: Any, tag: str, what: str, claims: dict[str, dict[str, Any]], add) -> None:
    """A number printed on screen must be a form of a ledger value."""
    shown = _shown_forms(claims)
    for token in _numbers_in(text):
        if not any(value == token or value.rstrip('0').rstrip('.') == token for value in shown):
            add(f'{tag}: {what} shows the number {token}, which is not in the claims ledger')


def _chem():
    try:
        import chem
        chem.parse('C')
    except (ImportError, ValueError):
        return None
    return chem


def _resolve(folder: Any, name: str) -> Path:
    path = Path(str(name)).expanduser()
    return path if path.is_absolute() else Path(folder) / path


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline='', encoding='utf-8-sig') as handle:
        return list(csv.DictReader(handle))


def _require_file(name: Any, tag: str, what: str, claims: dict[str, dict[str, Any]], add) -> None:
    """A shot that names a result file must name one the ledger reads, so the file is verified."""
    if not name:
        add(f'{tag}: {what} needs a result file')
        return
    want = Path(str(name)).name
    if not any(Path(str(c.get('source_file') or '')).name == want for c in claims.values()):
        add(f'{tag}: {what} names {want}, but no claim in the ledger reads from it, so nothing verifies it')


def _claim_number(claim: dict[str, Any]) -> float:
    return float(claim['value'])


def _show(claims: dict[str, dict[str, Any]], identifier: str, decimals: int = 2) -> str:
    claim = claims[identifier]
    if claim.get('show') not in (None, ''):
        return str(claim['show'])
    return f"{float(claim['value']):.{decimals}f}"


def _pack_cue(kit, cues, identifier: str, key: str, beat, explicit, shot, action: str, names: set,
              at_prev: float | None, order: int, step: float = 0.5, lead: float | None = None,
              within: float = 0.45) -> tuple[str, float]:
    """A cue on its named word when the beat has one, else in sequence after the shot begins.

    Returns the cue id and the time it lands, so the next item can follow it.
    """
    cue = next((c for c in explicit if c.get('action') == action and kit._target(c) in names), None)
    if cue is not None:
        at = kit._time_on(beat, cue, kit.LEAD if lead is None else lead)
    elif at_prev is not None:
        at = at_prev + step
    else:
        at = shot['start'] + kit.LEAD + 0.25 + step * order
    return kit._cue(cues, identifier, at, key, action, within), at


# ------------------------------------------------------------------------ route

ROUTE_COMPOUNDS_MAX = 8
ROUTE_STEPS_MAX = 6
ROUTE_COUNT_MAX = 3
_BOX = (210, 150)                    # a compound drawing, on-screen size
_TARGET_BOX = (220, 170)
_X_RIGHT, _X_LEFT = 1330, 640        # where a route's compounds sit
_ROWS = {1: [260.0], 2: [190.0, 440.0], 3: [140.0, 320.0, 500.0]}


def _check_route(shot, tag, add, storyboard, claims) -> None:
    compounds = shot.get('compounds') or {}
    routes = shot.get('routes') or []
    target = shot.get('target') or {}
    if not compounds or not routes:
        add(f'{tag}: a route needs compounds and at least one route')
        return
    if len(compounds) > ROUTE_COMPOUNDS_MAX:
        add(f'{tag}: at most {ROUTE_COMPOUNDS_MAX} compounds fit; this has {len(compounds)}')
    if len(routes) > ROUTE_COUNT_MAX:
        add(f'{tag}: at most {ROUTE_COUNT_MAX} routes fit; this has {len(routes)}')
    steps_total = sum(len(r.get('steps') or []) for r in routes)
    if not 1 <= steps_total <= ROUTE_STEPS_MAX:
        add(f'{tag}: a route shows one to {ROUTE_STEPS_MAX} steps; this has {steps_total}')
    chem = _chem()
    for ref, spec in compounds.items():
        if not str(spec.get('label') or '').strip():
            add(f'{tag}: compound {ref!r} needs a label')
        _check_numbers(spec.get('label'), tag, f'compound {ref!r} label', claims, add)
        if not str(spec.get('smiles') or '').strip():
            add(f'{tag}: compound {ref!r} needs SMILES to draw')
        elif chem is not None:
            try:
                chem.parse(spec['smiles'])
            except ValueError as error:
                add(f'{tag}: compound {ref!r}: {error}')
    if target.get('ref') not in compounds:
        add(f'{tag}: the target {target.get("ref")!r} is not a compound this shot defines')
    _check_numbers(target.get('label'), tag, 'the target label', claims, add)
    for route in routes:
        rid = str(route.get('id') or '?')
        steps = route.get('steps') or []
        if not steps:
            add(f'{tag}: route {rid!r} needs at least one step')
            continue
        for number, step in enumerate(steps, 1):
            where = f'step {step.get("id") or number} of route {rid!r}'
            for end in ('from', 'to'):
                if step.get(end) not in compounds:
                    add(f'{tag}: {where} names unknown compound {step.get(end)!r}')
            if not str(step.get('condition') or '').strip():
                add(f'{tag}: {where} needs a condition label')
            _check_numbers(step.get('condition'), tag, f'{where} condition', claims, add)
            score = step.get('score')
            if not score:
                add(f'{tag}: {where} needs a score claim from the ledger')
            elif score not in claims:
                add(f'{tag}: {where} score {score!r} is not in the ledger')
            elif not isinstance(claims[score].get('value'), (int, float)) or isinstance(claims[score].get('value'), bool):
                add(f'{tag}: {where} score {score!r} is not a number in the ledger')


def _route_layers(shot, beat, kit, env) -> None:
    import chem
    layers, cues = env['layers'], env['cues']
    explicit, claims = env['explicit'], env['claims']
    key = f"route:{shot['id']}"
    if key in layers:
        shot['layers'].append({'key': key, 'type': 'route', 'slot': 'full'})
        return
    compounds = shot['compounds']
    target_ref = shot['target']['ref']
    routes = shot['routes']
    rows = _ROWS[min(len(routes), 3)]
    target_cy = sum(rows) / len(rows)

    def compound_image(ref: str) -> str:
        return chem.depict(compounds[ref]['smiles'], width=440, height=320)

    def positions(route: dict) -> dict[str, float]:
        refs = [route['steps'][0]['from']]
        for step in route['steps']:
            if step['to'] != target_ref and step['to'] not in refs:
                refs.append(step['to'])
        count = len(refs)
        span = _X_RIGHT - _X_LEFT
        return {ref: (_X_RIGHT if count == 1 else _X_RIGHT - span * i / (count - 1)) for i, ref in enumerate(refs)}

    cue_target = f'{key}:target'
    cue = next((c for c in explicit if c.get('action') == 'show' and kit._target(c) in {'target', target_ref,
                compounds[target_ref].get('label')}), None)
    target_at = kit._time_on(beat, cue, kit.LEAD) if cue else shot['start'] + kit.LEAD
    kit._cue(cues, cue_target, target_at, key, 'show')

    built_routes, order = [], 0
    for ri, route in enumerate(routes):
        rid, cy = str(route['id']), rows[min(ri, len(rows) - 1)]
        xs = positions(route)
        built = {'id': rid, 'label': str(route.get('label') or rid).upper(), 'rejected': bool(route.get('rejected')),
                 'y': cy, 'compounds': [], 'steps': []}
        at_prev = None
        for step in route['steps']:
            sid = str(step.get('id') or f'{rid}{len(built["steps"]) + 1}')
            to_label = compounds[step['to']]['label'] if step['to'] != target_ref else shot['target'].get('label')
            names = {sid, f'route/{rid}', f'route/{rid}/{sid}', to_label, rid}
            cue_id, at_prev = _pack_cue(kit, cues, f'{key}:s:{sid}', key, beat, explicit, shot, 'show',
                                        names, at_prev, order, step=0.55)
            order += 1
            x1 = xs[step['from']] - _BOX[0] / 2 - 8
            x2 = (50 + _TARGET_BOX[0] + 8) if step['to'] == target_ref else xs[step['to']] + _BOX[0] / 2 + 8
            y2 = target_cy if step['to'] == target_ref else cy
            built['steps'].append({
                'id': sid, 'from': step['from'], 'to': step['to'],
                'condition': str(step.get('condition') or ''), 'cue': cue_id, 'at': round(at_prev, 3),
                'x1': round(x1, 1), 'x2': round(x2, 1), 'y1': cy, 'y2': round(y2, 1),
                'score': _show(claims, step['score']),
                'score_note': str(claims[step['score']].get('label') or '')})
            if step['to'] != target_ref and not any(c['ref'] == step['to'] for c in built['compounds']):
                built['compounds'].append({'ref': step['to'], 'label': to_label, 'image': compound_image(step['to']),
                                           'x': round(xs[step['to']], 1), 'y': cy, 'cue': cue_id})
            if step['from'] != target_ref and not any(c['ref'] == step['from'] for c in built['compounds']):
                built['compounds'].insert(0, {'ref': step['from'], 'label': compounds[step['from']]['label'],
                                              'image': compound_image(step['from']),
                                              'x': round(xs[step['from']], 1), 'y': cy, 'cue': cue_id})
        built_routes.append(built)

    layers[key] = {
        'type': 'route',
        'target': {'ref': target_ref, 'label': shot['target'].get('label') or compounds[target_ref]['label'],
                   'image': compound_image(target_ref), 'x': 50, 'y': round(target_cy - _TARGET_BOX[1] / 2, 1),
                   'cx': 50 + _TARGET_BOX[0] / 2, 'cy': round(target_cy, 1), 'cue': cue_target},
        'routes': built_routes,
        'legend': ['step score from the ledger', 'rejected branch'],
    }
    shot['layers'].append({'key': key, 'type': 'route', 'slot': 'full'})


# --------------------------------------------------------------------- spectrum

SPECTRUM_PEAKS_MAX = 6
_PLOT = {'x': 170, 'y': 86, 'w': 1330, 'h': 424}          # plot area inside the 1544x610 frame


def _check_spectrum(shot, tag, add, storyboard, claims) -> None:
    _require_file(shot.get('file'), tag, 'a spectrum', claims, add)
    _check_numbers(shot.get('title'), tag, 'the spectrum title', claims, add)
    file_name = Path(str(shot.get('file') or '')).name
    peaks = shot.get('peaks') or []
    if len(peaks) > SPECTRUM_PEAKS_MAX:
        add(f'{tag}: at most {SPECTRUM_PEAKS_MAX} peaks fit; this has {len(peaks)}')
    for number, peak in enumerate(peaks, 1):
        where = f'peak {number} (near {peak.get("near")})'
        near = peak.get('near')
        if not isinstance(near, (int, float)) or isinstance(near, bool):
            add(f'{tag}: {where} needs a numeric "near" position in the file\'s x units')
        if peak.get('side') not in (None, '', 'left', 'right'):
            add(f'{tag}: {where} side must be "left" or "right"')
        claim = peak.get('claim')
        if not claim:
            add(f'{tag}: {where} needs a claim in the ledger that reads the row it names')
        elif claim not in claims:
            add(f'{tag}: {where} claim {claim!r} is not in the ledger')
        elif Path(str(claims[claim].get('source_file') or '')).name != file_name:
            add(f'{tag}: {where} claim {claim!r} reads from {claims[claim].get("source_file")!r}, not the spectrum file')


def _nice_ticks(lo: float, hi: float, count: int = 5) -> list[float]:
    """A few round tick values between lo and hi."""
    span = max(1e-9, hi - lo)
    raw = span / max(1, count)
    magnitude = 10 ** math.floor(math.log10(raw))
    step = magnitude
    for multiple in (1, 2, 2.5, 5, 10):
        if raw <= multiple * magnitude:
            step = multiple * magnitude
            break
    first = math.ceil(lo / step) * step
    return [round(first + i * step, 10) for i in range(int(math.floor((hi - first) / step)) + 1)
            if lo - 1e-9 <= first + i * step <= hi + 1e-9]


def _tick_label(value: float) -> str:
    return f'{value:g}'


def _spectrum_layers(shot, beat, kit, env) -> None:
    layers, cues, explicit = env['layers'], env['cues'], env['explicit']
    key = f"spectrum:{shot['id']}"
    path = _resolve(env['folder'], shot['file'])
    if not path.is_file():
        raise ValueError(f"spectrum {shot['id']}: result file not found: {shot['file']}")
    rows = _read_rows(path)
    columns = list(rows[0].keys()) if rows else []
    if len(columns) < 2:
        raise ValueError(f"spectrum {shot['id']}: {shot['file']} needs two columns of data; it has {columns}")
    try:
        data = [(float(row[columns[0]]), float(row[columns[1]])) for row in rows]
    except (TypeError, ValueError) as error:
        raise ValueError(f"spectrum {shot['id']}: {shot['file']} does not read as two numeric columns: {error}")
    if len(data) < 8:
        raise ValueError(f"spectrum {shot['id']}: {shot['file']} holds {len(data)} points; a trace needs at least 8")
    data.sort(key=lambda point: point[0])
    if len(data) > 700:                       # bin and keep the loudest point of each bin, peaks survive
        binned, size = [], len(data) / 700
        for index in range(700):
            window = data[round(index * size):max(round((index + 1) * size), round(index * size) + 1)]
            binned.append(max(window, key=lambda point: point[1]))
        data = binned

    x0, x1 = data[0][0], data[-1][0]
    span = max(1e-9, x1 - x0)
    ymax = max(y for _, y in data) or 1.0
    reverse = bool(shot.get('reverse'))
    plot = _PLOT
    baseline = plot['y'] + plot['h']

    def project(x: float, y: float) -> tuple[float, float]:
        fx = (x1 - x) / span if reverse else (x - x0) / span
        return plot['x'] + fx * plot['w'], baseline - (y / ymax) * (plot['h'] - 70)

    points = [[round(px, 1), round(py, 1)] for px, py in (project(x, y) for x, y in data)]
    if reverse:
        points.reverse()                      # the trace draws high ppm to low, the way the axis reads

    cue = next((c for c in explicit if c.get('action') == 'show'
                and kit._target(c) in {'trace', 'spectrum', Path(shot['file']).name}), None)
    trace_at = kit._time_on(beat, cue, kit.LEAD) if cue else shot['start'] + kit.LEAD
    seconds = float(shot.get('draw_seconds') or min(2.4, max(1.2, (shot['end'] - shot['start']) * 0.5)))
    trace_cue = kit._cue(cues, f'{key}:trace', trace_at, key, 'show', max(0.6, seconds))

    peaks, at_prev = [], None
    for number, spec in enumerate(shot.get('peaks') or [], 1):
        tol = float(spec.get('tol') or span * 0.025)
        window = [(x, y) for x, y in data if abs(x - spec['near']) <= tol]
        if not window:
            raise ValueError(f"spectrum {shot['id']}: no point of {shot['file']} lies within {tol:g} of {spec['near']}")
        peak_x, peak_y = max(window, key=lambda point: point[1])
        floor = sorted(point[1] for point in window)[len(window) // 2]
        if peak_y - floor < max(0.05 * ymax, 1e-9):
            raise ValueError(f"spectrum {shot['id']}: no clear peak near {spec['near']} in {shot['file']}; the loudest "
                             f"point there sits only {peak_y - floor:.3g} above the local floor")
        claim = env['claims'][spec['claim']]
        decimals = int(spec.get('decimals', 2))
        label = str(claim.get('show') or f'{peak_x:.{decimals}f}')
        px, py = project(peak_x, peak_y)
        frac = (px - plot['x']) / plot['w']
        at = trace_at + seconds * min(0.98, max(0.05, frac))
        found = next((c for c in explicit if c.get('action') == 'show'
                      and kit._target(c) in {spec['claim'], label, f'peak/{number}'}), None)
        if found is not None:
            at = kit._time_on(beat, found, kit.LEAD)
        elif at_prev is not None and at < at_prev + 0.3:
            at = at_prev + 0.3
        at_prev = at
        cue_id = kit._cue(cues, f'{key}:peak:{number}', at, key, 'show')
        peaks.append({'x': round(px, 1), 'y': round(py, 1), 'label': label, 'cue': cue_id, 'at': round(at, 3),
                      'side': spec.get('side') or ('left' if reverse and number == 1 else None),
                      'baseline': baseline})

    layers[key] = {
        'type': 'spectrum',
        'title': str(shot.get('title') or ''),
        'x_unit': str(shot.get('x_unit') or ''), 'y_unit': str(shot.get('y_unit') or ''),
        'plot': plot, 'baseline': baseline, 'points': points,
        'ticks_x': [[round(project(value, 0)[0], 1), _tick_label(value)] for value in _nice_ticks(x0, x1)],
        'ticks_y': [[round(project(0, value)[1], 1), _tick_label(value)]
                    for value in _nice_ticks(0, max(ymax * 0.96, 1e-9), 3)],
        'trace': {'cue': trace_cue, 'at': round(trace_at, 3), 'seconds': round(seconds, 3)},
        'peaks': peaks,
    }
    shot['layers'].append({'key': key, 'type': 'spectrum', 'slot': 'full'})


# ----------------------------------------------------------------------- tracks

TRACKS_MAX, SEGMENTS_MAX, MARKERS_MAX = 4, 24, 6
_LANE = {'x': 330, 'w': 1170}
_ROW0, _ROW_STEP, _BAR_H = 150.0, 110.0, 42.0


def _check_tracks(shot, tag, add, storyboard, claims) -> None:
    _require_file(shot.get('file'), tag, 'tracks', claims, add)
    for name in ('window', 'zoom'):
        bounds = shot.get(name) or {}
        for end in ('start', 'end'):
            value = bounds.get(end)
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                add(f'{tag}: {name}.{end} must be a position in the file\'s coordinates')
        if (isinstance(bounds.get('start'), (int, float)) and isinstance(bounds.get('end'), (int, float))
                and bounds['start'] >= bounds['end']):
            add(f'{tag}: {name}.start must be below {name}.end')
    markers = shot.get('markers') or []
    if len(markers) > MARKERS_MAX:
        add(f'{tag}: at most {MARKERS_MAX} markers fit; this has {len(markers)}')
    file_name = Path(str(shot.get('file') or '')).name
    for number, marker in enumerate(markers, 1):
        where = f'marker {number} ({marker.get("label")})'
        pos = marker.get('pos')
        if not isinstance(pos, (int, float)) or isinstance(pos, bool):
            add(f'{tag}: {where} needs a numeric position')
        if len(words_of(str(marker.get('label') or ''))) > 5:
            add(f'{tag}: {where} label must be at most five words')
        _check_numbers(marker.get('label'), tag, f'{where} label', claims, add)
        claim = marker.get('claim')
        if not claim:
            add(f'{tag}: {where} needs a claim in the ledger that reads its row')
        elif claim not in claims:
            add(f'{tag}: {where} claim {claim!r} is not in the ledger')
        elif Path(str(claims[claim].get('source_file') or '')).name != file_name:
            add(f'{tag}: {where} claim {claim!r} reads from {claims[claim].get("source_file")!r}, not the annotation file')
    if shot.get('sequence') and not (shot['sequence'].get('file')):
        add(f'{tag}: sequence needs the file it reads its letters from')


def _tracks_layers(shot, beat, kit, env) -> None:
    layers, cues, explicit = env['layers'], env['cues'], env['explicit']
    key = f"tracks:{shot['id']}"
    path = _resolve(env['folder'], shot['file'])
    if not path.is_file():
        raise ValueError(f"tracks {shot['id']}: annotation file not found: {shot['file']}")
    rows = _read_rows(path)
    if not rows:
        raise ValueError(f"tracks {shot['id']}: {shot['file']} holds no rows")
    columns = set(rows[0].keys())
    needed = {'name', 'start', 'end', 'kind'}
    if not needed <= columns:
        raise ValueError(f"tracks {shot['id']}: {shot['file']} needs the columns {sorted(needed)}; it has {sorted(columns)}")
    segments, markers_in_file = [], []
    for row in rows:
        try:
            start, end = int(float(row['start'])), int(float(row['end']))
        except (TypeError, ValueError) as error:
            raise ValueError(f"tracks {shot['id']}: segment {row.get('name')!r} has a position that is not a number: {error}")
        if str(row['kind']) == 'marker':                     # marker rows carry positions, not spans
            markers_in_file.append(row)
            continue
        if end <= start:
            raise ValueError(f"tracks {shot['id']}: segment {row['name']!r} has start {start} above end {end}")
        segments.append({'name': str(row['name']), 'start': start, 'end': end,
                         'kind': str(row['kind']), 'track': str(row.get('track') or 'features')})
    if len(segments) > SEGMENTS_MAX:
        raise ValueError(f"tracks {shot['id']}: at most {SEGMENTS_MAX} segments fit; {shot['file']} has {len(segments)}")
    track_names = []
    for segment in segments:
        if segment['track'] not in track_names:
            track_names.append(segment['track'])
    if len(track_names) > TRACKS_MAX:
        raise ValueError(f"tracks {shot['id']}: at most {TRACKS_MAX} tracks fit; the file names {len(track_names)}")

    lo = min([s['start'] for s in segments] + [int(float(m['start'])) for m in markers_in_file] or [0])
    hi = max([s['end'] for s in segments] + [int(float(m['start'])) for m in markers_in_file] or [1])
    window = shot.get('window')
    if window and (window['end'] < lo or window['start'] > hi):
        raise ValueError(f"tracks {shot['id']}: window {window['start']}–{window['end']} never shows any of "
                         f"{shot['file']} ({lo}–{hi})")
    zoom = shot.get('zoom')
    if zoom and (zoom['start'] < lo - (hi - lo) * 0.02 or zoom['end'] > hi + (hi - lo) * 0.02):
        raise ValueError(f"tracks {shot['id']}: zoom {zoom['start']}–{zoom['end']} points outside the "
                         f"coordinates of {shot['file']} ({lo}–{hi})")

    # sequence letters: a two-column file of position and base
    pairs = []
    seq_spec = shot.get('sequence') or {}
    if seq_spec.get('file'):
        spath = _resolve(env['folder'], seq_spec['file'])
        if not spath.is_file():
            raise ValueError(f"tracks {shot['id']}: sequence file not found: {seq_spec['file']}")
        srows = _read_rows(spath)
        if not srows:
            raise ValueError(f"tracks {shot['id']}: {seq_spec['file']} holds no rows")
        scols = list(srows[0].keys())
        if len(scols) < 2:
            raise ValueError(f"tracks {shot['id']}: {seq_spec['file']} needs a position column and a base column")
        try:
            pairs = [[int(float(r[scols[0]])), str(r[scols[1]])[:1].upper()] for r in srows]
        except (TypeError, ValueError) as error:
            raise ValueError(f"tracks {shot['id']}: {seq_spec['file']} does not read as positions and letters: {error}")
        pairs.sort()

    cue = next((c for c in explicit if c.get('action') == 'show' and kit._target(c) in {'zoom', 'focus'}), None)
    zoom_at = kit._time_on(beat, cue, kit.LEAD) if cue else shot['start'] + kit.LEAD + 0.9
    zoom_cue = kit._cue(cues, f'{key}:zoom', zoom_at, key, 'show', 0.9)

    built_tracks, order = [], 0
    for ti, name in enumerate(track_names):
        y = _ROW0 + ti * _ROW_STEP
        built = {'label': name, 'y': y, 'segments': []}
        for segment in segments:
            if segment['track'] != name:
                continue
            names = {segment['name'], f'segment/{order}'}
            cue_id, at = _pack_cue(kit, cues, f'{key}:s:{order}', key, beat, explicit, shot, 'show',
                                   names, None, order, step=0.4)
            built['segments'].append({**segment, 'cue': cue_id, 'at': round(at, 3)})
            order += 1
        built_tracks.append(built)

    seq_y = _ROW0 + len(track_names) * _ROW_STEP + 18
    built_markers = []
    for mi, marker in enumerate(shot.get('markers') or []):
        claim = env['claims'][marker['claim']]
        if not isinstance(claim.get('value'), (int, float)) or abs(float(claim['value']) - marker['pos']) > 1e-9:
            raise ValueError(f"tracks {shot['id']}: marker {marker['label']!r} at {marker['pos']} is not the "
                             f"value of claim {marker['claim']} ({claim.get('value')})")
        names = {marker.get('label'), marker['claim'], f'marker/{mi}'}
        cue_id, _ = _pack_cue(kit, cues, f'{key}:m:{mi}', key, beat, explicit, shot, 'show',
                              names, None, order + mi, step=0.4)
        built_markers.append({'pos': marker['pos'], 'label': str(marker.get('label') or ''), 'cue': cue_id,
                              'y': seq_y + 84})

    layers[key] = {
        'type': 'tracks',
        'unit': str(shot.get('unit') or ''),
        'lane': _LANE,
        'tracks': built_tracks,
        'markers': built_markers,
        'window': {'start': shot['window']['start'], 'end': shot['window']['end']},
        'zoom': {'start': shot['zoom']['start'], 'end': shot['zoom']['end'],
                 'cue': zoom_cue, 'at': round(zoom_at, 3)},
        'sequence': ({'pairs': pairs, 'limit': int(seq_spec.get('limit', 120)), 'y': seq_y} if pairs else None),
    }
    shot['layers'].append({'key': key, 'type': 'tracks', 'slot': 'full'})


# ---------------------------------------------------------------------- lattice

LATTICE_ATOMS_MAX = 150
_CELL_KEYS = ('a', 'b', 'c', 'alpha', 'beta', 'gamma')
_COVALENT = {'H': 0.31, 'B': 0.84, 'C': 0.76, 'N': 0.71, 'O': 0.66, 'F': 0.57, 'Na': 1.66, 'Mg': 1.41,
             'Al': 1.21, 'Si': 1.11, 'P': 1.07, 'S': 1.05, 'Cl': 1.02, 'K': 2.03, 'Ca': 1.76, 'Ti': 1.60,
             'V': 1.25, 'Cr': 1.39, 'Mn': 1.39, 'Fe': 1.32, 'Co': 1.26, 'Ni': 1.24, 'Cu': 1.32, 'Zn': 1.22,
             'Se': 1.20, 'Zr': 1.66, 'Mo': 1.54, 'Ag': 1.44, 'Sn': 1.39, 'W': 1.62, 'Pt': 1.39, 'Pb': 1.54}
_COLOURS = {'C': '#b8c2d0', 'N': '#8fb4ff', 'O': '#ff8a73', 'S': '#f5d066', 'F': '#99e699', 'Cl': '#99e699',
            'P': '#ffb373', 'Se': '#d98cd9', 'Si': '#cc7a4d', 'Fe': '#e08a7a', 'Cu': '#e8a06a', 'Zn': '#9aa7b8',
            'Mo': '#8fb4ff', 'W': '#7fd0c8', 'Ti': '#9cc7f5'}
_NAMES = {'Mo': 'Molybdenum', 'W': 'Tungsten', 'S': 'Sulfur', 'O': 'Oxygen', 'N': 'Nitrogen', 'C': 'Carbon',
          'Se': 'Selenium', 'Si': 'Silicon', 'P': 'Phosphorus', 'Fe': 'Iron', 'Cu': 'Copper', 'Zn': 'Zinc',
          'Ti': 'Titanium', 'Cl': 'Chlorine', 'F': 'Fluorine', 'H': 'Hydrogen', 'B': 'Boron'}


def _check_lattice(shot, tag, add, storyboard, claims) -> None:
    _require_file(shot.get('file'), tag, 'a lattice', claims, add)
    cif = str(shot.get('file') or '').lower().endswith('.cif')
    cell_claims = shot.get('cell_claims') or {}
    if not cif and not cell_claims:
        add(f'{tag}: a CSV atom list carries no cell; give cell_claims so a, b, c and the angles come from the ledger')
    for name in cell_claims:
        if name not in _CELL_KEYS:
            add(f'{tag}: cell_claims keys are {list(_CELL_KEYS)}; found {name!r}')
            continue
        claim = cell_claims[name]
        if claim not in claims:
            add(f'{tag}: cell claim {name!r} → {claim!r} is not in the ledger')
        elif not isinstance(claims[claim].get('value'), (int, float)) or isinstance(claims[claim].get('value'), bool):
            add(f'{tag}: cell claim {name!r} → {claim!r} is not a number in the ledger')


def _cell_basis(cell: dict[str, float]) -> list[list[float]]:
    """Cartesian vectors of the cell edges a, b, c from its lengths and angles."""
    al, be, ga = (math.radians(cell[k]) for k in ('alpha', 'beta', 'gamma'))
    cx = cell['c'] * math.cos(be)
    cy = cell['c'] * (math.cos(al) - math.cos(be) * math.cos(ga)) / math.sin(ga)
    cz = math.sqrt(max(cell['c'] ** 2 - cx * cx - cy * cy, 0.0))
    return [[cell['a'], 0.0, 0.0],
            [cell['b'] * math.cos(ga), cell['b'] * math.sin(ga), 0.0],
            [cx, cy, cz]]


def _lattice_layers(shot, beat, kit, env) -> None:
    layers, cues, explicit = env['layers'], env['cues'], env['explicit']
    claims = env['claims']
    key = f"lattice:{shot['id']}"
    path = _resolve(env['folder'], shot['file'])
    if not path.is_file():
        raise ValueError(f"lattice {shot['id']}: structure file not found: {shot['file']}")
    cell_claims = shot.get('cell_claims') or {}
    if path.suffix.lower() == '.cif':
        try:
            import gemmi
            structure = gemmi.read_small_structure(str(path))
        except Exception as error:
            raise ValueError(f"lattice {shot['id']}: {shot['file']} does not read as a CIF: {error}")
        cell = {'a': structure.cell.a, 'b': structure.cell.b, 'c': structure.cell.c,
                'alpha': structure.cell.alpha, 'beta': structure.cell.beta, 'gamma': structure.cell.gamma}
        for name in cell_claims:                       # the ledger must agree with the file
            value = float(claims[cell_claims[name]]['value'])
            if abs(value - float(cell[name])) > 1e-3:
                raise ValueError(f"lattice {shot['id']}: cell {name} is {cell[name]:g} in the CIF, but claim "
                                 f"{cell_claims[name]} says {value:g}")
        sites = [(site.element.name, float(site.fract.x), float(site.fract.y), float(site.fract.z))
                 for site in structure.sites]
    else:
        rows = _read_rows(path)
        if not rows:
            raise ValueError(f"lattice {shot['id']}: {shot['file']} holds no rows")
        columns = list(rows[0].keys())
        needed = {'element', 'x', 'y', 'z'}
        if not needed <= {c.lower() for c in columns}:
            raise ValueError(f"lattice {shot['id']}: {shot['file']} needs the columns element, x, y, z; it has {columns}")
        el_col = next(c for c in columns if c.lower() == 'element')
        try:
            sites = [(str(r[el_col]), float(r['x']), float(r['y']), float(r['z'])) for r in rows]
        except (TypeError, ValueError) as error:
            raise ValueError(f"lattice {shot['id']}: {shot['file']} does not read as element and fractional "
                             f"coordinates: {error}")
        try:
            cell = {name: float(claims[cell_claims[name]]['value']) for name in _CELL_KEYS}
        except KeyError as error:
            raise ValueError(f"lattice {shot['id']}: the cell needs {list(_CELL_KEYS)} from the ledger; {error} is missing")
    if len(sites) > LATTICE_ATOMS_MAX:
        raise ValueError(f"lattice {shot['id']}: at most {LATTICE_ATOMS_MAX} atom sites draw; {shot['file']} has {len(sites)}")
    if any(value <= 0 for value in cell.values()) or not 5 <= cell['alpha'] <= 175 or not 5 <= cell['beta'] <= 175 \
            or not 5 <= cell['gamma'] <= 175:
        raise ValueError(f"lattice {shot['id']}: the cell {cell} is not a usable unit cell")

    # cartesian cell corners and edges
    basis = _cell_basis(cell)
    corners = []
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                corners.append([i * basis[0][0] + j * basis[1][0] + k * basis[2][0],
                                i * basis[0][1] + j * basis[1][1] + k * basis[2][1],
                                i * basis[0][2] + j * basis[1][2] + k * basis[2][2]])
    edges = []
    for a in range(8):
        for b in range(a + 1, 8):
            diff = sum(1 for axis in range(3) if corners[a][axis] != corners[b][axis])
            if diff == 1:
                edges.append([a, b])

    # atoms plus their periodic images across a and b, so the lattice reads as extended
    images = []
    for el, x, y, z in sites:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                images.append([el, x + dx, y + dy, z])
    while len(images) > LATTICE_ATOMS_MAX:
        images = images[:LATTICE_ATOMS_MAX]

    centre = [sum(c[axis] for c in corners) / 8 for axis in range(3)]
    radius = max(math.dist(c, centre) for c in corners) or 1.0
    box_w, box_h = 900.0, 460.0
    scale = min(box_w / (2 * radius * 1.12), box_h / (2 * radius * 1.12))

    order, element_groups = [], []
    for el, *_ in sites:
        if el not in order:
            order.append(el)
    cue = next((c for c in explicit if c.get('action') == 'show' and kit._target(c) in {'cell', 'unit cell'}), None)
    cell_at = kit._time_on(beat, cue, kit.LEAD) if cue else shot['start'] + kit.LEAD
    cell_cue = kit._cue(cues, f'{key}:cell', cell_at, key, 'show')
    built_elements, at_prev = [], None
    for ei, el in enumerate(order):
        names = {el, _NAMES.get(el, el).lower(), el.lower(), f'element/{el}'}
        cue_id, at_prev = _pack_cue(kit, cues, f'{key}:el:{el}', key, beat, explicit, shot, 'show',
                                    names, at_prev, ei + 1, step=0.55)
        built_elements.append({'symbol': el, 'name': _NAMES.get(el, el), 'colour': _COLOURS.get(el, '#9aa7b8'),
                               'radius': round(9 + 17 * _COVALENT.get(el, 1.2), 1), 'cue': cue_id, 'at': round(at_prev, 3)})
    radius_by_el = {e['symbol']: e['radius'] for e in built_elements}
    colour_by_el = {e['symbol']: e['colour'] for e in built_elements}

    info, at_prev = [], None
    for name in _CELL_KEYS:
        claim_id = cell_claims.get(name)
        if not claim_id:
            continue
        value = claims[claim_id].get('show') or f"{float(claims[claim_id]['value']):g}"
        info.append({'label': f"{name} = {value}{' Å' if name in ('a', 'b', 'c') else '°'}"})
    if info:
        names = {cell_claims[name] for name in cell_claims} | {'cell info', 'parameters'}
        cue_id, at_prev = _pack_cue(kit, cues, f'{key}:info', key, beat, explicit, shot, 'show',
                                    names, None, len(order) + 1, step=0.45)
    info_cue = cue_id if info else None

    cue_by_el = {e['symbol']: e['cue'] for e in built_elements}
    atoms = []
    for el, fx, fy, fz in images:                      # fractional → cartesian, cell vectors in Å
        p = [round(fx * basis[0][axis] + fy * basis[1][axis] + fz * basis[2][axis] - centre[axis], 3)
             for axis in range(3)]
        atoms.append({'el': el, 'p': p, 'r': radius_by_el.get(el, 26.0),
                      'fill': colour_by_el.get(el, '#9aa7b8'), 'cue': cue_by_el.get(el, cell_cue)})

    layers[key] = {
        'type': 'lattice',
        'corners': [[round(v - centre[axis], 3) for axis, v in enumerate(corner)] for corner in corners],
        'edges': edges,
        'atoms': atoms,
        'scale': round(scale, 2),
        'z_radius': round(radius, 3),
        'centre': [700, 320],
        'turn': bool(shot.get('turn', True)),
        'theta0': float(shot.get('theta0', -0.55)),
        'omega': float(shot.get('omega', 0.1)),
        'cell_cue': cell_cue, 'cell_at': round(cell_at, 3),
        'elements': built_elements, 'info': info, 'info_cue': info_cue,
    }
    shot['layers'].append({'key': key, 'type': 'lattice', 'slot': 'full'})


# ----------------------------------------------------------------------- panel

PANEL_IMAGES_MAX = 3
_PANEL_BOX = {'gap': 44.0, 'max_h': 442.0, 'y': 26.0}
_WIDTHS = {1: 980.0, 2: 706.0, 3: 470.0}


def _check_panel(shot, tag, add, storyboard, claims) -> None:
    images = shot.get('images') or []
    if not 1 <= len(images) <= PANEL_IMAGES_MAX:
        add(f'{tag}: one to {PANEL_IMAGES_MAX} images fit; this has {len(images)}')
        return
    for number, image in enumerate(images, 1):
        where = f'image {number} ({image.get("file")})'
        if not str(image.get('file') or '').strip():
            add(f'{tag}: {where} needs a file')
        caption = image.get('caption')
        if caption is not None and len(words_of(str(caption))) > 6:
            add(f'{tag}: {where} caption must be at most six words')
        _check_numbers(caption, tag, f'{where} caption', claims, add)
        scale = image.get('scale')
        if scale is not None:
            claim = scale.get('claim')
            microns = scale.get('microns')
            if not claim:
                add(f'{tag}: {where} scale bar needs the claim that carries micrometres per pixel')
            elif claim not in claims:
                add(f'{tag}: {where} scale claim {claim!r} is not in the ledger')
            elif not isinstance(claims[claim].get('value'), (int, float)) or isinstance(claims[claim].get('value'), bool):
                add(f'{tag}: {where} scale claim {claim!r} is not a number in the ledger')
            if not isinstance(microns, (int, float)) or isinstance(microns, bool) or microns <= 0:
                add(f'{tag}: {where} scale bar needs a positive "microns" length to draw')
        zoom = image.get('zoom') or {}
        for name in ('x', 'y', 'w', 'h'):
            value = zoom.get(name)
            if value is not None and (not isinstance(value, (int, float)) or isinstance(value, bool)
                                      or not 0 <= value <= 1):
                add(f'{tag}: {where} zoom {name} must be a fraction from 0 to 1')


def _image_size(path: Path, head: bytes) -> tuple[int, int]:
    """Native width and height of a PNG or JPEG, read from its header bytes."""
    if head[:8] == b'\x89PNG\r\n\x1a\n' and len(head) >= 24:
        return int.from_bytes(head[16:20], 'big'), int.from_bytes(head[20:24], 'big')
    if head[:2] == b'\xff\xd8':                                  # JPEG: scan for a SOF marker
        offset = 2
        while offset + 9 < len(head):
            if head[offset] != 0xFF:
                offset += 1
                continue
            marker = head[offset + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                return int.from_bytes(head[offset + 7:offset + 9], 'big'), int.from_bytes(head[offset + 5:offset + 7], 'big')
            offset += 2 + int.from_bytes(head[offset + 2:offset + 4], 'big')
    raise ValueError(f'{path.name} is not a PNG or JPEG image')


def _panel_layers(shot, beat, kit, env) -> None:
    import base64
    layers, cues, explicit = env['layers'], env['cues'], env['explicit']
    claims = env['claims']
    key = f"panel:{shot['id']}"
    images = shot.get('images') or []
    count = len(images)
    figure_w = _WIDTHS[count]
    figures, order = [], 0
    total_w = count * figure_w + (count - 1) * _PANEL_BOX['gap']
    x = (FRAME_W - total_w) / 2
    for image in images:
        path = _resolve(env['folder'], image['file'])
        if not path.is_file():
            raise ValueError(f"panel {shot['id']}: image not found: {image['file']}")
        head = path.read_bytes()
        if len(head) > 8 * 1024 * 1024:
            raise ValueError(f"panel {shot['id']}: {image['file']} is larger than 8 MB; show a smaller rendering")
        native_w, native_h = _image_size(path, head[:64])
        aspect = native_w / native_h
        display_h = min(_PANEL_BOX['max_h'], figure_w / aspect)
        display_w = display_h * aspect
        if display_w > figure_w:
            display_w = figure_w
            display_h = display_w / aspect
        fig_x = x + (figure_w - display_w) / 2
        fig_y = _PANEL_BOX['y']
        src = 'data:image/' + ('png' if head[:8] == b'\x89PNG\r\n\x1a\n' else 'jpeg') + ';base64,' + base64.b64encode(head).decode()

        names = {Path(image['file']).stem, f'image/{order}', image.get('caption')}
        cue_id, at = _pack_cue(kit, cues, f'{key}:f:{order}', key, beat, explicit, shot, 'show',
                               names, None, order, step=0.55)
        figure = {'src': src, 'display': {'x': round(fig_x, 1), 'y': round(fig_y, 1),
                                          'w': round(display_w, 1), 'h': round(display_h, 1)},
                  'caption': str(image.get('caption') or ''), 'cue': cue_id, 'at': round(at, 3)}

        scale = image.get('scale')
        if scale:
            um_px = float(claims[scale['claim']]['value'])
            px_native = float(scale['microns']) / um_px
            bar_px = px_native * display_w / native_w
            if not 4 <= bar_px <= display_w:
                raise ValueError(f"panel {shot['id']}: a {scale['microns']:g} µm bar is {bar_px:.0f} px on screen at "
                                 f"{um_px:g} µm/px; pick a bar length between 4 px and the image width")
            s_names = {scale['claim'], 'scale'}
            s_cue, s_at = _pack_cue(kit, cues, f'{key}:scale:{order}', key, beat, explicit, shot, 'show',
                                    s_names, at, 0, step=0.45)
            figure['scale'] = {'px': round(bar_px, 1), 'label': f"{scale['microns']:g} µm",
                               'cue': s_cue, 'at': round(s_at, 3)}
        zoom = image.get('zoom')
        if zoom:
            inset = min(300.0, display_h * 0.52)
            inset_h = inset * (zoom['h'] * native_h) / (zoom['w'] * native_w)
            bg_scale = inset / (zoom['w'] * display_w)
            z_names = {zoom.get('on') or 'zoom', 'zoom', f'zoom/{order}'}
            z_cue, z_at = _pack_cue(kit, cues, f'{key}:zoom:{order}', key, beat, explicit, shot, 'show',
                                    z_names, None, order + 1, step=0.6)
            figure['zoom'] = {'size': round(inset, 1), 'inset_h': round(inset_h, 1),
                              'x': round(fig_x + display_w - inset - 14.0, 1), 'y': round(fig_y + 14.0, 1),
                              'src': src,
                              'bg_size': f'{inset / zoom["w"]:.1f}px {inset_h / zoom["h"]:.1f}px',
                              'bg_pos': f'{-zoom["x"] / zoom["w"] * inset:.1f}px {-zoom["y"] / zoom["h"] * inset_h:.1f}px',
                              'rect': {'x': round(fig_x + zoom['x'] * display_w, 1),
                                       'y': round(fig_y + zoom['y'] * display_h, 1),
                                       'w': round(zoom['w'] * display_w, 1), 'h': round(zoom['h'] * display_h, 1)},
                              'cue': z_cue, 'at': round(z_at, 3)}
        figures.append(figure)
        x += figure_w + _PANEL_BOX['gap']
        order += 1

    layers[key] = {'type': 'panel', 'figures': figures}
    shot['layers'].append({'key': key, 'type': 'panel', 'slot': 'full'})


# ----------------------------------------------------------------------- entry

_BUILDERS = {'route': _route_layers, 'spectrum': _spectrum_layers, 'tracks': _tracks_layers,
             'lattice': _lattice_layers, 'panel': _panel_layers}
_CHECKS = {'route': _check_route, 'spectrum': _check_spectrum, 'tracks': _check_tracks,
           'lattice': _check_lattice, 'panel': _check_panel}
KINDS = ('route', 'spectrum', 'tracks', 'lattice', 'panel')


def layers(shot, beat, kit, env) -> None:
    _BUILDERS[shot['kind']](shot, beat, kit, env)


def check(shot, tag, add, storyboard, claims) -> None:
    _CHECKS[shot['kind']](shot, tag, add, storyboard, claims)
