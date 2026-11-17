"""Distribute additive SCI skills without overriding a newer native skill of the same name."""
import json,shutil
from pathlib import Path


def apply(root,build):
    original=json.loads((build/'.sci-upstream-tree.json').read_text())
    native={Path(name).parent.name for name in original if name.startswith('skills/') and name.endswith('/SKILL.md')}
    installed=[];skipped=[]
    for skill in sorted((root/'distribution/skills').glob('*/SKILL.md')):
        name=skill.parent.name
        if name in native:skipped.append(name);continue
        relative=Path('skills/sci-distribution')/name
        shutil.copytree(skill.parent,build/relative,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        installed.append({'name':name,'path':relative.as_posix()})
    (build/'.sci-skill-overlays.json').write_text(json.dumps({'installed':installed,'native_preferred':skipped},indent=2)+'\n')
