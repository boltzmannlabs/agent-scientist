"""Run provider setup off-turn with exclusive ownership of the user's terminal."""

import asyncio
from contextvars import copy_context
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def run_setup_with_result(native_main, result_path):
    """Report the saved route only when native setup committed a model selection."""
    from hermes_cli.auth_model_picker import model_choice_save_count
    from hermes_cli.cli_model_switch_mixin import _configured_default_route
    from hermes_cli.config import load_config_readonly
    from hermes_cli.setup import _current_reasoning_effort

    saves_before = model_choice_save_count()
    native_main()
    if model_choice_save_count() == saves_before:
        return
    model, provider = _configured_default_route()
    if model:
        effort = _current_reasoning_effort(load_config_readonly())
        Path(result_path).write_text(json.dumps([model, provider, effort]), encoding="utf-8")


async def _stop_setup(process):
    if process is None or process.returncode is not None:
        return
    try:
        process.terminate()
    except ProcessLookupError:
        pass  # It exited between the returncode check and the signal.
    try:
        await asyncio.wait_for(process.wait(), timeout=3)
    except asyncio.TimeoutError:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        await process.wait()


def open_model_setup(cli):
    from cli import _cprint
    from hermes_constants import get_hermes_home
    from tools.environments.local import served_profile_child_env

    if getattr(cli, "_agent_running", False) or getattr(cli, "_background_tasks", None):
        _cprint("Finish or cancel running work before opening model setup.")
        return
    if getattr(cli, "_login_setup_open", False):
        _cprint("SCI model setup is already open.")
        return
    app = getattr(cli, "_app", None)
    if not sys.stdin.isatty() or (app is not None and not app.is_running):
        _cprint("Model sign-in requires an interactive terminal. Run `sci-prototype model` there.")
        return
    # Snapshot the owning scope BEFORE crossing to the UI loop. Never inherit a
    # launch profile's secrets or chat flags (--resume, --model, --tui).
    owner = get_hermes_home()
    env = served_profile_child_env(target_home=owner, inherit_credentials=True)
    for key in ("HERMES_PROFILE", "HERMES_PROFILE_NAME"):
        env.pop(key, None)
    owner_context = copy_context()
    session_id = getattr(cli, "session_id", None)
    scratch = TemporaryDirectory(prefix="agsci-model-setup-")
    result_path = Path(scratch.name) / "selection.json"
    argv = [sys.executable, "-m", "science_layer.entry", "--sci-login-result", str(result_path), "model"]
    # The normal child sanitizer removes the runtime from PYTHONPATH. Setup is
    # our own runtime child, not a user command; resolve it from the assembly,
    # independent of the user's workspace and without restoring stripped paths.
    runtime = Path(__file__).resolve().parents[1]
    cli._login_setup_open = True
    _cprint("Opening SCI model setup. Selecting a model switches this chat "
            "and saves it as the profile default.")

    def outcome(code):
        if code == 0:
            try:
                model, provider, effort = json.loads(result_path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                _cprint("SCI model setup closed. The chat model is unchanged.")
                return
            except (OSError, ValueError):
                _cprint("SCI model setup closed. Could not read the selected model. Use /model to switch this chat.")
                return
            if (getattr(cli, "session_id", None) != session_id
                    or getattr(cli, "_agent_running", False) or getattr(cli, "_background_tasks", None)):
                _cprint("The model was saved as the profile default. Use /model to switch this chat when idle.")
                return
            from hermes_constants import VALID_REASONING_EFFORTS
            from plugins.boltzmann.host import profile_scope
            command = ["/model", model, "--session"]
            if provider:
                command.extend(("--provider", provider))
            if effort in (*VALID_REASONING_EFFORTS, "none"):
                command.extend(("--reasoning", effort))
            # Setup may have just saved or rotated the profile's credentials.
            with profile_scope(owner):
                cli._handle_model_switch(" ".join(command))
        elif code in (130, -2):
            _cprint("SCI model setup cancelled. Your conversation is unchanged. "
                    "Any settings already saved are retained.")
        else:
            _cprint(f"SCI model setup failed (exit {code}). Your conversation is unchanged. "
                    "Any settings already saved are retained. Run /login to try again.")

    if app is None:
        try:
            outcome(subprocess.run(argv, cwd=runtime, env=env, check=False).returncode)
        except KeyboardInterrupt:
            outcome(130)
        except OSError:
            _cprint("Could not start SCI model setup. Run `sci-prototype model` in your terminal.")
        finally:
            scratch.cleanup()
            cli._login_setup_open = False
        return

    async def run():
        from prompt_toolkit.application import in_terminal
        process = None
        try:
            # The setup child, not prompt_toolkit's composer, owns stdin until
            # it exits. No raw input(), secret capture or model setup in chat.
            async with in_terminal():
                try:
                    process = await asyncio.create_subprocess_exec(*argv, cwd=runtime, env=env)
                    code = await process.wait()
                finally:
                    # Reap the child BEFORE the composer regains terminal input.
                    await _stop_setup(process)
            await asyncio.to_thread(owner_context.run, outcome, code)
        except asyncio.CancelledError:
            _cprint("SCI model setup cancelled. Any settings already saved are retained.")
            raise
        except OSError:
            _cprint("Could not start SCI model setup. Run `sci-prototype model` in your terminal.")
        except Exception as exc:
            _cprint(f"SCI model setup stopped ({type(exc).__name__}). "
                    "Any settings already saved are retained. Run `sci-prototype model` in your terminal.")
        finally:
            scratch.cleanup()
            cli._login_setup_open = False
            cli._invalidate()

    # Slash commands normally arrive on the process-loop worker. Schedule the
    # handoff on the application's loop, never orphan run_in_terminal there.
    try:
        app.loop.call_soon_threadsafe(lambda: app.create_background_task(run()))
    except RuntimeError:
        scratch.cleanup()
        cli._login_setup_open = False
        _cprint('Could not open SCI model setup because the terminal loop is unavailable. '
                'No setup process was started. Run `sci-prototype model` in your terminal.')
