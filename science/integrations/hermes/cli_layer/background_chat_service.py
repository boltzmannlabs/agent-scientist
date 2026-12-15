"""Local service holding existing PtySession workers across terminal disconnects.

No model requests, prompts, or scientific submissions are retried here. The
classic CLI remains the only conversation writer and owns its normal lease.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import os
from pathlib import Path
import secrets
import signal
import stat
import sys
import time
import uuid

import psutil

from .background_chats import FRAME_LIMIT, TERMINAL_ENV_KEYS, locations
from hermes_cli.pty_session import PtySession
if os.name == "nt":
    from hermes_cli.win_pty_bridge import WinPtyBridge as PtyBridge, PtyUnavailableError
else:
    from hermes_cli.pty_bridge import PtyBridge, PtyUnavailableError
from utils import atomic_json_write

logger = logging.getLogger(__name__)


class Peer:
    def __init__(self, writer):
        self.writer = writer
        self.id = uuid.uuid4().hex
        self.lock = asyncio.Lock()
        self.terminal_activity = None

    async def _send(self, payload):
        self.writer.write(json.dumps(payload, separators=(",", ":")).encode() + b"\n")
        await asyncio.wait_for(self.writer.drain(), 2)

    async def send(self, payload):
        async with self.lock:
            await self._send(payload)

    async def send_bytes(self, data):
        # Bound frames without interleaving live output into a buffered replay.
        async with self.lock:
            for offset in range(0, max(1, len(data)), 32768):
                await self._send({"output": base64.b64encode(data[offset:offset + 32768]).decode()})

    async def send_text(self, text):
        await self.send(json.loads(text))

    async def close(self, code=0, reason=None, *, suspend=False):
        event = {"closed": code}
        if suspend:
            event["suspend"] = True
        with contextlib.suppress(OSError, asyncio.TimeoutError):
            await self.send(event)
        self.writer.close()


class ChatService:
    def __init__(self, home, *, worker_factory=None):
        self.home, self.root, self.endpoint = locations(home)
        self.token = secrets.token_urlsafe(32)
        self.chats = {}
        self.start_lock = asyncio.Lock()
        self.stopping = asyncio.Event()
        self.worker_factory = worker_factory or self._spawn
        self._saved_snapshot = None
        self._pending_snapshot = None
        self._snapshot_writer = None
    def _spawn(self, session_id, cwd, cols, rows, terminal_env=None):
        env = {**os.environ, "HERMES_HOME": str(self.home)}
        if terminal_env is not None:
            for name in TERMINAL_ENV_KEYS:
                env.pop(name, None)
            env.update(terminal_env)
        command = [sys.executable, "-m", "science_layer.entry", "--sci-background-worker",
                   "--sci-transition-id", uuid.uuid4().hex, "--cli"]
        if session_id:
            command.extend(["--resume", session_id])
        return PtyBridge.spawn(command, cwd=cwd, env=env, cols=cols, rows=rows)

    def _lookup(self, key=None, pid=None):
        matches = [chat for chat in self.chats.values()
                   if (key is not None and key in (chat["id"], chat["session_id"]))
                   or (pid is not None and self._worker_pid_matches(chat, pid))]
        if matches:
            return next((chat for chat in matches if chat["pty"].alive), matches[-1])
        raise ValueError("No matching background chat in this profile.")

    def _worker_pid_matches(self, chat, pid):
        launcher = chat["process"]
        runtime = chat.get("runtime_process", launcher)
        if pid == runtime.pid:
            return runtime.is_running()
        if os.name != "nt" or "runtime_process" in chat:
            return False
        # A Windows venv redirector remains alive while the real interpreter
        # runs. Accept only its descendant with the identical launch command,
        # never an arbitrary child tool or a process from another profile.
        try:
            candidate = psutil.Process(pid)
            if launcher in candidate.parents() and candidate.cmdline() == launcher.cmdline():
                chat["runtime_process"] = candidate
                return True
        except psutil.NoSuchProcess:
            return False
        return False

    def snapshot(self):
        result = []
        for c in self.chats.values():
            alive = c["pty"].alive and c["pty"].bridge.is_alive()
            state = c["state"] if alive else "stopped"
            if alive and state not in ("starting", "stopping") and time.monotonic() - c["reported"] > 10:
                state = "worker alive; execution status unavailable"
            result.append({"id": c["id"], "session_id": c["session_id"], "pid": c.get("runtime_process", c["process"]).pid,
                           "alive": alive, "state": state, "attached": c["pty"].attached,
                           "viewer_id": c["pty"]._ws.id if c["pty"]._ws else None,
                           "view_sessions": c.get("view_sessions", [])})
        return {"chats": result, "profile_home": str(self.home), "pid": os.getpid()}

    def persist(self):
        self._pending_snapshot = self.snapshot()
        if self._snapshot_writer is None or self._snapshot_writer.done():
            if self._pending_snapshot != self._saved_snapshot:
                self._snapshot_writer = asyncio.create_task(self._write_snapshots())

    async def _write_snapshots(self):
        # Only diagnostics read chats.json. Control replies use live state and
        # must stay responsive while a slow disk flushes the latest snapshot.
        while (snapshot := self._pending_snapshot) is not None:
            self._pending_snapshot = None
            if snapshot == self._saved_snapshot:
                continue
            try:
                await asyncio.to_thread(atomic_json_write, self.root / "chats.json", snapshot, mode=0o600)
            except OSError:
                logger.exception("Could not update background chat status for %s", self.home)
            else:
                self._saved_snapshot = snapshot

    async def start(self, params):
        session_id = params.get("session_id") or None
        cwd = str(self.home / "workspace")
        if not Path(cwd).is_dir():
            raise ValueError("The workspace directory does not exist.")
        async with self.start_lock:
            for item in self.snapshot()["chats"]:
                if session_id and session_id in (item["id"], item["session_id"]) and item["alive"]:
                    return {"id": item["id"], "existing": True}
            if session_id:
                from hermes_cli.active_sessions import active_session_registry_snapshot
                if any(e.get("session_id") == session_id for e in active_session_registry_snapshot(self.home, strict=True)):
                    raise ValueError("This conversation still has a writer. Close it before moving it to background mode.")
                from hermes_state import SessionDB
                with SessionDB(self.home / "state.db", read_only=True) as db:
                    if not db.get_session(session_id):
                        raise ValueError("Conversation not found in this profile.")
            key = uuid.uuid4().hex
            options = {}
            if "terminal_env" in params:
                terminal_env = params["terminal_env"]
                if (not isinstance(terminal_env, dict)
                        or not terminal_env.keys() <= TERMINAL_ENV_KEYS
                        or any(not isinstance(value, str) or len(value) > 512 or "\x00" in value
                               for value in terminal_env.values())):
                    raise ValueError("Invalid terminal display environment.")
                options["terminal_env"] = terminal_env
            try:
                bridge = await asyncio.to_thread(self.worker_factory, session_id, cwd,
                                                int(params.get("cols", 80)), int(params.get("rows", 24)), **options)
            except (ValueError, PtyUnavailableError):
                raise
            except Exception as exc:
                logger.exception("Could not spawn background CLI worker for %s", self.home)
                raise PtyUnavailableError(
                    f"Could not start background terminal ({type(exc).__name__}: {exc})"
                ) from exc
            try:
                process = psutil.Process(bridge.pid)
            except psutil.Error:
                await asyncio.to_thread(bridge.close)
                raise ValueError("Background CLI exited before startup completed; no live worker was registered.") from None
            pty = PtySession(key, bridge, buffer_cap=2 * 1024 * 1024, read_timeout=0.1)
            self.chats[key] = {"id": key, "session_id": session_id, "pty": pty,
                               "process": process, "state": "starting",
                               "reported": time.monotonic(), "attach_lock": asyncio.Lock(),
                               "terminal_activity_capable": True}
            await pty.start()
            self.persist()
            return {"id": key, "existing": False}

    async def close_worker(self, chat):
        peer = chat["pty"]._ws
        if peer:
            await peer.close(4410)
        await chat["pty"].close()

    async def stop(self, chat, *, force=False):
        chat["state"] = "stopping"
        self.persist()
        process = chat["process"]
        try:
            if force:
                if os.name == "nt":
                    from hermes_cli.process_identity import _kill_process_tree_windows
                    await asyncio.to_thread(_kill_process_tree_windows, process)
                else:
                    process.kill()
            elif os.name == "nt":
                chat["stop_requested"] = True  # Worker heartbeat requests ordinary CLI cleanup.
            else:
                process.send_signal(signal.SIGTERM)
            if os.name == "posix" and process.status() == psutil.STATUS_STOPPED:
                process.send_signal(signal.SIGCONT)
            await asyncio.to_thread(process.wait, timeout=5)
        except psutil.NoSuchProcess:
            pass
        except psutil.TimeoutExpired:
            return {"state": "stopping", "message": "Stop requested; worker has not exited. Check status before resuming."}
        await self.close_worker(chat)
        self.persist()
        return {"state": "stopped", "message": "Local chat stopped. Already submitted remote jobs may continue."}

    async def control(self, params):
        handlers = {"status": self.status, "start": self.start, "worker": self.worker,
                    "detach": self.detach, "navigate": self.navigate, "stop": self.stop_request, "shutdown": self.shutdown}
        handler = handlers.get(params.get("action"))
        if handler is None:
            raise ValueError("Unknown background control action.")
        return await handler(params)

    async def status(self, params):
        return self.snapshot()

    async def worker(self, params):
        # Startup reports may arrive before the spawning thread returns.
        async with self.start_lock:
            try:
                chat = self._lookup(pid=params.get("pid"))
            except ValueError:
                return {"managed": False}
        state = params.get("state")
        if state not in ("idle", "running", "waiting for input"):
            raise ValueError("Invalid worker state.")
        chat.update(session_id=params.get("session_id"), reported=time.monotonic())
        if chat["state"] != "stopping":
            chat["state"] = state
        views = params.get("view_sessions", [])
        if not isinstance(views, list) or len(views) > 2 or any(not isinstance(v, str) or len(v) > 256 for v in views):
            raise ValueError("Invalid conversation views.")
        chat["view_sessions"] = views
        reply = {"managed": True, "stop_requested": chat.get("stop_requested", False)}
        if chat.get("terminal_activity_capable"):
            peer = chat["pty"]._ws
            reply["terminal_activity"] = peer.terminal_activity if peer else None
            reply["viewer_id"] = peer.id if peer else None
        selection = chat.get("view_selection")
        if selection:
            ack = params.get("view_ack") or {}
            if ack.get("id") == selection["request"]["id"] and not selection["ready"].done():
                selection["ready"].set_result(ack.get("selected") is True)
            reply["select_view"] = selection["request"]
        return reply

    async def select_view(self, chat, session_id):
        selection = {"request": {"id": uuid.uuid4().hex, "session_id": session_id,
                                  "expires": time.monotonic() + 8},
                     "ready": asyncio.get_running_loop().create_future()}
        chat["view_selection"] = selection
        try:
            selected = await asyncio.wait_for(selection["ready"], 8)
            if not selected or session_id not in chat.get("view_sessions", []):
                raise ValueError("That view closed before attachment. Retry resume to open its saved history.")
        except asyncio.TimeoutError:
            raise ValueError("The owning CLI did not acknowledge the view change. No second writer was opened; retry when its interface is ready.") from None
        finally:
            chat.pop("view_selection", None)

    async def detach(self, params):
        chat = self._lookup(params.get("id"), params.get("pid"))
        async with chat["attach_lock"]:
            peer = chat["pty"]._ws
            if peer and peer.id != params.get("viewer_id"):
                raise ValueError("The terminal viewer changed. Retry from the connected terminal.")
            if peer:
                chat["pty"].detach(peer)
                await peer.close(0, suspend=params.get("suspend") is True)
        self.persist()
        return {"state": "detached", "id": chat["id"]}

    async def navigate(self, params):
        chat = self._lookup(pid=params.get("pid"))
        async with chat["attach_lock"]:
            peer = chat["pty"]._ws
            if not peer or peer.id != params.get("viewer_id"):
                raise ValueError("The terminal viewer changed before navigation. Reopen the command.")
            transition = params.get("transition")
            if not isinstance(transition, dict):
                raise ValueError("Invalid viewer navigation.")
            await peer.send({"relaunch": transition})
            chat["pty"].detach(peer)
            await peer.close()
        return {"state": "detached"}

    async def stop_request(self, params):
        return await self.stop(self._lookup(params.get("id")), force=params.get("force") is True)

    async def shutdown(self, params):
        if any(c["alive"] for c in self.snapshot()["chats"]):
            raise ValueError("Stop the profile's background chats before stopping its service.")
        self.stopping.set()
        return {"state": "stopped"}

    async def handle(self, reader, writer):
        peer, chat = Peer(writer), None
        try:
            auth = json.loads(await asyncio.wait_for(reader.readline(), 5))
            if not isinstance(auth, dict):
                raise ValueError("Expected an authentication object.")
            if auth.get("home") != str(self.home) or not secrets.compare_digest(str(auth.get("token", "")), self.token):
                raise ValueError("Background service authentication failed.")
            params = json.loads(await asyncio.wait_for(reader.readline(), 5))
            if not isinstance(params, dict):
                raise ValueError("Expected a control object.")
            if params.get("action") != "attach":
                await peer.send(await self.control(params))
                return
            activity_capable = "terminal_program" in params
            if activity_capable:
                program = params["terminal_program"]
                if (not isinstance(program, str) or len(program) > 128
                        or any(ord(char) < 32 or ord(char) == 127 for char in program)):
                    raise ValueError("Invalid terminal program for activity display.")
                peer.terminal_activity = {"id": uuid.uuid4().hex, "program": program}
            chat = self._lookup(params.get("id"))
            if not chat["pty"].alive or not chat["pty"].bridge.is_alive():
                raise ValueError("This worker stopped. Resume its saved session; no work was restarted.")
            async with chat["attach_lock"]:
                previous = chat["pty"]._ws
                if previous and params.get("expected_viewer") != previous.id:
                    raise ValueError("The owning terminal changed. Review the move again.")
                destination = params.get("view_session")
                if destination and destination not in (chat["session_id"], *chat.get("view_sessions", [])):
                    raise ValueError("That view is no longer open in this runtime.")
                if previous:
                    chat["pty"].detach(previous)
                    await previous.close(4409)
                if destination:
                    await self.select_view(chat, destination)
                chat["pty"].bridge.resize(int(params.get("cols", 80)), int(params.get("rows", 24)))
                chat["terminal_activity_capable"] = activity_capable
                if not await chat["pty"].attach(peer, initial_text=lambda truncated: json.dumps({
                    "attached": chat["id"], "truncated": truncated, "terminal_activity": activity_capable,
                })):
                    return
            self.persist()
            while line := await reader.readline():
                msg = json.loads(line)
                if not isinstance(msg, dict):
                    raise ValueError("Expected an input object.")
                # PtySession owns the generation fence: superseded peers cannot type.
                if chat["pty"]._ws is not peer:
                    break
                if msg.get("action") == "detach":
                    break
                if msg.get("action") == "resize":
                    chat["pty"].resize(peer, cols=int(msg["cols"]), rows=int(msg["rows"]))
                elif msg.get("action") == "input":
                    # Supply the native per-viewer write fence at the PTY sink.
                    if not await chat["pty"].write(peer, base64.b64decode(msg["data"], validate=True),
                                                   fence=lambda write: write()):
                        break
        except PtyUnavailableError as exc:
            with contextlib.suppress(OSError, asyncio.TimeoutError):
                await peer.send({"error": str(exc), "pty_unavailable": True})
        except (ValueError, TypeError, KeyError, OSError, asyncio.TimeoutError) as exc:
            with contextlib.suppress(OSError, asyncio.TimeoutError):
                await peer.send({"error": str(exc)})
        except Exception as exc:
            logger.exception("Unhandled error in background chat service handler")
            message = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
            with contextlib.suppress(OSError, asyncio.TimeoutError):
                await peer.send({"error": message})
        finally:
            if chat:
                chat["pty"].detach(peer)
                self.persist()
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()

    async def reap(self):
        while not self.stopping.is_set():
            await asyncio.sleep(2)
            for chat in list(self.chats.values()):
                if chat["pty"].alive and not chat["pty"].bridge.is_alive():
                    await self.close_worker(chat)
                    chat["state"] = "stopped"
            stopped = [key for key, chat in self.chats.items() if not chat["pty"].alive]
            for key in stopped[:-32]:
                self.chats.pop(key)
            self.persist()

    async def run(self):
        if os.name == "nt":
            from hermes_cli.windows_ssh_runtime import _ensure_directory
            _ensure_directory(self.root)
            server = await asyncio.start_server(self.handle, host="127.0.0.1", port=0, limit=FRAME_LIMIT)
            endpoint = list(server.sockets[0].getsockname())
        else:
            self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.chmod(self.root, 0o700)
            server = await self._listen_unix()
            endpoint = str(self.endpoint)
        record = {"pid": os.getpid(), "started": psutil.Process().create_time(),
                  "token": self.token, "endpoint": endpoint}
        if os.name == "nt":
            from hermes_cli.windows_ssh_runtime import write_private_file
            temporary = self.root / (uuid.uuid4().hex + ".json")
            try:
                write_private_file(temporary, json.dumps(record).encode())
                from utils import atomic_replace
                atomic_replace(temporary, self.root / "server.json")
            finally:
                temporary.unlink(missing_ok=True)
        else:
            atomic_json_write(self.root / "server.json", record, mode=0o600)
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            if os.name == "posix":
                loop.add_signal_handler(sig, self.stopping.set)  # windows-footgun: ok — guarded by os.name == 'posix'
            else:
                signal.signal(sig, lambda *_: loop.call_soon_threadsafe(self.stopping.set))
        reaper = asyncio.create_task(self.reap())
        try:
            async with server:
                await self.stopping.wait()
        finally:
            reaper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await reaper
            for chat in self.chats.values():
                await self.stop(chat)
                if chat["pty"].bridge.is_alive():
                    await self.close_worker(chat)
            self.persist()
            if self._snapshot_writer is not None:
                await self._snapshot_writer
            (self.root / "server.json").unlink(missing_ok=True)
            if os.name == "posix":
                self.endpoint.unlink(missing_ok=True)

    async def _listen_unix(self):
        if self.endpoint.exists():
            info = self.endpoint.lstat()
            if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():  # windows-footgun: ok — POSIX listener only
                raise ValueError("Unsafe existing background socket; refusing to replace it.")
            self.endpoint.unlink()
        server = await asyncio.start_unix_server(self.handle, path=str(self.endpoint), limit=FRAME_LIMIT)
        os.chmod(self.endpoint, 0o600)
        return server


def main():
    from hermes_cli.active_sessions import _FileLock
    home, root, _ = locations(sys.argv[1])
    with _FileLock(root / "server.lock"):
        asyncio.run(ChatService(home).run())


if __name__ == "__main__":
    main()
