"""Reuse normal CLI rendering and modals with a side conversation's own UI state."""

from copy import copy


def create_surface(parent):
    # Configuration is the same, but no mutable conversation, modal, queue or stream
    # state is shared. Avoid the CLI constructor: it opens stores and runs startup.
    ui = copy(parent)
    ui._init_ui_state()
    ui._reset_stream_state()
    ui._side_surface = True
    ui._side_owner = parent
    ui._side_controller = ui._side_view = None
    ui._session_db = ui.agent = None
    ui.conversation_history = []
    ui._connection_state = None
    ui._legacy_science_gate = None
    ui._tool_callbacks_installed = False
    ui._turn_summary_collector = None
    ui._subagent_monitor = ui._subagent_dock_widget = None
    ui._poll_dock = None
    ui._held_status_lines = []
    ui._pending_edit_snapshots = {}
    ui._streamed_text_this_turn = ""
    ui._prompt_start_time = None
    ui._prompt_duration = 0.0
    ui._last_invalidate = None
    ui._interactive_turn = False
    ui._app = parent._app
    return ui

