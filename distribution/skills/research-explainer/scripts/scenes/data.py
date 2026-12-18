"""Scene pack: charts plotted from the run's own result files.

Four shot kinds turn ledger claims into pictures, and every number on screen is read from a
result file through the claims ledger -- nothing on a data chart is typed by hand:

    line      traces over an x axis (either axis may be log), drawn as the narration speaks
    dot       samples or poses as dots on one axis, one lane per group, the best point ringed
    scatter   predicted against true, with the identity line
    matrix    rows against columns with marks, for example ligand against residue

The chart spec lives inline in the shot; the data lives behind the claims ledger:

    {"kind": "line", "chart": {"id": "search",
        "x": {"column": "candidates", "label": "candidates examined", "log": true},
        "y": {"column": "verified", "label": "verified connections", "log": true},
        "series": [{"claim": "graph", "name": "compositional graph", "colour": "teal"},
                   {"claim": "baseline", "name": "connectivity alone", "colour": "grey"}],
        "ends": true, "note": "optional footnote"}}

Each series names a claim, and the claim says which rows of which file it owns:

    {"id": "graph", "label": "...", "value": 9, "source_file": "search.csv",
     "locator": "csv:rows:method=graph", "epistemic_status": "observed",
     "series": {"where": {"method": "graph"}}}

The pack reads the rows of source_file whose `where` columns equal `where`'s values and plots
the chart's columns; the claim's value must equal the number of rows selected. Give a chart an
"id" to keep one layer across shots; the first shot that shows an id defines the chart. A
series rises on its word when a beat cue names the series (its name, its claim, or its index),
else it staggers in from the shot start, like the built-in chart's bars. The page side is
stage/scenes/data.js.
"""
from __future__ import annotations

import csv
import math
import re
import sys
from pathlib import Path
from typing import Any

KINDS = ('line', 'dot', 'scatter', 'matrix')

PALETTE = {'teal': '#3ad6a3', 'gold': '#e8c34e', 'ice': '#56b4e9',
           'violet': '#a48ae0', 'grey': '#98a4b3', 'rose': '#e77a97'}
DEFAULT_COLOURS = ('teal', 'gold', 'ice', 'violet', 'grey', 'rose')
WITHIN = {'line': 1.6, 'scatter': 1.3, 'dot': 0.9, 'matrix': 1.2}   # seconds a series takes to arrive
STAGGER = 0.45            # seconds between staggered series, as _chart_layers spaces its bars
MAX_NAME_WORDS = 6        # series names, axis labels: quiet by law
MAX_NOTE_WORDS = 12
MAX_MATRIX_SIDE = 24      # a matrix side longer than this cannot be read at video pace
NUMBER = re.compile(r'\d+(?:\.\d+)?')
IDENTIFIER = re.compile(r'\S*(?:[A-Za-z]+\d|\d+[A-Za-z])\S*')
WORD = re.compile(r"[\w’'-]+", re.UNICODE)


def _words(text: Any) -> list[str]:
    return WORD.findall(str(text or ''))


def _fmt(value: float) -> str:
    """A number as it prints on an axis or an end label: thousands separated, decimals only when needed."""
    value = float(value)
    if value == round(value) and abs(value) < 1e15:
        return f'{int(round(value)):,}'
    if 1e-4 <= abs(value) < 1e6:
        return f'{value:.6f}'.rstrip('0').rstrip('.')
    return f'{value:.4g}'


def _numbers_in(text: str) -> list[str]:
    return NUMBER.findall(IDENTIFIER.sub(' ', text or ''))


def _rows_of(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open(newline='', encoding='utf-8-sig') as handle:
        reader = csv.DictReader(handle)
        return list(reader), list(reader.fieldnames or [])


def _cell(row: dict[str, str], column: str) -> float | None:
    try:
        return float(str(row.get(column, '')).strip())
    except ValueError:
        return None


def _select(rows: list[dict[str, str]], where: dict[str, Any]) -> list[dict[str, str]]:
    return [row for row in rows
            if all(str(row.get(key, '')).strip() == str(value).strip() for key, value in where.items())]


def _folder() -> Path | None:
    """The folder the storyboard was read from: plan() holds the path in the frame above us."""
    frame = sys._getframe(1) if hasattr(sys, '_getframe') else None
    while frame is not None:
        value = frame.f_locals.get('storyboard_path')
        if value is not None:
            return Path(value).parent
        frame = frame.f_back
    return None


def _columns(kind: str, chart: dict[str, Any], problems: list[str]) -> dict[str, str]:
    """The file columns each axis of this kind reads, taken from the chart spec."""
    wanted = {'line': ('x', 'y'), 'scatter': ('x', 'y'),
              'dot': ('axis',), 'matrix': ('rows', 'columns', 'value')}[kind]
    columns: dict[str, str] = {}
    for name in wanted:
        spec = chart.get(name)
        if not isinstance(spec, dict) or not str(spec.get('column') or '').strip():
            problems.append(f'{name!r} needs a "column" naming a column of the result file')
            continue
        columns[name] = str(spec['column']).strip()
    return columns


def _resolve(kind: str, chart: dict[str, Any], claims: dict[str, dict[str, Any]],
             folder: Path | None) -> tuple[list[str], list[dict[str, Any]], dict[str, str]]:
    """Read every series' rows out of its claim's file.

    Returns (problems, entries, columns). Each entry carries the claim id, the display name, the
    palette colour, the selected rows and the numbers this kind plots; `problems` gathers every
    reason the chart could not be drawn honestly, for the gate and for timing alike.
    """
    problems: list[str] = []
    spec_name = 'groups' if kind == 'dot' else 'series'
    items = chart.get(spec_name)
    if not isinstance(items, list) or not items or not all(isinstance(item, dict) for item in items):
        problems.append(f'the chart needs a "{spec_name}" list of objects, each naming a claim')
        items = []
    if kind == 'matrix' and len(items) > 1:
        problems.append(f'a matrix plots exactly one series; this chart names {len(items)}')
    columns = _columns(kind, chart, problems)
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        claim_id = str(item.get('claim') or '')
        claim = claims.get(claim_id)
        if claim is None:
            problems.append(f'{spec_name}[{index}]: claim {item.get("claim")!r} is not in the ledger')
            continue
        if claim_id in seen:
            problems.append(f'claim {claim_id!r} is plotted twice in one chart')
            continue
        seen.add(claim_id)
        where = (claim.get('series') or {}).get('where')
        if not isinstance(where, dict) or not where:
            problems.append(f'claim {claim_id}: series.where must name at least one column=value pair')
            continue
        colour = str(item.get('colour') or DEFAULT_COLOURS[len(entries) % len(DEFAULT_COLOURS)])
        if colour not in PALETTE:
            problems.append(f'{spec_name}[{index}]: colour {colour!r} is not one of {sorted(PALETTE)}')
            continue
        name = str(item.get('name') or claim.get('label') or claim_id)
        if len(_words(name)) > MAX_NAME_WORDS:
            problems.append(f'{spec_name}[{index}]: the series name is longer than {MAX_NAME_WORDS} words')
        entry: dict[str, Any] = {'claim': claim_id, 'name': name, 'colour': colour, 'where': where}
        source = str(claim.get('source_file') or '')
        if folder is None:                    # no storyboard folder known: the file checks stay off
            entries.append(entry)
            continue
        path = Path(source).expanduser() if Path(source).is_absolute() else folder / source
        if not source:
            problems.append(f'claim {claim_id}: source_file is required')
            continue
        if not path.is_file():
            problems.append(f'claim {claim_id}: source file not found: {path.name}')
            continue
        rows, fields = _rows_of(path)
        missing = sorted({column for column in [*columns.values(), *map(str, where)] if column not in fields})
        if missing:
            problems.append(f'claim {claim_id}: {path.name} has no column {missing[0]!r}'
                            + (f' (also missing {", ".join(missing[1:])})' if len(missing) > 1 else ''))
            continue
        chosen = _select(rows, where)
        if not chosen:
            problems.append(f'claim {claim_id}: the where clause {where} selects no rows of {path.name}')
            continue
        value = claim.get('value')
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            problems.append(f'claim {claim_id}: value must be the number of its points, not {value!r}')
        elif int(value) != len(chosen):
            problems.append(f'claim {claim_id}: value {value:g} does not equal the {len(chosen)} rows '
                            f'its where clause selects in {path.name}')
        if kind in ('line', 'scatter'):
            points: list[list[float]] = []
            for row in chosen:
                first, second = _cell(row, columns['x']), _cell(row, columns['y'])
                if first is None or second is None:
                    problems.append(f'claim {claim_id}: a row of {path.name} does not hold numbers '
                                    f'in {columns["x"]!r} and {columns["y"]!r}')
                    points = []
                    break
                points.append([first, second])
            if points:
                points.sort(key=lambda point: point[0])
                if kind == 'line' and len(points) < 2:
                    problems.append(f'claim {claim_id}: a trace needs at least two points')
                entry['points'] = points
        elif kind == 'dot':
            values: list[float] = []
            for row in chosen:
                cell = _cell(row, columns['axis'])
                if cell is None:
                    problems.append(f'claim {claim_id}: a row of {path.name} does not hold a number '
                                    f'in {columns["axis"]!r}')
                    values = []
                    break
                values.append(cell)
            if values:
                best = chart.get('best') if chart.get('best') in ('min', 'max') else 'min'
                entry['values'] = values
                entry['best_value'] = min(values) if best == 'min' else max(values)
        else:
            row_names: list[str] = []
            column_names: list[str] = []
            marks: list[list[float]] = []
            for row in chosen:
                across = str(row.get(columns['rows'], '')).strip()
                down = str(row.get(columns['columns'], '')).strip()
                cell = _cell(row, columns['value'])
                if not across or not down or cell is None:
                    problems.append(f'claim {claim_id}: a row of {path.name} needs values in '
                                    f'{columns["rows"]!r}, {columns["columns"]!r} and {columns["value"]!r}')
                    marks = []
                    break
                if across not in row_names:
                    row_names.append(across)
                if down not in column_names:
                    column_names.append(down)
                marks.append([row_names.index(across), column_names.index(down), cell])
            if marks:
                if max(len(row_names), len(column_names)) > MAX_MATRIX_SIDE:
                    problems.append(f'claim {claim_id}: a matrix side longer than {MAX_MATRIX_SIDE} cannot be read')
                entry['marks'], entry['row_names'], entry['column_names'] = marks, row_names, column_names
        entries.append(entry)
    return problems, entries, columns


def _axis_values(kind: str, entries: list[dict[str, Any]]) -> tuple[list[float], list[float]]:
    """Every number the chart's axes must span, across all its series."""
    if kind in ('line', 'scatter'):
        return ([point[0] for entry in entries if entry.get('points') for point in entry['points']],
                [point[1] for entry in entries if entry.get('points') for point in entry['points']])
    if kind == 'dot':
        return [value for entry in entries if entry.get('values') for value in entry['values']], []
    return [], []


def _ticks(low: float, high: float, log: bool) -> list[float]:
    """Quiet ticks: decades on a log axis, a one-two-five step on a linear one."""
    if log:
        ticks = [10.0 ** power for power in range(int(round(math.log10(low))), int(round(math.log10(high))) + 1)]
        while len(ticks) > 7:
            ticks = ticks[::2]
        return ticks
    rough = (high - low) / 5 or 1.0
    step = 10.0 ** math.floor(math.log10(rough))
    for multiplier in (1, 2, 5, 10):
        if multiplier * step >= rough:
            step = multiplier * step
            break
    start = math.ceil(low / step) * step
    return [start + index * step for index in range(int(math.floor((high - start) / step)) + 1)]


def _axis(slot: str, spec: dict[str, Any], values: list[float], problems: list[str]) -> dict[str, Any]:
    """One axis read from the data: padded range, quiet ticks, log when asked."""
    label = str(spec.get('label') or spec.get('column') or '')
    if len(_words(label)) > MAX_NAME_WORDS:
        problems.append(f'the {slot} axis label is longer than {MAX_NAME_WORDS} words')
    log = bool(spec.get('log'))
    if not values:
        return {'column': str(spec.get('column') or ''), 'label': label, 'log': log,
                'min': 0.0, 'max': 1.0, 'ticks': [0.0, 1.0], 'tick_text': ['0', '1']}
    if log and min(values) <= 0:
        problems.append(f'the {slot} axis is log, but {spec.get("column")!r} holds zero or negative values')
        log = False
    if log:
        low, high = 10.0 ** math.floor(math.log10(min(values))), 10.0 ** math.ceil(math.log10(max(values)))
        if high <= low:
            high = low * 10.0
    else:
        pad = (max(values) - min(values)) * 0.08 or max(abs(max(values)) * 0.08, 0.5)
        low, high = min(values) - pad, max(values) + pad
        if high <= low:
            low, high = low - 0.5, high + 0.5
    ticks = _ticks(low, high, log)
    return {'column': str(spec.get('column') or ''), 'label': label, 'log': log,
            'min': low, 'max': high, 'ticks': ticks, 'tick_text': [_fmt(tick) for tick in ticks]}


def _display(kind: str, entry: dict[str, Any]) -> dict[str, Any]:
    """The fields the stage draws for one series; the where clause and the raw rows stay behind."""
    fields: dict[str, Any] = {'claim': entry['claim'], 'name': entry['name'],
                              'colour': PALETTE[entry['colour']]}
    if kind in ('line', 'scatter'):
        points = entry.get('points') or []
        fields['points'] = points
        if points:
            fields['end'] = points[-1]
            fields['end_text'] = _fmt(points[-1][1])
    elif kind == 'dot':
        fields['values'] = entry.get('values') or []
        if entry.get('best_value') is not None:
            fields['best'], fields['best_text'] = entry['best_value'], _fmt(entry['best_value'])
    else:
        fields.update({'marks': entry.get('marks') or [], 'row_names': entry.get('row_names') or [],
                       'column_names': entry.get('column_names') or []})
    return fields


def _definition(kind: str, chart: dict[str, Any], entries: list[dict[str, Any]],
                problems: list[str]) -> dict[str, Any]:
    """The layer dict the stage receives: data only, no layout."""
    common = {'note': str(chart.get('note') or ''), 'title': str(chart.get('title') or '')}
    shown = [_display(kind, entry) for entry in entries]
    if kind in ('line', 'scatter'):
        xs, ys = _axis_values(kind, entries)
        return {'type': kind, **common,
                'axes': {'x': _axis('x', chart.get('x') or {}, xs, problems),
                         'y': _axis('y', chart.get('y') or {}, ys, problems)},
                'series': shown, 'ends': bool(chart.get('ends')), 'identity': bool(chart.get('identity'))}
    if kind == 'dot':
        values, _ = _axis_values(kind, entries)
        return {'type': 'dot', **common, 'axis': _axis('x', chart.get('axis') or {}, values, problems),
                'groups': shown, 'best': str(chart.get('best') or 'min')}
    first = shown[0] if shown else {}
    return {'type': 'matrix', **common, 'series': shown,
            'scale': str(chart.get('scale') or 'boolean'), 'row_names': first.get('row_names') or [],
            'column_names': first.get('column_names') or [],
            'row_label': str((chart.get('rows') or {}).get('label') or ''),
            'column_label': str((chart.get('columns') or {}).get('label') or '')}


def _attach(kit, env, shot, beat, key: str, entry: dict[str, Any], index: int, within: float) -> None:
    """Pin one series to its spoken word: the beat's own cue when it names the series, else a stagger."""
    names = {entry['name'], entry['claim'], str(index), f"{shot['id']}/{index}"}
    cue = next((c for c in env['explicit'] if c.get('action') in ('show', 'count')
                and kit._target(c) in names), None)
    identifier = f"{key}:{index}"
    if cue is None and env['targeted'] & names:
        return                            # this series is cued on its word in another beat
    at = kit._time_on(beat, cue, kit.LEAD) if cue else shot['start'] + kit.LEAD + 0.2 + STAGGER * index
    kit._cue(env['cues'], identifier, at, key, str(cue.get('action')) if cue else 'show', within)
    entry['cue'] = identifier
    entry['at'] = next(c['at'] for c in env['cues'] if c['id'] == identifier)
    entry['within'] = within


def layers(shot, beat, kit, env) -> None:
    """Build the stage layer for one data shot and pin every series to its spoken word."""
    kind = shot['kind']
    chart = shot.get('chart') or {}
    key = f"data:{chart.get('id') or shot['id']}"
    if key not in env['layers']:
        problems, entries, _ = _resolve(kind, chart, env['claims'], env['folder'])
        if problems:
            raise ValueError(f"data shot {shot['id']}: " + '; '.join(problems))
        env['layers'][key] = _definition(kind, chart, entries, problems)
    definition = env['layers'][key]
    for index, entry in enumerate(definition.get('series') or definition.get('groups') or []):
        _attach(kit, env, shot, beat, key, entry, index, WITHIN[kind])
    shot['layers'].append({'key': key, 'type': kind, 'slot': 'full', 'enter': 'up'})


# ------------------------------------------------------------------------ gate

def _beat_of(storyboard: dict[str, Any], shot: dict[str, Any]) -> dict[str, Any] | None:
    return next((beat for beat in storyboard.get('beats') or []
                 if any(other is shot for other in beat.get('shots') or [])), None)


def _showable(shot: dict[str, Any], storyboard: dict[str, Any]) -> set[str]:
    """Everything this shot can rise on a cue: series names, card texts, chart rows and the like."""
    kind = shot.get('kind')
    names: set[str] = set()
    if kind in KINDS:
        chart = shot.get('chart') if isinstance(shot.get('chart'), dict) else {}
        for index, item in enumerate(chart.get('groups' if kind == 'dot' else 'series') or []):
            if isinstance(item, dict):
                names |= {str(item.get('name') or ''), str(item.get('claim') or ''),
                          str(index), f"{shot.get('id')}/{index}"}
    elif kind == 'cards':
        for index, card in enumerate(shot.get('cards') or []):
            names |= {str(card), str(index)}
    elif kind in {'chart', 'structure_data'}:
        chart_id = str(shot.get('chart') or '')
        chart = (storyboard.get('charts') or {}).get(shot.get('chart')) or {}
        for index, row in enumerate(chart.get('rows') or []):
            label = str((row or {}).get('label') or '')
            names |= {label, f'{chart_id}/{label}', f'{chart_id}/{index}'}
        for callout in chart.get('callouts') or []:
            names.add(str(callout.get('text') or ''))
    elif kind == 'number':
        names |= {'number', str(shot.get('claim') or ''), str(shot.get('label') or '')}
    elif kind == 'pipeline':
        for index, step in enumerate(shot.get('steps') or []):
            names |= {str((step or {}).get('name') or ''), str(index)}
    elif kind == 'scheme':
        for item in [*(shot.get('reactants') or []), shot.get('product') or {}]:
            names.add(str((item or {}).get('label') or ''))
    elif kind == 'table':
        for index, row in enumerate(shot.get('rows') or []):
            cells = (row or {}).get('cells') or []
            names |= ({str(cells[0])} if cells else set()) | {f'row/{index}'}
    return {name for name in names if name}


def _check_cues(shot: dict[str, Any], beat: dict[str, Any], storyboard: dict[str, Any],
                tag: str, add) -> None:
    """A show/count cue must land on something its beat can actually show."""
    cues = [c for c in beat.get('cues') or [] if c.get('action') in ('show', 'count')]
    if not cues:
        return
    showable: set[str] = set()
    for other in beat.get('shots') or []:
        showable |= _showable(other, storyboard)
    for cue in cues:
        target = str(cue.get('target') or cue.get('to') or cue.get('value') or '')
        if target and target not in showable:
            add(f'{tag}: the cue on {cue.get("on_word")!r} targets {target!r}, which nothing in this beat shows')


def check(shot, tag, add, storyboard, claims) -> None:
    """The plan-gate half: reject charts that cannot be drawn honestly from their files."""
    kind = shot.get('kind')
    chart = shot.get('chart')
    if not isinstance(chart, dict):
        add(f'{tag}: a {kind} shot needs an inline "chart" object')
        return
    problems, entries, _ = _resolve(kind, chart, claims, _folder())
    xs, ys = _axis_values(kind, entries)
    if kind in ('line', 'scatter'):          # the axes are read here too, so the gate sees a log
        _axis('x', chart.get('x') or {}, xs, problems)   # axis fed values it cannot hold
        _axis('y', chart.get('y') or {}, ys, problems)
    elif kind == 'dot':
        _axis('x', chart.get('axis') or {}, xs, problems)
    for problem in problems:
        add(f'{tag}: {problem}')
    shown = {str(c.get(key)) for c in claims.values() for key in ('show', 'value') if c.get(key) is not None}
    for field in ('note', 'title'):
        text = str(chart.get(field) or '')
        if len(_words(text)) > MAX_NOTE_WORDS:
            add(f'{tag}: the chart {field} is longer than {MAX_NOTE_WORDS} words')
        for token in _numbers_in(text):
            if not any(value == token or value.rstrip('0').rstrip('.') == token for value in shown):
                add(f'{tag}: chart {field} number {token} is not in the claims ledger')
    if kind == 'dot' and chart.get('best') not in (None, 'min', 'max'):
        add(f'{tag}: best must be "min" or "max", not {chart.get("best")!r}')
    if kind == 'matrix' and chart.get('scale') not in (None, 'boolean', 'number'):
        add(f'{tag}: scale must be "boolean" or "number", not {chart.get("scale")!r}')
    beat = _beat_of(storyboard, shot)
    if beat is not None:
        if str(beat.get('layout') or '') == 'lower':
            add(f'{tag}: a {kind} shot needs the top layout; the lower layout crushes a chart')
        _check_cues(shot, beat, storyboard, tag, add)
