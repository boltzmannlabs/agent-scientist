"""Curriculum runs: break one natural-language goal into adaptive subgoals and accomplish it.

    python curriculum_backend.py status <run>
    python curriculum_backend.py propose <run> <subgoal.json>
    python curriculum_backend.py complete <run> <subgoal_id> <execution.json>
    python curriculum_backend.py judge <run> <subgoal_id> <judgment.json>
    python curriculum_backend.py note|block <run> <text>
    python curriculum_backend.py report <run>
    python curriculum_backend.py apply-steer <run> <steer.json>

A run lives in the active profile under outputs/curriculum/<run-id>/. Its goal specification
(goal.json) and append-only ledger (ledger.jsonl) hold every fact; every other file in the folder
is rebuilt from the ledger. Nothing changes except through this module:

  - no subgoal may be proposed while another subgoal is open, awaiting judgment, awaiting a steer,
    paused/stopped, or after the subgoal budget is spent;
  - no completed subgoal is accepted without a plain-words summary and verified artifact files;
  - judging `accomplished` requires at least one recorded artifact file;
  - the run stops by itself when consecutive failures reach the limit or the budget is spent.

Steering, pausing, resuming and stopping belong to the user; they are reached only through the
/curriculum command, never through this program.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    from science_layer import curriculum_ledger as ledger
    from science_layer import curriculum_report as report
except ImportError:                      # run as a plain script from the source folder
    import curriculum_ledger as ledger
    import curriculum_report as report

COMMANDS = ('status', 'propose', 'complete', 'judge', 'note', 'block', 'report', 'apply-steer')


def load_object(path: str, what: str) -> dict[str, Any]:
    """The JSON object in a file the agent wrote, or a plain error naming the file."""
    file = Path(path).expanduser()
    try:
        data = json.loads(file.read_text(encoding='utf-8'))
    except OSError as error:
        raise ValueError(f'the {what} file could not be read: {error}') from error
    except json.JSONDecodeError as error:
        raise ValueError(f'the {what} file {file} is not valid JSON: {error}') from error
    if not isinstance(data, dict):
        raise ValueError(f'the {what} file {file} must hold one JSON object')
    return data


def _need(args: list[str], count: int, usage: str) -> None:
    if len(args) < count:
        raise ValueError(f'usage: curriculum_backend.py {usage}')


FILES = {'propose': 'subgoal', 'complete': 'execution', 'judge': 'judgment', 'apply-steer': 'steer'}


def dispatch(command: str, args: list[str]) -> dict[str, Any]:
    """Run one command and return what it produced, as JSON-ready data."""
    if command == 'status':
        _need(args, 1, 'status <run>')
        return ledger.snapshot(ledger.find_run(args[0]))
    if command in {'propose', 'apply-steer'}:
        _need(args, 2, f'{command} <run> <{FILES[command]}.json>')
        return getattr(ledger, command.replace('-', '_'))(args[0], load_object(args[1], FILES[command]))
    if command in {'complete', 'judge'}:
        _need(args, 3, f'{command} <run> <subgoal_id> <{FILES[command]}.json>')
        data = load_object(args[2], FILES[command])
        return getattr(ledger, command)(args[0], args[1], data)
    if command == 'report':
        _need(args, 1, 'report <run>')
        return report.build_report(args[0])
    if command in {'note', 'block'}:
        _need(args, 2, f'{command} <run> <text>')
        return getattr(ledger, command)(args[0], ' '.join(args[1:]))
    raise ValueError(f'unknown command {command!r}')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Curriculum runs.',
                                     formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument('command', choices=COMMANDS)
    parser.add_argument('args', nargs='*')
    options = parser.parse_args(argv)
    try:
        result = dispatch(options.command, options.args)
    except (ValueError, OSError) as error:
        print('Curriculum: ' + str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
