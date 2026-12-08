"""The shipped scientific bundle uses native skill synchronization and lookup."""

from collections import Counter
import json
from pathlib import Path

from agent.skill_utils import parse_frontmatter
from plugins.boltzmann.host import profile_scope
from tools.skills_sync import sync_skills
from tools.skills_tool import find_all_skills, skill_view


def test_scientific_bundle_has_unique_loadable_skills_and_respects_profile_opt_out(science_home):
    bundled = Path(__file__).resolve().parents[3] / 'skills' / 'sci-science'
    declared = {}
    for path in bundled.rglob('SKILL.md'):
        metadata, _ = parse_frontmatter(path.read_text(encoding='utf-8'))
        name = metadata['name']
        assert name not in declared, f'Duplicate scientific skill {name}'
        declared[name] = metadata

    added = {
        name for name, metadata in declared.items()
        if metadata.get('author') == 'Agent Scientist' and metadata.get('metadata', {}).get('upstream')
    }
    assert added

    enabled = science_home / 'profiles' / 'enabled'
    opted_out = science_home / 'profiles' / 'opted-out'
    for profile in (enabled, opted_out):
        profile.mkdir(parents=True)
    (opted_out / '.no-bundled-skills').touch()

    with profile_scope(enabled):
        sync_skills(quiet=True)
        counts = Counter(row['name'] for row in find_all_skills())
        assert all(counts[name] == 1 for name in added)
        for name in sorted(added):
            result = json.loads(skill_view(name, preprocess=False, allow_setup=False))
            assert result['success'], (name, result)

    with profile_scope(opted_out):
        sync_skills(quiet=True)
        assert added.isdisjoint(row['name'] for row in find_all_skills())

    with profile_scope(enabled):
        sync_skills(quiet=True)
        assert Counter(row['name'] for row in find_all_skills()) == counts


def test_initialize_and_profile_creation_keep_single_canonical_bundled_skills(science_home):
    import importlib.util
    from plugins.boltzmann import profiles
    from plugins.boltzmann.host import prototype_root

    script = prototype_root() / 'distribution/distribution/scripts/launch.py'
    spec = importlib.util.spec_from_file_location('sci_launch_test', script)
    launch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launch)

    fresh = science_home / 'profiles' / 'fresh-init'
    fresh.mkdir(parents=True)
    launch.initialize(fresh)
    assert not (fresh / 'skills' / 'scientific-writing').exists()
    assert (fresh / 'skills' / 'sci-science' / 'research' / 'scientific-writing' / 'SKILL.md').is_file()
    with profile_scope(fresh):
        sync_skills(quiet=True)
        names = [row['name'] for row in find_all_skills(skip_disabled=True)]
        assert 'scientific-writing' in names
        assert 'sci-science/research/scientific-writing' not in names
        assert len(names) == len(set(names))
        manifest = (fresh / 'skills' / '.bundled_manifest').read_text(encoding='utf-8')
        assert 'scientific-writing:' in manifest

    created = profiles.create('selected-skills', skills=['scientific-writing', 'biopython'])
    assert not (created / 'skills' / 'scientific-writing').exists()
    assert (created / 'skills' / 'sci-science' / 'research' / 'scientific-writing' / 'SKILL.md').is_file()
    with profile_scope(created):
        sync_skills(quiet=True)
        names = [row['name'] for row in find_all_skills(skip_disabled=True)]
        assert 'scientific-writing' in names and 'biopython' in names
        assert 'sci-science/research/scientific-writing' not in names
        assert 'sci-science/bioinformatics/biopython' not in names
        assert len(names) == len(set(names))

