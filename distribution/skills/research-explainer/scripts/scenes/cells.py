"""Cells scene pack: an early embryo dividing, a labelled schematic in the material of the opening.

The picture is invented, so it always says so: a small label reads "Illustrative · schematic
cleavage" unless the storyboard writes its own wording with one of those two words in it. It is
3D and moves on its own: each division round splits every cell in two, the children settle against
their neighbours, and the embryo keeps its size. Nothing on it is a measurement, so the shot
carries no numbers; counts such as "sixteen cells after four rounds" come from the ledger.

Storyboard schema
-----------------
Shot dict for ``cells``::

    {"kind": "cells",
     "rounds": 3,                              # division rounds, 1 to 4 (1 cell becomes 2, 4, 8 or 16)
     "on_words": ["divides", "again", "once more"],   # optional: the word each round starts on
     "label": "Illustrative · schematic cleavage"}     # optional wording, "illustrative" or "schematic" in it

Without ``on_words`` the rounds are spread evenly over the shot, the last one finishing in time to
be seen. With them there must be exactly one word per round, each present in the beat's narration.
A division takes 1.9 seconds from one cell to two settled ones.
"""
from __future__ import annotations

import re

KINDS = ('cells',)
MAX_ROUNDS = 4
ROUND = 1.9              # seconds one division takes on the page (cells.js keeps the same number)
LABEL = 'Illustrative · schematic cleavage'
HONEST = re.compile(r'illustrative|schematic', re.I)
WORD = re.compile(r"[\w’'-]+", re.UNICODE)


def _rounds(shot) -> int:
    value = shot.get('rounds', 3)
    return value if isinstance(value, int) and not isinstance(value, bool) else -1


def check(shot, tag, add, storyboard, claims):
    rounds = _rounds(shot)
    if not 1 <= rounds <= MAX_ROUNDS:
        add(f'{tag}: rounds is a whole number from 1 to {MAX_ROUNDS} (one cell becomes 2, 4, 8 or 16); this is {shot.get("rounds", 3)!r}')
    words = shot.get('on_words') or []
    if not isinstance(words, list) or not all(isinstance(word, str) and word.strip() for word in words):
        add(f'{tag}: on_words is a list of words, one per division round')
    elif rounds > 0 and len(words) != rounds:
        add(f'{tag}: on_words names one word per division round, so {rounds} words; this has {len(words)}')
    label = str(shot.get('label') or LABEL)
    if len(WORD.findall(label)) > 12:
        add(f'{tag}: the label is longer than 12 words')
    if not HONEST.search(label):
        add(f'{tag}: the picture is invented, so its label must say "illustrative" or "schematic"')


def layers(shot, beat, kit, env) -> None:
    rounds = max(1, min(MAX_ROUNDS, _rounds(shot) if _rounds(shot) > 0 else 3))
    start, end = float(shot['start']), float(shot['end'])
    words = [str(word) for word in (shot.get('on_words') or [])][:rounds]
    if words:
        first, latest = start + 0.6, max(start + 0.6, end - ROUND - 0.4)        # seen to the end, even in a short beat
        times = [min(max(first, kit._time_on(beat, {'on_word': word}, 0.0)), latest) for word in words]
    else:
        first, last = start + 1.0, max(start + 1.0, end - ROUND - 0.6)
        times = [round(first + (last - first) * index / max(1, rounds - 1) if rounds > 1 else first, 3) for index in range(rounds)]
    key = f"cells:{shot['id']}"
    env['layers'][key] = {'type': 'cells', 'start': start, 'end': end, 'divisions': [round(at, 3) for at in times],
                          'label': str(shot.get('label') or LABEL)}
    shot['layers'].append({'key': key, 'type': 'cells', 'slot': 'frame'})
