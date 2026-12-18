"""Reference scene pack: one minimal shot kind that shows the contract every other pack follows.

A pack declares `KINDS`, builds its layers in `layers(shot, beat, kit, env)` and states its gate
rules in `check(shot, tag, add, storyboard, claims)`. The page side lives in stage/scenes/.
"""
import re

KINDS = ('callout',)
WORD = re.compile(r"[\w’'-]+", re.UNICODE)


def layers(shot, beat, kit, env):
    key = f"callout:{beat['id']}"
    env['layers'][key] = {'type': 'callout', 'text': shot['text']}
    shot['layers'].append({'key': key, 'type': 'callout', 'slot': 'full'})


def check(shot, tag, add, storyboard, claims):
    text = str(shot.get('text') or '').strip()
    if not text:
        add(f'{tag}: a callout needs text')
    elif len(WORD.findall(text)) > 12:
        add(f'{tag}: a callout is at most twelve words')
