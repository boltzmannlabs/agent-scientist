"""Off-loop status and controls while the native command worker waits on a turn."""
from types import SimpleNamespace

from agent.memory_provider import spawn_context_thread
from .specialist_commands import dispatch
from .specialist_editor_state import SpecialistUI


def dispatch_busy(cli, command):
    if getattr(cli, '_sci_specialist_control_pending', False):
        cli._console_print('A subagent inspection/control is still pending. Retry when it finishes.')
        return
    # Keep the owning conversation and RPC authority captured at Enter. A model
    # finishing or the viewer navigating later must not move the control target.
    owner = SimpleNamespace(_app=cli._app, _agent_running=True,
        session_id=cli.session_id, _session_db=cli._session_db)
    cli._sci_specialist_control_pending = True

    def run():
        try:
            # This is always a snapshot, even if the foreground finishes before
            # the roster returns. Only the native idle worker may open a modal.
            dispatch(owner, command, ui=SpecialistUI(owner), allow_browse=False)
        finally:
            cli._sci_specialist_control_pending = False
            cli._app.invalidate()

    spawn_context_thread(run, name='sci-specialist-control').start()
