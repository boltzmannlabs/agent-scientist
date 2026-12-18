"""Dashboard scene pack: the user's own SCI session replayed as the real chat interface.

The shot is drawn from the evidence bundle beside the storyboard (`evidence.json`, the rows
`/explain_video` writes: {'role': 'user'|'assistant'|'tool', 'text', 'message_id', 'tool'}), never
from a screen recording. The question types itself into the composer and is sent, one chip lights
up per tool row, result cards arrive (text, an optional claim-backed chart, an optional schematic
structure), and the final answer card types itself in step with the narration. An optional zoom
pushes into one card at the end of the shot so the next shot can take over from it.

Shot fields (all optional unless stated):
    zoom           "structure" | "chart" | "answer" — the card the camera pushes into at the end
    zoom_seconds   length of that push (default 1.6 s)
    question       override for the typed question; must appear in a user row of the evidence
    answer         override for the typed answer; must appear in an assistant row
    answer_words   cap on the typed answer (default 18 words, cut at a sentence boundary)
    tools          how many tool chips are shown (default 6; the rest count in the steps summary)
    text_cards     how many progress cards are shown (default 2, evenly spaced over the run)
    chart_card     {"claim", "label", "sub", "max"} — a small card whose value comes from the ledger
    structure_card {"label", "caption"} — a card with a code-drawn schematic molecule placeholder
    model          label for the composer's model pill (a name only; never a credential)
    evidence       path to the bundle, relative to the storyboard folder (default "evidence.json")

Beat cues this pack honours (action "show"): targets "question", "answer", "tool/<n>" (1-based,
over the chips actually shown) or a chip's tool name, and "card/<n>" (1-based over the cards
before the answer). Anything the beat does not cue staggers from the shot start.

Redaction: every string that reaches the screen passes `redact`, which drops API keys, tokens and
credentials (rules documented in README.md). `check` rejects the shot when redaction would change
any on-screen text, so secrets stop at the plan gate, not at render time.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

KINDS = ('dashboard',)
TOKEN = re.compile(r"\S+", re.UNICODE)
ZOOMS = ('structure', 'chart', 'answer')
DESIGN_W, DESIGN_H = 1744, 600          # the recreated interface's design size on the stage
TYPE_SPEED = 34.0                       # composer typing, characters per second
TYPE_CAP = 1.6                          # the typing never eats more of the beat than this
TOOL_STEP = 0.45                        # stagger between tool chips without explicit cues
CARD_STEP = 0.55                        # stagger between result cards
RUNNING_FOR = 0.42                      # a chip shows "Running" this long before "Finished"
DEFAULT_TOOLS = 6
DEFAULT_TEXT_CARDS = 2
DEFAULT_ANSWER_WORDS = 18

# A secret is anything that would grant access if it were readable on screen. Each rule is
# anchored so ordinary words and numbers never match; the whole match is replaced.
SECRET_RULES = (
    (re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{12,}\b"), 'prefixed API key (OpenAI/Stripe style)'),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), 'AWS access key id'),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), 'GitHub token'),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), 'Slack token'),
    (re.compile(r"\bglpat-[A-Za-z0-9_-]{15,}\b"), 'GitLab personal access token'),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]{8,})?"), 'JWT'),
    (re.compile(r"(?i)\b(?:api[_-]?key|apikey|auth[_-]?token|access[_-]?token|token|secret|password|"
                r"passwd|pwd|authorization|bearer|credential)\b[\"']?\s*[:=]\s*[\"']?[^\s\"',;]{6,}"),
     'keyed credential'),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{16,}=*"), 'authorization header'),
    (re.compile(r"\b[0-9a-fA-F]{32,}\b"), 'long hex secret'),
)


def redact(text: str) -> tuple[str, str | None]:
    """(safe text, first rule matched). Nothing that a rule matches survives onto the screen."""
    text = str(text or '')
    for pattern, why in SECRET_RULES:
        if pattern.search(text):
            text = pattern.sub('[redacted]', text)
            return text, why
    return text, None


# ------------------------------------------------------------------ evidence

def _folder() -> Path:
    """The storyboard's folder: the scripts are always invoked as `plan.py <storyboard>`."""
    for argument in reversed(sys.argv[1:]):
        path = Path(argument)
        if path.suffix == '.json' and not str(path).startswith('-'):
            return path.parent
    return Path.cwd()


def _bundle_path(shot: dict, folder: Path) -> Path:
    return folder / str(shot.get('evidence') or 'evidence.json')


def _load_rows(shot: dict, folder: Path) -> list[dict]:
    """The conversation rows of the evidence bundle, in order."""
    path = _bundle_path(shot, folder)
    if not path.is_file():
        raise ValueError(f'dashboard shot needs an evidence bundle beside the storyboard: {path} is missing')
    try:
        bundle = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as error:
        raise ValueError(f'dashboard shot: {path.name} is not readable JSON: {error}') from None
    rows = bundle.get('evidence') if isinstance(bundle, dict) else bundle
    if not isinstance(rows, list) or not rows:
        raise ValueError(f'dashboard shot: {path.name} carries no conversation rows')
    return [row for row in rows if isinstance(row, dict) and str(row.get('text') or '').strip()]


def _clean(text: str) -> str:
    """Markdown and newlines off; the interface never renders rich text from the bundle."""
    text = re.sub(r"`{1,3}([^`]*)`{1,3}", r"\1", str(text or ''))
    text = re.sub(r"\*\*?([^*]*)\*\*?", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s+", '', text, flags=re.M)
    return ' '.join(text.split())


def _shorten(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit - 1]
    trimmed = cut[:cut.rfind(' ')] if ' ' in cut else cut
    return trimmed.rstrip(' ,;:.') + '…'


def _first_sentence(text: str, limit: int) -> str:
    """The first sentence, or the first clause when the sentence alone is too long."""
    sentence = re.split(r'(?<=[.!?])\s+', text, 1)[0]
    if len(sentence) > limit:
        clause = re.split(r'(?<=[;:,])\s+', sentence, 1)[0]
        return _shorten(clause if len(clause) >= limit // 2 else sentence, limit)
    return _shorten(sentence, limit)


def _answer_trim(tokens: list[str], cap: int) -> list[str]:
    """Whole tokens up to `cap`, cut back to the last sentence (or clause) end."""
    tokens = tokens[:cap]
    boundary = 0
    for index, token in enumerate(tokens):
        if index + 1 >= max(3, cap // 2) and re.search(r'[.!?]$', token):
            boundary = index + 1
            break
    if not boundary:
        for index, token in enumerate(tokens):
            if index + 1 >= max(2, cap * 3 // 10) and re.search(r'[;:]$', token):
                boundary = index + 1
    return tokens[:boundary] if boundary >= 2 else tokens


def _tool_status(raw: str) -> str:
    """One short muted line for a tool chip, taken from the top of the tool result."""
    text = str(raw or '').strip()
    if text.startswith('{'):
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict):
            for key in ('status', 'summary', 'message', 'name'):
                if isinstance(data.get(key), str) and data[key].strip():
                    return _shorten(_clean(data[key]), 46)
            for key in ('output', 'results', 'content'):
                if isinstance(data.get(key), str) and data[key].strip():
                    return _shorten(data[key].strip().splitlines()[0], 46)
            flat = ', '.join(f"{k}: {data[k]}" for k in list(data)[:2]
                             if isinstance(data[k], (bool, int, float, str)))
            if flat:
                return _shorten(_clean(flat), 46)
    return _shorten(text.splitlines()[0] if text else '', 46)


# -------------------------------------------------------------------- timing

def _norm(text: str) -> str:
    return ' '.join(_clean(text).lower().replace('’', "'").split())


def _cued(explicit: list[dict], target: str, kit) -> dict | None:
    return next((c for c in explicit if c.get('action') == 'show' and kit._target(c) == target), None)


def _at(beat: dict, cue: dict | None, fallback: float, kit) -> float:
    return kit._time_on(beat, cue, 0.0) if cue else fallback


def _pin(value: float, start: float, end: float, keep: float = 0.3) -> float:
    """Every event stays inside its own shot, leaving `keep` seconds before the cut."""
    return round(max(start, min(value, end - keep)), 3)


def _segment(count: int, pinned: dict, first_at: float, step: float, deadline: float, start: float, end: float) -> list[float]:
    """Times for one column segment: cued items hold their word, the rest stagger between them.

    A cue can delay an item but never lets it overtake an earlier one; when the stagger would run
    past the segment's deadline (the voice-driven answer) it compresses between the pinned points.
    """
    times = [pinned.get(index) for index in range(count)]
    chain = first_at
    for index in range(count):
        if times[index] is None:
            times[index] = max(chain, first_at)
        chain = times[index] + step
    if count and deadline > first_at and times[-1] + step > deadline:
        uncued = [index for index in range(count) if index not in pinned]
        if uncued:
            first, last = uncued[0], uncued[-1]
            anchor_before = max([times[i] for i in range(first) if times[i] is not None] or [first_at])
            anchor_after = min([times[i] for i in range(last + 1, count) if times[i] is not None] or [deadline])
            room = max(0.05, anchor_after - 0.15 - anchor_before)
            slots = len(uncued) + 1
            for position, index in enumerate(uncued, 1):
                times[index] = anchor_before + room * position / slots
    return [_pin(max(at, first_at), start, end, 0.35) for at in times]


def _word_chunks(text: str, times: list[dict]) -> list[dict]:
    """Whitespace tokens of the raw text with the given {s, e} spans, one per token."""
    tokens = TOKEN.findall(text)
    if len(tokens) != len(times):
        raise ValueError(f'dashboard shot: answer timing covers {len(times)} words for {len(tokens)} tokens')
    return [{'text': token, 's': span['s'], 'e': span['e']} for token, span in zip(tokens, times)]


def _answer_words(shot: dict, beat: dict, rows: list[dict], answer_at: float, kit) -> tuple[str, list[dict], bool]:
    """The answer's raw tokens and each one's spoken time, plus whether the voice speaks them.

    When the narration speaks the answer, its word times are used directly so the card keeps in
    step with the voice; otherwise the card types at the narration's own pace, compressed to
    finish by the cut when the tokens would overrun it.
    """
    source = str(shot.get('answer') or '')
    if not source:
        for row in reversed(rows):
            if row.get('role') == 'assistant':
                source = row['text']
                break
    cap = max(4, int(shot.get('answer_words') or DEFAULT_ANSWER_WORDS))
    tokens = _answer_trim(TOKEN.findall(_clean(source)), cap)
    text = ' '.join(tokens)
    narration = kit.words_of(str(beat.get('narration') or ''))
    answer_word_seq = kit.words_of(text)
    slice_len = len(answer_word_seq)
    beat_spans = beat['words'] or [{'s': answer_at, 'e': answer_at + 1.0}]
    direct = slice_len and slice_len <= len(beat_spans) and \
        [w.lower() for w in narration[-slice_len:]] == [w.lower() for w in answer_word_seq]
    if direct and len(tokens) == slice_len:      # the voice speaks these very words
        return text, _word_chunks(text, beat_spans[-slice_len:]), True
    pace_words = [w['w'] for w in beat_spans]
    characters = sum(len(w) + 1 for w in pace_words)
    seconds = max(0.4, beat_spans[-1]['e'] - beat_spans[0]['s'])
    per_char = seconds / max(1, characters)      # the narration's own pace, seconds per character
    spans, clock = [], max(answer_at, beat_spans[0]['s'])
    for token in tokens:
        step = (len(token) + 1) * per_char
        spans.append({'s': round(clock, 3), 'e': round(clock + step, 3)})
        clock += step
    limit = beat['end'] - 0.15                   # finished before the cut, not clipped by it
    if spans and spans[-1]['e'] > limit:
        shrink = (limit - spans[0]['s']) / (spans[-1]['e'] - spans[0]['s'])
        if shrink > 0:
            spans = [{'s': round(spans[0]['s'] + (s['s'] - spans[0]['s']) * shrink, 3),
                      'e': round(spans[0]['s'] + (s['e'] - spans[0]['s']) * shrink, 3)} for s in spans]
    return text, _word_chunks(text, spans), False


def layers(shot: dict, beat: dict, kit, env: dict) -> None:
    rows = _load_rows(shot, env['folder'])
    explicit = env['explicit'] or []
    start, end = shot['start'], shot['end']
    span = max(0.8, end - start)

    # 1. The question: typed into the composer, then sent.
    asked = [r for r in rows if r.get('role') == 'user']
    question = _clean(shot['question']) if shot.get('question') else (_clean(asked[0]['text']) if asked else '')
    if not question:
        raise ValueError('dashboard shot: the evidence has no user message to type; name "question" on the shot')
    question = _shorten(question, 110)
    q_at = _pin(_at(beat, _cued(explicit, 'question', kit), start + kit.LEAD, kit), start, end - 1.2, 0.5)
    typed_by = q_at + min(TYPE_CAP, len(question) / TYPE_SPEED)

    # 2. The answer first: its words belong to the voice, so the montage has to fit before them.
    a_at = _pin(_at(beat, _cued(explicit, 'answer', kit), max(typed_by + 0.6, start + span * 0.52), kit),
                start, end, 0.8)
    answer_text, answer_words, direct = _answer_words(shot, beat, rows, a_at, kit)
    if direct and answer_words:
        a_at = _pin(answer_words[0]['s'] - 0.25, start, end, 0.8)
    deadline = a_at - 0.25                      # every card is in place just before the answer

    # 3. Tool chips: one per tool row, capped and evenly spaced over the whole run.
    tool_rows = [r for r in rows if r.get('role') == 'tool']
    cap_tools = max(1, int(shot.get('tools') or DEFAULT_TOOLS))
    picked = tool_rows
    if len(tool_rows) > cap_tools:
        stride = len(tool_rows) / cap_tools
        picked = [tool_rows[min(len(tool_rows) - 1, int(i * stride))] for i in range(cap_tools)]
    pinned = {}
    for index, row in enumerate(picked, 1):
        cue = _cued(explicit, f'tool/{index}', kit) or _cued(explicit, str(row.get('tool') or ''), kit)
        if cue:
            pinned[index - 1] = _pin(_at(beat, cue, typed_by + 0.25, kit), typed_by, end, 0.35)
    chip_times = _segment(len(picked), pinned, typed_by + 0.25, TOOL_STEP, deadline, start, end)
    tools = []
    for index, row in enumerate(picked):
        at = chip_times[index]
        safe, _ = redact(_tool_status(row['text']))
        tools.append({'name': str(row.get('tool') or 'tool'), 'status': safe, 'at': at,
                      'done': round(min(at + RUNNING_FOR, end - 0.05), 3)})

    # 4. Result cards: progress messages, then the optional chart and structure cards.
    said = [r for r in rows if r.get('role') == 'assistant']
    if shot.get('answer'):
        answer_row = next((r for r in said if _norm(shot['answer']) in _norm(r['text'])), said[-1] if said else None)
    else:
        answer_row = said[-1] if said else None
    progress = [r for r in said if r is not answer_row]
    cap_cards = max(0, int(shot.get('text_cards') if shot.get('text_cards') is not None else DEFAULT_TEXT_CARDS))
    chosen = []
    if progress and cap_cards:
        stride = len(progress) / cap_cards
        chosen = [progress[min(len(progress) - 1, int(i * stride))] for i in range(cap_cards)]
    claims = env.get('claims') or {}
    chart = shot.get('chart_card') or {}
    structure = shot.get('structure_card') or {}
    card_specs = [(kind, spec, _cued(explicit, f'card/{index + 1}', kit))
                  for index, (kind, spec) in enumerate([('text', row) for row in chosen] +
                                                       ([('chart', chart)] if chart else []) +
                                                       ([('structure', structure)] if structure else []))]
    cards_after = (chip_times[-1] + CARD_STEP) if chip_times else typed_by + 0.4
    pinned = {}
    for index, (_, _, cue) in enumerate(card_specs):
        if cue:
            pinned[index] = _pin(_at(beat, cue, cards_after, kit), start, end, 0.35)
    card_times = _segment(len(card_specs), pinned, cards_after, CARD_STEP, deadline, start, end)
    cards = []
    for (kind, spec, _), at in zip(card_specs, card_times):
        if kind == 'chart':
            claim = claims[str(spec.get('claim'))]
            cards.append({'kind': 'chart', 'at': at, 'label': str(spec.get('label') or claim.get('label') or 'score'),
                          'sub': str(spec.get('sub') or ''), 'value': float(claim.get('value') or 0),
                          'decimals': int(spec.get('decimals', 2)), 'max': float(spec.get('max') or 1.0)})
        elif kind == 'structure':
            cards.append({'kind': 'structure', 'at': at, 'label': str(spec.get('label') or 'structure'),
                          'caption': str(spec.get('caption') or '')})
        else:
            safe, _ = redact(_first_sentence(_clean(spec['text']), 120))
            cards.append({'kind': 'text', 'text': safe, 'at': at})
    card_total = len(progress) + (1 if chart else 0) + (1 if structure else 0)

    # 5. The zoom: the last `zoom_seconds` of the shot, pushing into one card.
    zoom = shot.get('zoom')
    seconds = float(shot.get('zoom_seconds') or 1.6)
    zoom_at = {'target': zoom, 'start': round(max(start + 0.8, end - seconds), 3), 'end': round(end, 3)} \
        if zoom in ZOOMS else None

    key = f"dashboard:{beat['id']}"
    env['layers'][key] = {
        'type': 'dashboard',
        'design': {'w': DESIGN_W, 'h': DESIGN_H},
        'title': 'Agent Scientist — Chat',
        'model': str(shot.get('model') or ''),
        'question': {'text': question, 'at': q_at, 'typedBy': round(typed_by, 3)},
        'tools': tools, 'toolTotal': len(tool_rows),
        'cards': cards, 'cardTotal': card_total,
        'answer': {'text': answer_text, 'at': a_at, 'words': answer_words},
        'zoom': zoom_at,
    }
    for identifier, at in [('question', q_at)] + \
                          [(f'tool/{i}', t['at']) for i, t in enumerate(tools, 1)] + \
                          [(f'card/{i}', c['at']) for i, c in enumerate(cards, 1)] + \
                          [('answer', a_at)]:
        kit._cue(env['cues'], f"{key}:{identifier}", at, key, 'show')
    shot['layers'].append({'key': key, 'type': 'dashboard', 'slot': 'hero'})


# ----------------------------------------------------------------- plan gate

def _beat_of(shot: dict, storyboard: dict) -> dict | None:
    """The beat this shot belongs to: plan.py hands check() the shot from its beat's own list."""
    for beat in storyboard.get('beats') or []:
        for candidate in beat.get('shots') or []:
            if candidate is shot or candidate == shot:
                return beat
    return None


def check(shot: dict, tag: str, add, storyboard: dict, claims: dict) -> None:
    """Reject a missing bundle, an unknown zoom or cue target, and any secret on screen."""
    folder = _folder()
    path = _bundle_path(shot, folder)
    rows = None
    if not path.is_file():
        add(f'{tag}: the evidence bundle is missing: {path} (the dashboard only replays evidence)')
        rows = None
    else:
        try:
            rows = _load_rows(shot, folder)
        except ValueError as error:
            add(f'{tag}: {error}')
            rows = None

    zoom = shot.get('zoom')
    if zoom is not None and zoom not in ZOOMS:
        add(f"{tag}: zoom must be one of {list(ZOOMS)} or omitted, not {zoom!r}")
    if zoom == 'chart' and not shot.get('chart_card'):
        add(f"{tag}: zoom 'chart' needs a chart_card on the shot")
    if zoom == 'structure' and not shot.get('structure_card'):
        add(f"{tag}: zoom 'structure' needs a structure_card on the shot")
    chart = shot.get('chart_card') or {}
    if chart and str(chart.get('claim')) not in claims:
        add(f"{tag}: chart_card claim {chart.get('claim')!r} is not in the ledger")
    for field, floor in (('tools', 1), ('text_cards', 0), ('answer_words', 4)):
        value = shot.get(field)
        if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < floor):
            add(f'{tag}: {field} must be a whole number of at least {floor}')
    seconds = shot.get('zoom_seconds')
    if seconds is not None and (not isinstance(seconds, (int, float)) or isinstance(seconds, bool)
                                or not 0.6 <= float(seconds) <= 6.0):
        add(f'{tag}: zoom_seconds must be a number of seconds from 0.6 to 6.0')

    if rows is None:
        return
    asked = [r for r in rows if r.get('role') == 'user']
    said = [r for r in rows if r.get('role') == 'assistant']
    tools = [r for r in rows if r.get('role') == 'tool']
    if shot.get('question') and not any(_norm(shot['question']) in _norm(r['text']) for r in asked):
        add(f'{tag}: question is not in the evidence; the dashboard only types what the session asked')
    if shot.get('answer') and not any(_norm(shot['answer']) in _norm(r['text']) for r in said):
        add(f'{tag}: answer is not in the evidence; the dashboard only types what the session answered')
    if not asked and not shot.get('question'):
        add(f'{tag}: the evidence has no user message; name the text to type with "question"')
    if not said:
        add(f'{tag}: the evidence has no assistant message to show as the answer')

    # Cue targets must name something this shot actually shows.
    beat = _beat_of(shot, storyboard) or {}
    cap_tools = max(1, int(shot.get('tools') or DEFAULT_TOOLS))
    shown_tools = tools if len(tools) <= cap_tools else [tools[int(i * len(tools) / cap_tools)] for i in range(cap_tools)]
    cap_cards = max(0, int(shot.get('text_cards') if shot.get('text_cards') is not None else DEFAULT_TEXT_CARDS))
    card_total = min(len(said) - 1, cap_cards) + (1 if chart else 0) + (1 if shot.get('structure_card') else 0)
    shown_names = {str(r.get('tool') or '') for r in shown_tools}
    all_names = {str(r.get('tool') or '') for r in tools}
    for cue in beat.get('cues') or []:
        if cue.get('action') != 'show':
            continue
        target = str(cue.get('target') or cue.get('to') or cue.get('value') or '')
        mine = (target in {'question', 'answer'} or re.match(r'(tool|card)/\d+$', target)
                or target in all_names)
        if not mine:
            continue                            # another pack's or the core's target
        number = re.match(r'(?:tool|card)/(\d+)$', target)
        if number and target.startswith('tool/') and int(number.group(1)) > len(shown_tools):
            add(f'{tag}: cue target {target} is beyond the {len(shown_tools)} tool chips this shot shows')
        elif number and target.startswith('card/') and int(number.group(1)) > max(0, card_total):
            add(f'{tag}: cue target {target} is beyond the {card_total} cards this shot shows')
        elif target in all_names - shown_names:
            add(f'{tag}: cue target {target!r} runs in the evidence but is not among the chips on screen')
        elif target == 'question' and not asked and not shot.get('question'):
            add(f'{tag}: cue target question has no user message to type')
        elif target == 'answer' and not said:
            add(f'{tag}: cue target answer has no assistant message to type')

    # Nothing that redaction would change may reach the screen: every text the view can draw.
    texts = [r['text'] for r in asked] + [r['text'] for r in said] + \
            [_tool_status(r['text']) for r in tools]
    for label, item in (('chart_card.label', chart.get('label')), ('structure_card.label', (shot.get('structure_card') or {}).get('label')),
                        ('structure_card.caption', (shot.get('structure_card') or {}).get('caption')), ('model', shot.get('model'))):
        if item:
            texts.append(str(item))
    for text in texts:
        cleaned = _clean(text)
        safe, why = redact(cleaned)
        if safe != cleaned:
            add(f'{tag}: {why} would reach the screen; drop it from the evidence view of this shot')
