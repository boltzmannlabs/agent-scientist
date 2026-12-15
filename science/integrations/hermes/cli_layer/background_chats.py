"""Profile-scoped client for persistent classic-CLI conversations."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import sys
import subprocess
import time

import psutil

from plugins.boltzmann.host import get_home

FRAME_LIMIT = 128 * 1024
_REPLY_TIMEOUTS = {"status": 30, "start": 60}
# The wait for a starting service (see _await_start).
_START_NOTICE_AFTER = 15  # seconds before the first "still starting" notice
_START_NOTICE_EVERY = 30  # seconds between notices
_START_POLL = 0.2
_START_STALLED_AFTER = 180  # seconds without CPU or I/O work before a start counts as hung
_START_BUDGET = 15 * 60  # seconds any single start may take
_STOP_GRACE = 5  # seconds between asking the startup process to stop and killing it


class BackgroundServiceTimeout(RuntimeError):
    """A local background control operation exceeded its reply deadline."""


class BackgroundTerminalUnavailable(RuntimeError):
    """Background PTY/ConPTY creation failed before any chat worker could start."""


# Display capabilities belong to the attaching terminal, not the daemon's
# original launcher (which may be a monochrome automation process).
TERMINAL_ENV_KEYS = frozenset({
    "TERM", "COLORTERM", "NO_COLOR", "FORCE_COLOR", "CLICOLOR", "CLICOLOR_FORCE",
    "TERM_PROGRAM", "TERM_PROGRAM_VERSION", "COLORFGBG", "VTE_VERSION",
    "WT_SESSION", "KITTY_WINDOW_ID", "KONSOLE_VERSION",
})


def terminal_environment():
    return {key: os.environ[key] for key in TERMINAL_ENV_KEYS if key in os.environ}


def locations(home=None):
    home = Path(home or get_home()).resolve()
    from . import views
    views.validate_home(home)
    root = home / "runtime" / "sci-terminal-viewers"
    if root.is_symlink() or root.parent.is_symlink():
        raise ValueError("The terminal viewer directory cannot use symbolic links.")
    digest = hashlib.sha256(str(home).encode()).hexdigest()[:24]
    endpoint = None
    if os.name == "posix":
        name = f"sci-chat-{os.getuid()}-{digest}.sock"  # windows-footgun: ok — POSIX transport
        # Scratch retention must never own a persistent service's control socket.
        endpoint = root / "control.sock"
        if len(os.fsencode(endpoint)) > 100:
            # no-tmp: ok — AF_UNIX needs a short fallback independent of SCI_HOME/TMPDIR.
            endpoint = Path("/tmp") / name
    return home, root, endpoint


def read_server(home=None):
    _, root, _ = locations(home)
    try:
        record = json.loads((root / "server.json").read_text(encoding="utf-8-sig"))
        process = psutil.Process(record["pid"])
        if abs(process.create_time() - record["started"]) > 0.01 or process.status() == psutil.STATUS_ZOMBIE:
            return None
        return record
    except (FileNotFoundError, psutil.NoSuchProcess, psutil.AccessDenied,
            json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


def _connection_endpoints(home, record, endpoint):
    if os.name == "nt":
        address = record.get("endpoint")
        if (not isinstance(address, list) or len(address) != 2 or address[0] != "127.0.0.1"
                or type(address[1]) is not int or not 0 < address[1] < 65536):
            raise RuntimeError("Invalid Windows background service endpoint; refusing to send credentials.")
        return [tuple(address)]
    if record.get("endpoint") == str(endpoint):
        return [str(endpoint)]
    raise RuntimeError("The background terminal endpoint does not match this profile.")


def connect(home=None):
    home, _, endpoint = locations(home)
    record = read_server(home)
    if not record or (endpoint is None and os.name != "nt"):
        raise RuntimeError("No background chat service is running in this profile.")
    endpoints = _connection_endpoints(home, record, endpoint)
    for endpoint in endpoints:
        sock = socket.socket(socket.AF_INET if os.name == "nt" else socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(5)
        try:
            sock.connect(endpoint)
            send(sock, {"token": record["token"], "home": str(home)})
            return sock
        except (FileNotFoundError, ConnectionRefusedError):
            sock.close()
        except TimeoutError as error:
            sock.close()
            raise BackgroundServiceTimeout("Opening the background chat service connection timed out.") from error
        except BaseException:
            sock.close()
            raise
    raise RuntimeError(
        f"Background chat service PID {record['pid']} is alive, but its socket is missing or refusing connections. "
        f"Profile: {home}. Checked: {', '.join(map(str, endpoints))}. "
        "No replacement was started; existing work may still be running. "
        "Recover the existing service before resuming its chats. "
        "Use `sci --no-daemon` for a separate foreground chat."
    )


def send(sock, data):
    payload = json.dumps(data, separators=(",", ":")).encode() + b"\n"
    if len(payload) > FRAME_LIMIT:
        raise ValueError("Background control message is too large.")
    sock.sendall(payload)


def request(action, *, home=None, **params):
    _, root, _ = locations(home)
    timeout = _REPLY_TIMEOUTS.get(action, 10)
    with connect(home) as sock:
        sock.settimeout(timeout)
        try:
            send(sock, {"action": action, **params})
            with sock.makefile("rb") as stream:
                line = stream.readline(FRAME_LIMIT + 1)
        except TimeoutError as error:
            message = f"The background chat service did not confirm '{action}' within {timeout} seconds."
            if action == "start":
                message += " The chat may have started. Check saved conversations before retrying."
            raise BackgroundServiceTimeout(message) from error
        if not line:
            raise RuntimeError(
                f"Background service disconnected before replying to '{action}'. See {root / 'service.log'}."
            )
        if len(line) > FRAME_LIMIT:
            raise RuntimeError(f"Background service returned an oversized response to '{action}'.")
        result = json.loads(line)
        if result.get("error"):
            if result.get("pty_unavailable"):
                raise BackgroundTerminalUnavailable(result["error"])
            raise RuntimeError(result["error"])
        return result


def _server_uses_older_release(record):
    release = Path(__file__).resolve().parents[3]
    has_release_marker = any((release / name).is_file() for name in ('.sci-release.json', '.agsci-release.json'))
    if (not has_release_marker
            and os.environ.get('AGSCI_LINKED_CHECKOUT') != str(release / 'distribution')):
        return False
    try:
        process = psutil.Process(record['pid'])
        if generation := os.environ.get('AGSCI_RUNTIME_GENERATION'):
            return process.environ().get('AGSCI_RUNTIME_GENERATION') != generation
        command = process.cmdline()
    except psutil.NoSuchProcess:
        return False
    except psutil.AccessDenied:
        return True
    # The daemon always spawns workers with its own interpreter and import paths.
    return not command or Path(command[0]).parent != Path(sys.executable).parent


def _work_done(pid):
    """What the starting process has done so far: CPU time, bytes read, bytes written.
    None once it is gone."""
    try:
        process = psutil.Process(pid)
        times = process.cpu_times()
        counters = process.io_counters()
    except (psutil.Error, OSError):
        return None
    return times.user + times.system, counters.read_bytes, counters.write_bytes


def _stop(child):
    child.terminate()
    try:
        child.wait(timeout=_STOP_GRACE)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()


def _await_start(child, home, root):
    """Wait for a starting service to answer.

    The wait follows the process rather than a fixed clock. The first start after a reboot
    reads the whole runtime from a cold disk, which can take minutes; a fixed deadline used to
    kill that healthy start and report a failure on every attempt until the cache happened to
    warm. The wait ends when the service answers, when the process exits, when the process
    stops doing work, or at the overall budget. The startup process is stopped only then.
    """
    started = time.monotonic()
    last_progress = started
    next_notice = started + _START_NOTICE_AFTER
    done = _work_done(child.pid)
    while True:
        if child.poll() is not None:
            raise RuntimeError(f"Background service failed to start. See {root / 'service.log'}.")
        if read_server(home):
            try:
                request("status", home=home)
            except BackgroundServiceTimeout:
                raise
            except (OSError, RuntimeError):
                pass
            else:
                return True
        now = time.monotonic()
        fresh = _work_done(child.pid)
        if fresh is not None and fresh != done:
            done, last_progress = fresh, now
        stalled = now - last_progress >= _START_STALLED_AFTER
        if stalled or now - started >= _START_BUDGET:
            _stop(child)
            waited = (f"no progress for {int(now - last_progress)} seconds" if stalled
                      else f"{int(now - started)} seconds elapsed")
            raise RuntimeError(f"Background service startup gave up after {waited}; its startup "
                               f"process was stopped. See {root / 'service.log'}.")
        if now >= next_notice:
            print(f"Still starting the background chat service ({int(now - started)} s). The first start "
                  "after a reboot can take a few minutes while the disk cache is cold.", flush=True)
            next_notice = now + _START_NOTICE_EVERY
        time.sleep(_START_POLL)


def ensure_server(home=None):
    from hermes_cli.active_sessions import _FileLock
    home, root, _ = locations(home)
    if os.name == "nt":
        from hermes_cli.windows_ssh_runtime import _ensure_directory
        _ensure_directory(root)
    else:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(root, 0o700)
    with _FileLock(root / "start.lock"):
        if record := read_server(home):
            if _server_uses_older_release(record):
                return False
            request("status", home=home)  # A live but unreachable service must not be duplicated.
            return True
        env = {**os.environ, "HERMES_HOME": str(home)}
        log_fd = os.open(root / "service.log", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(log_fd, "ab") as log:
            repo = Path(__file__).resolve().parents[1]
            command = [sys.executable, "-m", "science_layer.background_chat_service", str(home)]
            options = {"start_new_session": True}
            if os.name == "nt":
                from hermes_cli._subprocess_compat import windows_detach_flags, windows_detach_flags_without_breakaway
                options = {"creationflags": windows_detach_flags()}
            try:
                child = subprocess.Popen(command, cwd=repo, env=env, stdin=subprocess.DEVNULL,
                                         stdout=log, stderr=log, close_fds=True, **options)
            except PermissionError:
                if os.name != "nt":
                    raise
                child = subprocess.Popen(command, cwd=repo, env=env, stdin=subprocess.DEVNULL,
                                         stdout=log, stderr=log, close_fds=True,
                                         creationflags=windows_detach_flags_without_breakaway())
        return _await_start(child, home, root)


def find_view_worker(session_id, home=None):
    if not read_server(home):
        return None
    for item in request("status", home=home)["chats"]:
        if item["alive"] and session_id in (item["session_id"], *item["view_sessions"]):
            return item
    return None


def publish_cli_state(cli):
    if not getattr(cli, "_sci_managed", False):
        return
    now = time.monotonic()
    if now - getattr(cli, "_background_publish_at", 0) < 1:
        return
    cli._background_publish_at = now
    from hermes_cli.cli_subagent_monitor import modal_prompt_active

    app = cli._app
    from .side_session import busy
    views = [cli.session_id]
    state = "waiting for input" if modal_prompt_active(cli) else "idle"
    if state == "idle" and (cli._agent_running or cli._command_running or busy(cli)):
        state = "running"
    try:
        reply = request("worker", pid=os.getpid(), session_id=cli.session_id, state=state,
                        view_sessions=views, view_ack=getattr(cli, "_background_view_ack", None))
    except (OSError, ValueError, RuntimeError, psutil.Error):
        return
    cli._background_terminal_activity = reply.get("terminal_activity")
    cli._background_viewer = reply.get("viewer_id")
    if reply.get("stop_requested"):
        def stop():
            if app.is_running:
                cli._tui_signal_handler(signal.SIGTERM, None)
        if app.is_running:
            app.loop.call_soon_threadsafe(stop)
    if selection := reply.get("select_view"):
        _select_view(cli, selection)


def _select_view(cli, selection):
    identifier = selection["id"]
    if identifier == getattr(cli, "_background_selection", None) or not cli._app.is_running:
        return
    cli._background_selection = identifier

    def select():
        target, side = selection["session_id"], cli._side_controller
        selected = target == cli.session_id and time.monotonic() < selection["expires"]
        if selected and side and side.active:
            side.view.select(False)
        cli._background_view_ack = {"id": identifier, "selected": selected}

    cli._app.loop.call_soon_threadsafe(select)
