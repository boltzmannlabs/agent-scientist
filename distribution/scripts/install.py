"""Install the independent CLI/web/desktop through the pinned assembly and PM.

No PATH registration, shell changes, live-state import or global launcher is
performed. Journals describe actual completed steps; a failed step stops the
pipeline and leaves its private log for a retry.
"""
from pathlib import Path
import argparse
import collections
import contextlib
import ctypes
import datetime
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT.parent


def plan(runtime, surface, *, test=False):
    scripts = ROOT/'distribution/scripts'
    steps = [('reference', [sys.executable, str(scripts/'bootstrap.py')])]
    # The older pin has no pnpm registration; shared UI tooling uses candidate PM.
    versions = ['candidate', runtime] if runtime != 'candidate' and surface != 'cli' else [runtime]
    for version in dict.fromkeys(versions):
        steps.append(('runtime-'+version, [sys.executable, str(scripts/'build.py'), version]))
    if surface in {'web', 'desktop'}:
        for action in ('install', 'typecheck', 'build'):
            steps.append(('web-'+action, [sys.executable, str(scripts/'ui.py'), action, '--runtime', runtime]))
    if surface == 'desktop':
        for action in ('prepare', 'install', 'check', 'build'):
            steps.append(('desktop-'+action, [sys.executable, str(scripts/'desktop.py'), action, '--runtime', runtime]))
    steps.extend([
        ('verify-source', [sys.executable, str(scripts/'verify.py'), runtime]),
        ('verify-cli', [sys.executable, str(scripts/'launch.py'), '--runtime', runtime, '--help']),
    ])
    if test:
        steps.append(('science-tests', [sys.executable, str(scripts/'test.py'), runtime]))
    return steps


def check_workspace():
    if ROOT.name != 'distribution' or BASE in {Path.home(), Path(BASE.anchor)}:
        raise ValueError('Place this checkout at a dedicated SCI workspace/distribution path. '
                         'Builds, environments and data belong beside that checkout, never directly in your home.')
    if any(path.is_symlink() for path in (ROOT, BASE, *BASE.parents)):
        raise ValueError('Install into an independent workspace without symbolic-link parents.')
    if sys.version_info < (3, 11):
        raise ValueError('Python 3.11 or newer is required to bootstrap the managed runtime.')
    try:
        subprocess.run(['git', '--version'], check=True, stdout=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ValueError('Git is required before installation. Install Git, reopen the terminal, '
                         'and verify git --version. https://git-scm.com/downloads') from error


def save_journal(path, data):
    temporary = path.with_name(path.name+'.tmp')
    with os.fdopen(os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600), 'w') as output:
        json.dump(data, output, indent=2)
        output.write('\n'); output.flush(); os.fsync(output.fileno())
    temporary.replace(path)


_SUMMARY_PREFIX = 'SCI_SUMMARY: '  # a step's one-line result, shown beside its "done" line
_TICK = 1.0  # seconds between status updates while a step runs
_SILENT = object()  # a tick that arrived without output


def _fmt_duration(seconds: float) -> str:
    minutes, seconds = divmod(int(seconds), 60)
    return f'{minutes}m {seconds:02d}s'


def _utf8_console():
    # The installer's own stdout may be a cp1252 pipe (Windows); build output is
    # UTF-8. Reconfigure so printing can never crash the step mid-build.
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, OSError, ValueError):
        pass


def _on_terminal() -> bool:
    """Whether the installer's output goes straight to a terminal. Only there is an
    in-place status line meaningful: a redirected stream would gain a line per tick."""
    try:
        return bool(sys.stdout.isatty())
    except (AttributeError, OSError, ValueError):
        return False


def _paint(text: str) -> None:
    try:
        sys.stdout.write(text)
        sys.stdout.flush()
    except (OSError, ValueError):
        pass  # a console that went away must not fail the installation


@contextlib.contextmanager
def _without_windows_quick_edit():
    """Disable Windows Console QuickEdit Mode while steps run so clicking the window
    cannot pause stdout and hang the installer until Enter is pressed."""
    if os.name != 'nt':
        yield
        return
    restore = None
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)  # STD_INPUT_HANDLE
        mode = ctypes.c_uint32()
        if handle and kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            original = mode.value
            if original & 0x0040:  # ENABLE_QUICK_EDIT_MODE
                updated = (original & ~0x0040) | 0x0080  # ENABLE_EXTENDED_FLAGS
                if kernel32.SetConsoleMode(handle, updated):
                    restore = (kernel32, handle, original)
    except (AttributeError, OSError, ValueError):
        pass
    try:
        yield
    finally:
        if restore is not None:
            kernel32, handle, original = restore
            try:
                kernel32.SetConsoleMode(handle, original)
            except (AttributeError, OSError, ValueError):
                pass


def _follow(process, log, *, name, started, live, echo):
    """Write the process's output to ``log`` and follow it until it ends.

    Returns ``(last lines, line count, summary)``. ``echo`` prints every line as it
    arrives (verbose mode). ``live`` keeps one in-place status line on the terminal;
    it advances on a timer, so a step that stays silent for minutes still shows it
    is running.
    """
    delivered = queue.Queue()

    def read():
        try:
            for line in process.stdout:
                delivered.put(line)
        except OSError:
            pass
        finally:
            delivered.put(None)

    threading.Thread(target=read, daemon=True).start()
    tail = collections.deque(maxlen=40)
    lines = 0
    summary = None
    painted = 0
    width = max(shutil.get_terminal_size((80, 24)).columns - 1, 20)
    next_tick = 0.0
    try:
        while True:
            try:
                line = delivered.get(timeout=_TICK)
            except queue.Empty:
                line = _SILENT
            now = time.monotonic()
            if line is None:
                break
            if line is not _SILENT:
                log.write(line)
                text = line.rstrip('\r\n')
                tail.append(text)
                lines += 1
                if text.startswith(_SUMMARY_PREFIX):
                    summary = text[len(_SUMMARY_PREFIX):].strip()
                elif echo:
                    print(line, end='', flush=True)
            if now >= next_tick:
                next_tick = now + _TICK
                log.flush()  # the log stays complete if the installer is killed
                if live:
                    count = f'{lines:,} line' + ('' if lines == 1 else 's')
                    status = f'  {name}: running {_fmt_duration(now - started)}, {count}'[:width]
                    _paint('\r' + status.ljust(painted))
                    painted = len(status)
    finally:
        if painted:
            _paint('\r' + ' ' * painted + '\r')  # first, so no later message lands on a stale status
        process.wait()
    return list(tail), lines, summary


def _completed(command, process, tail, lines, summary):
    result = subprocess.CompletedProcess(command, process.returncode)
    result.captured_tail = tail
    result.captured_lines = lines
    result.summary = summary
    return result


def _streaming_run(command, *, cwd, stdout, stderr, env):
    """Verbose mode: every line prints to the terminal as it happens and is teed
    into the step's evidence log file."""
    _utf8_console()
    process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=stderr,
                               env=env, encoding='utf-8', errors='replace', bufsize=1)
    tail, lines, summary = _follow(process, stdout, name='', started=time.monotonic(),
                                   live=False, echo=True)
    return _completed(command, process, tail, lines, summary)


def _capture_run(command, *, name, cwd, stdout, stderr, env):
    """Quiet mode (default): all output goes to the step's evidence log file. A
    terminal shows one in-place status line while the step runs; on failure the
    last lines of the step are returned for the console."""
    _utf8_console()
    live = _on_terminal()
    started = time.monotonic()
    process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=stderr,
                               env=env, encoding='utf-8', errors='replace', bufsize=1)
    tail, lines, summary = _follow(process, stdout, name=name, started=started,
                                   live=live, echo=False)
    return _completed(command, process, tail, lines, summary)


def install(steps, evidence, *, run=None, verbose=False):
    _utf8_console()
    evidence = Path(evidence)
    evidence.mkdir(parents=True, exist_ok=True) if os.name == 'nt' else evidence.mkdir(parents=True, mode=0o700)
    journal = evidence/'install.json'
    state = {'status': 'running', 'started_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'workspace': str(BASE), 'steps': [], 'global_installation_changed': False}
    save_journal(journal, state)
    try:
        with _without_windows_quick_edit():
            for name, command in steps:
                entry = {'name': name, 'command': command, 'status': 'running', 'log': str(evidence/(name+'.log'))}
                state['steps'].append(entry); save_journal(journal, state)
                print('Installing Agent Scientist: '+name, flush=True)
                step_started = time.monotonic()
                with Path(entry['log']).open('w',encoding='utf-8',errors='replace') as log:
                    if run is not None:
                        result = run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                     env=dict(os.environ,PYTHONUTF8='1',PYTHONIOENCODING='utf-8',PYTHONUNBUFFERED='1'))
                    elif verbose:
                        result = _streaming_run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                                env=dict(os.environ,PYTHONUTF8='1',PYTHONIOENCODING='utf-8',PYTHONUNBUFFERED='1'))
                    else:
                        result = _capture_run(command, name=name, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                              env=dict(os.environ,PYTHONUTF8='1',PYTHONIOENCODING='utf-8',PYTHONUNBUFFERED='1'))
                entry['returncode'] = result.returncode
                entry['status'] = 'passed' if result.returncode == 0 else 'failed'
                save_journal(journal, state)
                duration = _fmt_duration(time.monotonic() - step_started)
                if result.returncode:
                    print(f'✗ {name} failed after {duration}', flush=True)
                    tail = getattr(result, 'captured_tail', None)
                    if tail:
                        print(f'--- last {min(len(tail), 30)} lines of {entry["log"]} ---', flush=True)
                        for line in tail[-30:]:
                            print('  '+line, flush=True)
                    else:
                        print(f'--- the step printed nothing; its log is {entry["log"]} ---', flush=True)
                    raise RuntimeError(name+' failed. See '+entry['log']+'. Completed steps are preserved; no sign-in or scientific job was attempted.')
                summary = getattr(result, 'summary', None)
                print(f'✓ {name} done ({duration})' + (f' · {summary}' if summary else ''), flush=True)
        state['status'] = 'installed'
        return journal
    except BaseException as error:
        state.update(status='interrupted' if isinstance(error, (KeyboardInterrupt, SystemExit)) else 'failed', error=str(error))
        if state['steps'] and state['steps'][-1]['status'] == 'running':
            state['steps'][-1]['status'] = state['status']
        raise
    finally:
        state['finished_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        save_journal(journal, state)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', choices=['baseline', 'candidate'])
    parser.add_argument('--surface', choices=['cli', 'web', 'desktop'], default='web',
                        help='web includes CLI; desktop includes CLI and web (default: web)')
    parser.add_argument('--test', action='store_true', help='also run the controlled scientific compatibility suite')
    parser.add_argument('--plan', action='store_true', help='print installation steps without executing or creating files')
    parser.add_argument('--verbose', action='store_true', help='stream every step line to the console instead of the quiet one-line-per-step view')
    args = parser.parse_args(argv)
    runtime = args.runtime or json.loads((ROOT/'distribution/upstream.lock.yaml').read_text())['selected']
    steps = plan(runtime, args.surface, test=args.test)
    if args.plan:
        print(json.dumps({'workspace': str(BASE), 'runtime': runtime, 'surface': args.surface,
                          'steps': [{'name': name, 'command': command} for name, command in steps]}, indent=2))
        return 0
    try:
        check_workspace()
        journal = install(steps, BASE/'evidence/installation'/uuid.uuid4().hex[:12], verbose=args.verbose)
    except (ValueError, OSError, RuntimeError) as error:
        print('Installation stopped: '+str(error), file=sys.stderr)
        return 1
    print('Agent Scientist '+args.surface+' installed in '+str(BASE)+'.')
    print('Installation record: '+str(journal))
    print('Launch with the local bin/sci-prototype command (.cmd on Windows). No global sci command or live home was changed.')
    if args.surface == 'desktop':
        print('Desktop build is installed. Normal launch still requires the operating system\'s Electron sandbox and native platform acceptance; see docs/DESKTOP.md.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
