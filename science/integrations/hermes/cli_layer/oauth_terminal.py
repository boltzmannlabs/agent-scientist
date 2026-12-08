"""Hand MCP OAuth paste input to the interactive terminal's event loop."""

import asyncio
from concurrent.futures import Future
from contextlib import closing, nullcontext


def oauth_terminal(cli):
    parent = getattr(cli, "_app", None)
    if not getattr(parent, "is_running", False):
        return nullcontext()
    from tools.mcp_oauth import use_oauth_terminal_paste

    return use_oauth_terminal_paste(lambda: read_redirect(parent))


async def read_redirect(parent):
    from prompt_toolkit import PromptSession
    from prompt_toolkit.application import in_terminal, set_app
    from prompt_toolkit.history import DummyHistory
    from prompt_toolkit.input import create_input

    loop = parent.loop
    if loop is None or not parent.is_running:
        return None
    finished = Future()
    closed = False
    prompt = None

    async def run():
        nonlocal prompt
        try:
            if closed:
                return
            with set_app(parent):
                async with in_terminal():
                    if closed:
                        return
                    # An independent parser keeps the composer's Escape timer
                    # from consuming keys intended for this temporary prompt.
                    with closing(create_input()) as terminal_input:
                        session = PromptSession(input=terminal_input, output=parent.output, style=parent.style,
                                                history=DummyHistory(), erase_when_done=True)
                        prompt = asyncio.create_task(session.prompt_async(
                            "OAuth redirect (hidden, Enter to submit, Ctrl+C to cancel): ", is_password=True))
                        value = await prompt
        except (EOFError, KeyboardInterrupt, asyncio.CancelledError):
            return
        except Exception as error:
            finished.set_exception(error)
        else:
            finished.set_result(value)

    def settle(_):
        # The app can cancel the task before its coroutine starts.
        if not finished.done():
            finished.set_result(None)

    def start():
        if parent.is_running:
            parent.create_background_task(run()).add_done_callback(settle)
        else:
            finished.set_result(None)

    def close_prompt():
        nonlocal closed
        closed = True
        # Let the enclosing terminal handoff complete even when the callback
        # arrives while prompt_toolkit is still detaching its input.
        if prompt is not None:
            prompt.cancel()

    loop.call_soon_threadsafe(start)
    result = asyncio.wrap_future(finished)
    try:
        return await asyncio.shield(result)
    except asyncio.CancelledError:
        loop.call_soon_threadsafe(close_prompt)
        await asyncio.shield(result)
        raise
