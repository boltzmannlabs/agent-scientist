"""Run inert package checks with the distribution's managed runtime."""
from pathlib import Path
import argparse
import subprocess

from launch import environment, interpreter

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', choices=['baseline', 'candidate'], default='candidate')
    args, options = parser.parse_known_args()
    _, env = environment(args.runtime, state_set='package-validation')
    command = [str(interpreter(args.runtime)), '-m', 'science_layer.subagent_catalog_validate', '--root', str(ROOT), *options]
    return subprocess.call(command, cwd=ROOT.parent / 'builds' / args.runtime, env=env)


if __name__ == '__main__':
    raise SystemExit(main())
