"""Dry-run by default; copy approved data into a new prototype-only destination."""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('launch', ROOT / 'distribution/scripts/launch.py')
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--source', required=True)
p.add_argument('--destination', required=True)
p.add_argument('--version', choices=['baseline', 'candidate'], default='candidate')
p.add_argument('--apply', action='store_true')
p.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
args = p.parse_args()
if not args.worker:
    _, env = launch.environment(args.version)
    raise SystemExit(subprocess.call([str(launch.interpreter(args.version)), str(Path(__file__).resolve()),
                                     '--worker', *sys.argv[1:]], env=env, cwd=ROOT.parent/'builds'/args.version))
from plugins.boltzmann import migration
operation = migration.apply if args.apply else migration.plan
print(json.dumps(operation(args.source, args.destination), indent=2))
