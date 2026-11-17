"""Load selected installed instructions without granting any additional tools."""
import json


def instructions(item):
    from tools.skills_tool import skill_view
    sections = []
    requested = [(name, None) for name in item.skills]
    requested.extend(tuple(reference.split('#', 1)) for reference in item.skill_files)
    for name, file_path in requested:
        from contextlib import nullcontext
        from .extensions import capability_scope,extension_home
        scope=capability_scope(extension_home(item)) if name in item.private_skills else nullcontext()
        with scope:
            raw = skill_view(name=name, preprocess=False, allow_setup=False, **({'file_path': file_path} if file_path else {}))
        result = json.loads(raw) if isinstance(raw, str) else raw
        if not result.get('success'):
            raise ValueError('Selected skill is unavailable: ' + name + ('#' + file_path if file_path else ''))
        sections.append(result['content'])
    return '\n\n'.join(sections)
