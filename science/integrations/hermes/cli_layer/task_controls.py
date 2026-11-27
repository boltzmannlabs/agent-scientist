"""SCI running-task choices over native gateway interrupt/detach behavior."""


def show(cli, event):
    from hermes_cli.cli_subagent_monitor import modal_prompt_active
    if (getattr(cli, '_side_surface', False) or not getattr(cli, '_agent_running', False)
            or not getattr(cli, 'agent', None) or event.app.current_buffer.text
            or getattr(cli, '_attached_images', ()) or modal_prompt_active(cli)
            or getattr(cli, '_voice_recording', False) or getattr(cli, '_gateway_command_wait', None)
            or getattr(cli, '_sci_wizard_open', False)):
        return False
    cli._capture_modal_input_snapshot()
    cli._slash_confirm_state = {'_sci_task_exit': True, 'title': 'Task is still running',
        'detail': 'Choose what happens to the current task. Esc keeps it running here.',
        'choices': [('cancel_task', 'Cancel task', 'Stop the current task and stay in SCI'),
                    ('background', 'Run in background', 'Disconnect this terminal; the gateway task continues'),
                    ('exit', 'Exit', 'Stop the current task and exit SCI')], 'selected': 0}
    cli._slash_confirm_deadline = 0
    cli._invalidate()
    return True


def finish(cli, choice):
    cli._slash_confirm_state = None; cli._slash_confirm_deadline = 0
    cli._restore_modal_input_snapshot()
    if choice == 'background':
        cli._sci_save_view()
        if getattr(cli, '_sci_managed', False):
            import os
            from .background_chats import request
            try:
                request('detach', pid=os.getpid(), viewer_id=getattr(cli, '_background_viewer', None))
            except (OSError, RuntimeError, ValueError) as error:
                cli._console_print(f'Could not detach the terminal. {error}')
        else:
            cli._should_exit = True; cli._detach_on_exit = True
            cli._app.exit()
    elif choice in {'cancel_task', 'exit'}:
        if cli.agent and cli._agent_running:
            from agent.interrupt_compat import request_hard_interrupt
            request_hard_interrupt(cli.agent)
        if choice == 'exit':
            cli._should_exit = True; cli._app.exit()
    cli._invalidate()
