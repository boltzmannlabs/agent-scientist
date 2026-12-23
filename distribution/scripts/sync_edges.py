"""Refresh only SCI-owned additions inside already assembled disposable builds."""
from pathlib import Path
import filecmp
import json
import shutil
import sys
import tomllib
from tempfile import NamedTemporaryFile
from checkout_runtime import write_receipt
from package_metadata import write as write_metadata
from skill_overlays import apply as apply_skills
ROOT=Path(__file__).resolve().parents[2]


def sync_edges(version):
    build = ROOT.parent / 'builds' / version
    if not (build / '.sci-build.json').is_file():
        raise SystemExit('Not an assembled prototype')
    science = ROOT / 'science'
    adapter = science / 'integrations/hermes'
    plugin = build / 'plugins/boltzmann'
    copied = set()

    def copy_file(source, destination):
        target = Path(destination)
        copied.add(target.relative_to(build).as_posix())
        if target.is_file() and filecmp.cmp(source, target, shallow=False):
            return target
        with NamedTemporaryFile(dir=target.parent, prefix='.sci-sync-', delete=False) as stream:
            temporary = Path(stream.name)
        try:
            shutil.copy2(source, temporary)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        return target

    trees = (
        (science / 'skills', build / 'skills/sci-science'),
        (science / 'specialists', plugin / 'specialists'),
        (science / 'subagent-catalog', plugin / 'specialists/catalog'),
        (science / 'boltzmann', plugin),
        (science / 'specdeck', build / 'plugins/specdeck'),
        (science / 'vendor/specdeck', build / 'plugins/specdeck/vendor'),
        (science / 'persistent_mode', build / 'plugins/persistent_mode'),
        (adapter / 'dashboard', plugin / 'dashboard'),
        (adapter / 'desktop', plugin / 'desktop'),
        (adapter / 'model_provider', build / 'plugins/model-providers/boltzmann_models'),
        (adapter / 'cli_layer', build / 'science_layer'),
        (science / 'vendor/reaction_draw', build / 'science_layer/vendor/reaction_draw'),
    )
    ignore = shutil.ignore_patterns('__pycache__', '*.pyc', '.env', '.env.*')
    for source, destination in trees:
        shutil.copytree(source, destination, dirs_exist_ok=True, ignore=ignore, copy_function=copy_file)
    for source, destination in (
        (adapter / 'host.py', plugin / 'host.py'),
        (adapter / 'plugin.py', plugin / '__init__.py'),
        (adapter / 'rpc.py', build / 'science_layer/rpc.py'),
    ):
        copy_file(source, destination)
    apply_skills(ROOT,build)
    write_metadata(ROOT,build)
    build_meta_path = build / '.sci-build.json'
    build_meta = json.loads(build_meta_path.read_text(encoding='utf-8'))
    expected_version = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']['version']
    if build_meta.get('distribution_version') != expected_version:
        build_meta['distribution_version'] = expected_version
        write_receipt(build_meta_path, build_meta)
    manifest = build / '.sci-synced-edges.json'
    old = json.loads(manifest.read_text()) if manifest.is_file() else []
    for relative in set(old) - copied:
        path = build / relative
        if path.resolve().is_relative_to(build):
            path.unlink(missing_ok=True)
    write_receipt(manifest, sorted(copied))
    print(f'Synced SCI edges: {version}')


if __name__ == '__main__':
    for version in sys.argv[1:] or ['baseline']:
        sync_edges(version)
