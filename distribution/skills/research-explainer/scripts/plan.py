"""Plan gate for protocol-2 research-explainer storyboards.

It runs before any speech or rendering and checks a storyboard against the script protocol
(references/script-protocol.md) and its claims ledger. Every problem is collected into one
ValueError, so the writing agent sees the whole list at once.

    python plan.py <storyboard.json>            prints the plan report

The claims ledger is verified against the result files themselves, not against the chat.
"""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path
from typing import Any

PROTOCOL = 'sci-explainer/2'
# preset: (min beats, max beats, min spoken words, max spoken words, end-card hold in seconds)
PRESETS = {'15s': (2, 2, 28, 34, 1.0), '30s': (3, 4, 58, 70, 1.5),
           '60s': (6, 7, 120, 140, 2.0), '90s': (8, 10, 185, 210, 2.0)}
# style: multiplier on the expressive-cut budget
STYLES = {'editorial': 0.5, 'documentary': 1.0, 'energetic': 2.0}
EXPRESSIVE_BUDGET = {'15s': 1, '30s': 2, '60s': 4, '90s': 6}
FUNCTIONS = {'hook', 'approach', 'evidence', 'meaning', 'negative', 'limit', 'next', 'limit_next'}
NEGATIVE_FUNCTIONS = {'negative'}
SHOT_KINDS = {'structure', 'structure_data', 'chart', 'number', 'cards', 'pipeline', 'scheme', 'table', 'end'}
# cut: duration in seconds
CUTS = {'hard_cut': 0.0, 're_layout': 0.6, 'push_through': 0.5, 'match_cut': 0.45,
        'split_slide': 0.6, 'whip_pan': 0.4, 'rack_focus': 0.45, 'cross_dissolve': 0.5}
EXPRESSIVE = {'push_through', 'match_cut', 'split_slide', 'whip_pan'}
CUE_ACTIONS = {'palette', 'count', 'show', 'underline'}
# observed: read straight from the run's own output files (counts, identifiers)
STATUS = {'observed', 'measured', 'predicted', 'derived', 'limitation', 'next_step'}
WORDS_PER_SECOND = 2.3
MAX_SENTENCE_WORDS = 20
MAX_BEAT_SECONDS = 12
MAX_HEADLINE_WORDS = 6
MAX_ON_SCREEN_WORDS = 12
MAX_OVERLAP = 0.6      # for on-screen phrases of four or more words
MIN_OVERLAP_WORDS = 4

PLUMBING = re.compile(r'\b(https?|credits?|timeouts?|timed out|job ids?|backend|schema|api|retries|retry|'
                      r'rate limit|deployment)\b|\b[45]\d\d\b', re.I)
UI_TALK = re.compile(r'\b(as you can see|the chart shows|the camera|on screen|click|button|viewpoint|this video)\b', re.I)
HYPE = re.compile(r'\b(revolutionary|groundbreaking|stunning|incredible|amazing|game[- ]changing|magical)\b', re.I)
CERTAINTY = re.compile(r'\b(validated|proven|confirmed binding|experimentally confirmed|demonstrated)\b', re.I)
NUMBER = re.compile(r'\d+(?:\.\d+)?')
# a word that mixes letters and digits is an identifier (H05L05, PD-L1), not a number
IDENTIFIER = re.compile(r'\S*(?:[A-Za-z]+\d|\d+[A-Za-z])\S*')


def numbers_in(text: str) -> list[str]:
    return NUMBER.findall(IDENTIFIER.sub(' ', text))
WORD = re.compile(r"[\w’'-]+", re.UNICODE)


def words_of(text: str) -> list[str]:
    """Spoken words: a hyphenated compound such as "thirty-two" is one word for timing."""
    return WORD.findall(text or '')


def sentences_of(text: str) -> list[str]:
    return [s for s in re.split(r'(?<=[.!?])\s+', text.strip()) if s.strip()]


def overlaps(narration: str, shown: str) -> float:
    """Share of the on-screen words that also occur in the narration."""
    spoken = {w.lower().strip("'’.,;:!?()[]{}") for w in words_of(narration)}
    visible = {w.lower().strip("'’.,;:!?()[]{}") for w in words_of(shown) if len(w) > 2}
    return len(spoken & visible) / len(visible) if visible else 0.0


def on_screen_items(beat: dict[str, Any], storyboard: dict[str, Any]) -> list[str]:
    """Phrases the beat prints on screen other than the headline, captions and provenance."""
    items = []
    for shot in beat.get('shots') or []:
        kind = shot.get('kind')
        if kind in {'chart', 'structure_data'}:
            chart = (storyboard.get('charts') or {}).get(shot.get('chart')) or {}
            items += [str(chart.get('title') or ''), str(chart.get('note') or '')]
            items += [str(c.get('text') or c.get('html') or '') for c in chart.get('callouts') or []]
        if kind == 'number':
            items.append(str(shot.get('label') or ''))
        if kind == 'cards':
            items += [str(c) for c in shot.get('cards') or []]
        if kind == 'end':
            items.append(str(shot.get('text') or ''))
    return [re.sub(r'<[^>]+>', '', item).strip() for item in items if item and item.strip()]


def reads_aloud(narration: str, items: list[str]) -> str | None:
    """The first on-screen phrase of four or more words that mostly repeats the narration."""
    for item in items:
        if len(words_of(item)) >= MIN_OVERLAP_WORDS and overlaps(narration, item) > MAX_OVERLAP:
            return item
    return None


# --------------------------------------------------------------------- claims

def _resolve(base: Path, name: str) -> Path:
    path = Path(name).expanduser()
    return path if path.is_absolute() else base / path


def _pointer(document: Any, pointer: str) -> Any:
    for token in pointer.strip('/').split('/'):
        if not token:
            continue
        token = token.replace('~1', '/').replace('~0', '~')
        document = document[int(token)] if isinstance(document, list) else document[token]
    return document


def _csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline='', encoding='utf-8-sig') as handle:
        return list(csv.DictReader(handle))


def _close(found: Any, value: Any) -> bool:
    try:
        a, b = float(found), float(value)
    except (TypeError, ValueError):
        return str(found).strip() == str(value).strip()
    return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9)


def verify_claim(claim: dict[str, Any], base: Path, claims: dict[str, dict[str, Any]]) -> str | None:
    """Return a problem string, or None when the claim's value is confirmed by its source.

    Locators:
      csv:<column>=<value>:<value column>     first row whose <column> equals <value>
      csv:<column>~<text>:<value column>      first row whose <column> contains <text>
      csv:row[<n>]:<column>                   data row n, counting from 1
      csv:rows                               number of data rows
      csv:rows:<column>=<value>              number of rows whose <column> equals <value>
      json:<pointer>                          value at a JSON pointer inside the file
      pdb:chains                              residue count per chain ({"A": 115, ...})
      pdb:chain:<id>                          residue count of one chain
      text:<regex>                            first capture group of the regex must equal the value
    """
    locator = str(claim.get('locator') or '')
    status = claim.get('epistemic_status')
    if status not in STATUS:
        return f"epistemic_status {status!r} is not one of {sorted(STATUS)}"
    if status == 'next_step' or status == 'limitation':
        return None if claim.get('source_file') else 'source_file is required'
    if status == 'derived':
        return _verify_derived(claim, claims)
    if not locator:
        return 'a locator is required so the value can be confirmed in its file'
    source = _resolve(base, str(claim.get('source_file') or ''))
    if not source.is_file():
        return f'source file not found: {source}'
    try:
        kind, _, query = locator.partition(':')
        if kind == 'csv':
            rows = _csv_rows(source)
            value = _csv_value(rows, query)
        elif kind == 'json':
            value = _pointer(json.loads(source.read_text(encoding='utf-8')), query)
        elif kind == 'pdb':
            value = _pdb_value(source, query)
        elif kind == 'text':
            match = re.search(query, source.read_text(encoding='utf-8', errors='replace'), re.M)
            value = match.group(1) if match and match.groups() else (match.group(0) if match else None)
        else:
            return f'unknown locator kind {kind!r}'
    except (KeyError, IndexError, ValueError, TypeError) as error:
        return f'locator could not be read: {error}'
    if isinstance(value, dict):
        return None if value == claim.get('value') else f"value {claim.get('value')!r} does not match {value!r} read from {source.name}"
    return None if value is not None and _close(value, claim.get('value')) else (
        f"value {claim.get('value')!r} does not match {value!r} read from {source.name}")


def _csv_value(rows: list[dict[str, str]], query: str) -> Any:
    """Read one value out of a table, or None when the row does not exist.

    query: rows                                number of data rows
           rows:<column>=<value>               number of rows whose column equals value
           row[<n>]:<column>                   data row n, counting from 1
           <column>=<value>:<value column>     first row whose column equals value
           <column>~<text>:<value column>      first row whose column contains text
    """
    if query == 'rows':
        return len(rows)
    column, _, rest = query.partition(':')
    if column == 'rows':
        field, _, value = rest.partition('=')
        return sum(1 for row in rows if row.get(field, '') == value)
    if column.startswith('row['):
        return rows[int(column[4:-1]) - 1][rest]
    rule, _, value_column = query.rpartition(':')
    field, operator, target = re.split(r'([=~])', rule, maxsplit=1)
    for row in rows:
        cell = row.get(field, '')
        if (operator == '=' and cell == target) or (operator == '~' and target in cell):
            return row.get(value_column)
    return None


def _pdb_value(path: Path, query: str) -> Any:
    chains: dict[str, int] = {}
    last = None
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        if line.startswith('ATOM') and line[12:16].strip() == 'CA':
            key = (line[21], line[22:27])
            if key != last:
                chains[line[21]] = chains.get(line[21], 0) + 1
                last = key
    if query == 'chains':
        return chains
    _, _, chain = query.partition(':')
    return chains.get(chain)


def _verify_derived(claim: dict[str, Any], claims: dict[str, dict[str, Any]]) -> str | None:
    formula = str(claim.get('formula') or '')
    inputs = claim.get('inputs') or []
    if not formula or not inputs:
        return 'a derived claim needs a formula and the claim ids it is computed from'
    names = {}
    for identifier in inputs:
        source = claims.get(identifier)
        if not source:
            return f'input claim {identifier!r} is not in the ledger'
        if source.get('epistemic_status') == 'derived':
            return f'input claim {identifier!r} must not itself be derived'
        try:
            names[identifier] = float(source.get('value'))
        except (TypeError, ValueError):
            return f'input claim {identifier!r} has no numeric value'
    expression = formula
    for identifier in sorted(names, key=len, reverse=True):
        expression = expression.replace(identifier, f'({names[identifier]!r})')
    if not re.fullmatch(r"[\d.\s'eE+\-*/()]+", expression):
        return f'formula {formula!r} uses more than numbers, inputs and + - * /'
    try:
        value = eval(expression, {'__builtins__': {}}, {})  # numbers and arithmetic only
    except SyntaxError as error:
        return f'formula could not be evaluated: {error}'
    return None if math.isclose(float(value), float(claim.get('value')), rel_tol=1e-4) else (
        f"formula gives {value!r}, not {claim.get('value')!r}")


# ----------------------------------------------------------------------- plan

def _chem():
    """The chemistry module, or None where RDKit is absent (SMILES are then not checked here)."""
    try:
        import chem
        chem.parse('C')
    except (ImportError, ValueError):
        return None
    return chem


def _check_smiles(smiles, where: str, add) -> None:
    chem = _chem()
    if chem is None:
        return
    try:
        chem.parse(smiles)
    except ValueError as error:
        add(f'{where}: {error}')


def _check_highlight(smarts: str, smiles: str, where: str, add) -> None:
    chem = _chem()
    if chem is None:
        return
    try:
        chem._match(chem.parse(smiles), smarts)
    except ValueError as error:
        add(f'{where}: {error}')


def _check_small_molecule(ref: str, spec: dict[str, Any], add) -> None:
    chem = _chem()
    smiles = spec.get('smiles')
    parts = smiles if isinstance(smiles, list) else [smiles]
    if not parts or len(parts) > 2:
        add(f'structure {ref}: give one SMILES, or two for a pair of reactants')
    for index, part in enumerate(parts if isinstance(parts, list) else []):
        _check_smiles(part, f'structure {ref}: SMILES {index + 1}', add)
    for name, smarts in (spec.get('highlights') or {}).items():
        if name in {'cpk', 'muted'}:
            add(f'structure {ref}: highlight name {name!r} is reserved')
        if chem is not None and parts:
            try:
                mol = chem.parse(parts[0]) if len(parts) == 1 else chem.join(chem.conformer(parts[0]), chem.conformer(parts[1]))
                chem._match(mol, smarts)
            except ValueError as error:
                add(f'structure {ref}: highlight {name!r}: {error}')
    if spec.get('default_palette') and spec['default_palette'] not in {'cpk', 'muted', *(spec.get('highlights') or {})}:
        add(f'structure {ref}: default_palette {spec["default_palette"]!r} is not a defined highlight')


def _item_texts(items, singular: str, tag: str, add) -> None:
    for item in items or []:
        if len(words_of(str(item))) > 5:
            add(f'{tag}: {singular} text must be at most five words: "{item}"')


def _check_table(shot: dict[str, Any], tag: str, claims: dict[str, Any], add) -> None:
    columns, rows = shot.get('columns') or [], shot.get('rows') or []
    if len(columns) < 2 or not 1 <= len(rows) <= 6:
        add(f'{tag}: a table needs two or more columns and one to six rows')
    shown = {str(c.get(k)) for c in claims.values() for k in ('show', 'value') if c.get(k) is not None}
    for row in rows:
        cells = row.get('cells') or []
        if len(cells) != len(columns):
            add(f'{tag}: a row does not have one cell per column')
        for cell in cells:
            for token in numbers_in(str(cell)):
                if not any(value == token or value.rstrip('0').rstrip('.') == token for value in shown):
                    add(f'{tag}: table number {token} is not in the claims ledger')


def load(storyboard_path: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, dict[str, Any]]]:
    storyboard = json.loads(storyboard_path.read_text(encoding='utf-8'))
    claims_path = storyboard_path.with_name('claims.json')
    if not claims_path.is_file():
        raise ValueError('claims.json is required beside the storyboard')
    ledger = json.loads(claims_path.read_text(encoding='utf-8'))
    entries = ledger.get('claims') if isinstance(ledger, dict) else ledger
    claims = {}
    for entry in entries or []:
        if isinstance(entry, dict) and entry.get('id'):
            claims[str(entry['id'])] = entry
    return storyboard, ledger, claims


def plan(storyboard_path: Path) -> dict[str, Any]:
    storyboard, ledger, claims = load(storyboard_path)
    problems: list[str] = []
    add = problems.append

    if storyboard.get('protocol') != PROTOCOL:
        add(f'storyboard protocol must be {PROTOCOL!r}')
    preset, style = storyboard.get('preset'), storyboard.get('style')
    if preset not in PRESETS:
        add(f'preset must be one of {sorted(PRESETS)}')
    if style not in STYLES:
        add(f'style must be one of {sorted(STYLES)}')
    if problems:
        raise ValueError('; '.join(problems))

    story = storyboard.get('story') or {}
    for key in ('question', 'stakes', 'travelling_fact', 'next_step'):
        if not str(story.get(key) or '').strip():
            add(f'story.{key} is required')
    if re.search(r'\b(boltz|alphafold|esmfold|chai|gromacs|autodock|ip[s]?ae|prodigy|rdkit|igm[l]?|colabfold)\b',
                 str(story.get('question') or ''), re.I):
        add('story.question must not name tools')

    for identifier, claim in claims.items():
        needed = {'derived': ('formula', 'inputs'), 'limitation': ('source_file',),
                  'next_step': ('source_file',)}.get(claim.get('epistemic_status'), ('source_file', 'locator'))
        for key in ('id', 'label', 'value', 'epistemic_status', *needed):
            if claim.get(key) in (None, ''):
                add(f'claim {identifier}: {key} is required')
        problem = None if any(c.startswith(f'claim {identifier}:') for c in problems) else verify_claim(claim, storyboard_path.parent, claims)
        if problem:
            add(f'claim {identifier}: {problem}')

    beats = storyboard.get('beats') or []
    if not isinstance(beats, list) or len(beats) < 2:
        raise ValueError('storyboard needs at least two beats')
    min_beats, max_beats, min_words, max_words, hold = PRESETS[preset]
    if not min_beats <= len(beats) <= max_beats:
        add(f'{preset} videos have {min_beats} to {max_beats} beats; this has {len(beats)}')
    if beats[0].get('function') != 'hook':
        add('the first beat must be the hook')
    if beats[-1].get('function') not in {'next', 'limit_next'}:
        add('the last beat must be next or limit_next')
    if not any(b.get('function') in {'limit', 'limit_next'} for b in beats):
        add('one beat must carry the caveat (limit or limit_next)')
    negative = [b for b in beats if b.get('function') in NEGATIVE_FUNCTIONS]
    if len(negative) > 1:
        add('at most one beat may be about a negative result')

    measured = any(c.get('epistemic_status') == 'measured' for c in claims.values())
    charts = storyboard.get('charts') or {}
    structures = storyboard.get('structures') or {}
    for chart_id, chart in charts.items():
        for row in chart.get('rows') or []:
            claim = claims.get(row.get('claim'))
            if not claim:
                add(f'chart {chart_id}: row {row.get("label")!r} takes its value from a claim in the ledger')
            elif row.get('value') is not None and not _close(row['value'], claim.get('value')):
                add(f'chart {chart_id}: row {row.get("label")!r} value {row.get("value")!r} is not the value of claim {row.get("claim")}')
        for callout in chart.get('callouts') or []:
            if callout.get('claim') and callout['claim'] not in claims:
                add(f'chart {chart_id}: callout claim {callout["claim"]!r} is not in the ledger')
        for row in chart.get('rows') or []:
            if row.get('smiles'):
                _check_smiles(row['smiles'], f'chart {chart_id}: row {row.get("label")!r}', add)
    for ref, spec in structures.items():
        if spec.get('smiles'):
            _check_small_molecule(ref, spec, add)
        elif not _resolve(storyboard_path.parent, str(spec.get('file') or '')).is_file():
            add(f'structure {ref}: file not found: {spec.get("file")}')
    total_words = 0
    used_claims: set[str] = set()
    expressive = 0
    ids = set()
    shot_ids = set()
    for index, beat in enumerate(beats, 1):
        label = beat.get('id') or f'beat {index}'
        if beat.get('id') in ids:
            add(f'{label}: duplicate beat id')
        ids.add(beat.get('id'))
        if beat.get('function') not in FUNCTIONS:
            add(f'{label}: function must be one of {sorted(FUNCTIONS)}')
        narration = str(beat.get('narration') or '')
        spoken = words_of(narration)
        total_words += len(spoken)
        for sentence in sentences_of(narration):
            if len(words_of(sentence)) > MAX_SENTENCE_WORDS:
                add(f'{label}: sentence longer than {MAX_SENTENCE_WORDS} words: "{sentence[:60]}…"')
        if len(spoken) / WORDS_PER_SECOND > MAX_BEAT_SECONDS:
            add(f'{label}: beat longer than {MAX_BEAT_SECONDS} seconds when spoken')
        for pattern, why in ((PLUMBING, 'plumbing'), (UI_TALK, 'camera or interface talk'), (HYPE, 'hype')):
            hit = pattern.search(narration)
            if hit:
                add(f'{label}: {why} in narration: "{hit.group(0)}"')
        hit = CERTAINTY.search(narration)
        cited = [claims.get(c) or {} for c in beat.get('claims') or []]
        if hit and not any(c.get('epistemic_status') == 'measured' for c in cited):
            add(f'{label}: "{hit.group(0)}" needs a measured claim cited in this beat')
        for token in numbers_in(narration):
            if not any(str(c.get('show', c.get('value'))) == token for c in claims.values()):
                add(f'{label}: number {token} is not in the claims ledger')
        if len(words_of(beat.get('headline') or '')) > MAX_HEADLINE_WORDS:
            add(f'{label}: headline is longer than {MAX_HEADLINE_WORDS} words')
        repeated = reads_aloud(narration, on_screen_items(beat, storyboard))
        if repeated:
            add(f'{label}: the screen repeats the narration: "{repeated}"')
        for identifier in beat.get('claims') or []:
            if identifier not in claims:
                add(f'{label}: claim {identifier!r} is not in the ledger')
            used_claims.add(identifier)

        shots = beat.get('shots') or []
        if not shots:
            add(f'{label}: at least one shot is required')
        for number, shot in enumerate(shots, 1):
            tag = f'{label} shot {number}'
            if shot.get('id'):
                if shot['id'] in shot_ids:
                    add(f'{tag}: duplicate shot id {shot["id"]}')
                shot_ids.add(shot['id'])
            if shot.get('kind') not in SHOT_KINDS:
                add(f'{tag}: kind must be one of {sorted(SHOT_KINDS)}')
                continue
            if shot.get('kind') == 'end' and not (beat is beats[-1] and shot is shots[-1]):
                add(f'{tag}: the end card must be the last shot of the last beat')
            if shot.get('kind') == 'number':
                claim = claims.get(shot.get('claim'))
                if not claim:
                    add(f'{tag}: a number shot takes its value from a claim in the ledger')
                elif shot.get('value') is not None and not _close(shot['value'], claim.get('value')):
                    add(f'{tag}: value {shot.get("value")!r} is not the value of claim {shot.get("claim")}')
            if shot.get('kind') == 'chart' and shot.get('chart') not in charts:
                add(f'{tag}: chart {shot.get("chart")!r} is not defined in storyboard.charts')
            if shot['kind'] == 'structure_data' and shot.get('chart') not in charts:
                add(f'{tag}: structure_data needs a defined chart')
            if shot['kind'] in {'structure', 'structure_data'}:
                if shot.get('structure') not in structures:
                    add(f'{tag}: structure {shot.get("structure")!r} is not defined in storyboard.structures')
                keys = shot.get('camera') or []
                for cue in keys:
                    if len(cue) != 2 or not isinstance(cue[1], dict):
                        add(f'{tag}: camera keys are [time, {{angle, zoom, slide}}] pairs')
                if len(keys) < 2:
                    add(f'{tag}: a structure shot needs at least two camera keys')
                elif (abs(keys[-1][1].get('angle', 0) - keys[0][1].get('angle', 0)) < 8
                      and abs(keys[-1][1].get('zoom', 1) - keys[0][1].get('zoom', 1)) < 0.05):
                    add(f'{tag}: the camera must move between its first and last key (8 degrees, or 5 percent zoom)')
            if number > 1 and not shot.get('enter'):
                add(f'{tag}: every shot after the first needs "enter" (how it begins)')
            if number > 1 and shot.get('enter', {}).get('type') not in CUTS:
                add(f'{tag}: unknown cut {shot.get("enter", {}).get("type")!r}')
            if number > 1 and shot['enter'].get('type') in EXPRESSIVE:
                expressive += 1
            if number > 1 and shot['enter'].get('on_word') and shot['enter']['on_word'] not in spoken:
                add(f'{tag}: cut word {shot["enter"]["on_word"]!r} is not in the narration')
            for card in shot.get('cards') or []:
                if len(words_of(str(card))) > 5:
                    add(f'{tag}: card text must be at most five words: "{card}"')
            if shot.get('kind') == 'scheme':
                reactants, product = shot.get('reactants') or [], shot.get('product') or {}
                if not 1 <= len(reactants) <= 3 or not product:
                    add(f'{tag}: a scheme needs one to three reactants and a product')
                for item in [*reactants, product]:
                    if item.get('smiles'):
                        _check_smiles(item['smiles'], tag, add)
                if product.get('smiles') and product.get('highlight'):
                    _check_highlight(product['highlight'], product['smiles'], f'{tag}: product highlight', add)
            if shot.get('kind') == 'table':
                _check_table(shot, tag, claims, add)

        for cue in beat.get('cues') or []:
            if cue.get('action') not in CUE_ACTIONS:
                add(f'{label}: cue action must be one of {sorted(CUE_ACTIONS)}')
            if cue.get('on_word') and cue['on_word'] not in spoken:
                add(f'{label}: cue word {cue["on_word"]!r} is not in the narration')

        cut = beat.get('transition_out')
        if index < len(beats):
            if not isinstance(cut, dict) or cut.get('type') not in CUTS:
                add(f'{label}: transition_out with a known cut is required (the last beat may omit it)')
            else:
                if cut['type'] in EXPRESSIVE:
                    expressive += 1
                match = cut.get('match') or {}
                if cut['type'] == 'match_cut' and not (match.get('from') and match.get('to')):
                    add(f'{label}: a match cut names the shape it carries over ("match": {{"from", "to"}})')
                if cut.get('on_word') and cut['on_word'] not in spoken:
                    add(f'{label}: cut word {cut["on_word"]!r} is not in the narration')

    if not min_words <= total_words <= max_words:
        add(f'{preset} videos speak {min_words} to {max_words} words; this speaks {total_words}')
    budget = EXPRESSIVE_BUDGET[preset] * STYLES[style]
    if expressive > budget:
        add(f'{preset} {style} allows {budget:g} expressive cuts; this has {expressive}')
    if problems:
        raise ValueError('; '.join(problems))
    return {'protocol': PROTOCOL, 'status': 'passed', 'preset': preset, 'style': style,
            'beats': len(beats), 'spoken_words': total_words,
            'estimated_seconds': round(total_words / WORDS_PER_SECOND + hold + 0.3 * (len(beats) - 1), 1),
            'end_hold': hold, 'expressive_cuts': expressive, 'expressive_budget': budget,
            'claims_used': sorted(used_claims)}


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('storyboard', type=Path)
    arguments = parser.parse_args()
    try:
        print(json.dumps(plan(arguments.storyboard.resolve(strict=True)), indent=2))
    except ValueError as error:
        raise SystemExit('Storyboard rejected: ' + str(error))
