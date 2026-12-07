"""Fetch exact public supporting-plugin source for controlled, offline acceptance checks."""

from pathlib import Path
import json
import subprocess
import tempfile
import shutil
import argparse

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--backend", action="store_true")
parser.add_argument("--runtime", choices=["baseline", "candidate"], default="candidate")
args = parser.parse_args()

ROOT = Path(__file__).resolve().parents[2]
lock = json.loads((ROOT / "distribution/package-sources.lock.json").read_text())[
    "support_plugin"
]
source = lock["repository"]
commit = lock["commit"]
cache = ROOT.parent / "cache/subagent-support"
cache.mkdir(parents=True, exist_ok=True)
target = cache / commit
if not target.exists():
    with tempfile.TemporaryDirectory(dir=cache, prefix=".fetch-") as folder:
        staged = Path(folder) / "source"
        subprocess.run(
            ["git", "clone", "--quiet", "--no-checkout", source, str(staged)],
            check=True,
            timeout=120,
        )
        subprocess.run(
            ["git", "checkout", "--quiet", "--detach", commit],
            cwd=staged,
            check=True,
            timeout=60,
        )
        shutil.move(staged, target)
actual = subprocess.check_output(
    ["git", "rev-parse", "HEAD"], cwd=target, text=True
).strip()
if actual != commit:
    raise SystemExit("Supporting-plugin cache differs from the reviewed commit")
print(target)

if args.backend:
    import launch

    runtime = ROOT.parent / "builds" / args.runtime
    code = """import sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import pm
from science_layer.retrosynthesis_package import REQUIREMENTS
python=pm.ensure_environment('retrosynthesis-migration-check',REQUIREMENTS,root=Path(sys.argv[2]),explicit=True)
Path(sys.argv[3]).write_text(str(python))
print('Managed backend prepared')
"""
    subprocess.run(
        [
            str(launch.interpreter(args.runtime)),
            "-I",
            "-c",
            code,
            str(runtime),
            str(ROOT.parent / "data/migration-backend"),
            str(cache / "backend-python.txt"),
        ],
        check=True,
        cwd=runtime,
        timeout=1800,
    )
