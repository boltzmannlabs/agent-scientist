"""Research-depth runs: one question, pushed until it is answered or falsified.

    python research_depth_backend.py status <run>
    python research_depth_backend.py baseline <run> <baseline.json>
    python research_depth_backend.py begin <run> <plan.json>
    python research_depth_backend.py finish <run> <experiment> <result.json>
    python research_depth_backend.py decide <run> <experiment> <decision.json>
    python research_depth_backend.py park|note|block <run> <text>
    python research_depth_backend.py findings <run> <findings.md>
    python research_depth_backend.py report <run>
    python research_depth_backend.py apply-steer <run> <steer.json>

A run lives in the active profile under outputs/research-depth/<run-id>/. Its charter is the
contract: one question, the edge of what is known, a baseline, a target, a budget and stop
conditions. Its ledger (ledger.jsonl) is an append-only list of everything that happened; every other
file in the folder is rebuilt from it. Nothing changes except through this module, so the records
cannot drift from the facts:

  - no experiment starts until the baseline is stated in plain words, the run is running, nothing
    is open, no decision is pending, every steer from the user is applied and the budget allows;
  - each experiment says which earlier result it builds on, so the run goes deeper before wider;
  - no result is recorded unless its evidence files exist, a measured value is read back from
    the file that holds it, and the run does not already hold that measurement;
  - hit or miss is judged here against the charter, never by the agent;
  - the run stops by itself when the target is met, when the misses add up or when the budget is spent.

Steering, pausing, resuming and stopping belong to the user; they are reached only through the
/research_depth command, never through this program.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    from science_layer import research_depth_ledger as ledger
    from science_layer import research_depth_report as report
except ImportError:                      # run as a plain script from the source folder
    import research_depth_ledger as ledger
    import research_depth_report as report

COMMANDS = ('status', 'baseline', 'begin', 'finish', 'decide', 'park', 'note', 'block',
            'findings', 'report', 'apply-steer')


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
        raise ValueError(f'usage: research_depth_backend.py {usage}')


FILES = {'baseline': 'baseline', 'begin': 'plan', 'finish': 'result', 'decide': 'decision', 'apply-steer': 'steer'}


def dispatch(command: str, args: list[str]) -> dict[str, Any]:
    """Run one command and return what it produced, as JSON-ready data."""
    if command == 'status':
        _need(args, 1, 'status <run>')
        return ledger.snapshot(ledger.find_run(args[0]))
    if command in {'baseline', 'begin', 'apply-steer'}:
        _need(args, 2, f'{command} <run> <{FILES[command]}.json>')
        return getattr(ledger, command.replace('-', '_'))(args[0], load_object(args[1], FILES[command]))
    if command in {'finish', 'decide'}:
        _need(args, 3, f'{command} <run> <experiment> <{FILES[command]}.json>')
        data = load_object(args[2], FILES[command])
        return getattr(ledger, command)(args[0], args[1], data)
    if command == 'findings':
        _need(args, 2, 'findings <run> <findings.md>')
        return report.save_findings(args[0], args[1])
    if command == 'report':
        _need(args, 1, 'report <run>')
        return report.build_report(args[0])
    if command in {'park', 'note', 'block'}:
        _need(args, 2, f'{command} <run> <text>')
        return getattr(ledger, command)(args[0], ' '.join(args[1:]))
    raise ValueError(f'unknown command {command!r}')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Research-depth runs.',
                                     formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument('command', choices=COMMANDS)
    parser.add_argument('args', nargs='*')
    options = parser.parse_args(argv)
    try:
        result = dispatch(options.command, options.args)
    except (ValueError, OSError) as error:
        print('Research depth: ' + str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
