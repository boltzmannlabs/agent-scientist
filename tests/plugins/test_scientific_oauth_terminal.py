"""An OAuth redirect releases terminal input before the next setup picker."""

import asyncio
import socket
import threading
from types import SimpleNamespace

import pytest
from prompt_toolkit import PromptSession
from prompt_toolkit.application import Application
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import BufferControl, Layout, Window
from prompt_toolkit.output import DummyOutput

from science_layer.oauth_terminal import oauth_terminal
from tools import mcp_oauth


def _browser_callback(port):
    with socket.socket() as client:
        client.settimeout(5)
        client.connect(("127.0.0.1", port))
        client.sendall(b"GET /callback?code=browser-code&state=fixture-state HTTP/1.0\r\nHost: localhost\r\n\r\n")
        response = bytearray()
        while chunk := client.recv(4096):
            response.extend(chunk)
    assert b"Authorization Successful" in response


@pytest.mark.parametrize("via_browser", [True, False], ids=["browser-callback", "manual-paste"])
def test_oauth_handoff_returns_input_to_setup_picker(monkeypatch, via_browser):
    def raw_reader(_):
        pytest.fail("The native stdin reader would compete with the interactive picker")

    monkeypatch.setattr(mcp_oauth, "_paste_callback_reader", raw_reader)
    prompt_started = threading.Event()
    original_prompt = PromptSession.prompt_async

    async def observe_prompt(session, *args, **kwargs):
        assert kwargs["is_password"]
        return await original_prompt(session, *args, **kwargs, pre_run=prompt_started.set)

    monkeypatch.setattr(PromptSession, "prompt_async", observe_prompt)

    async def exercise():
        with create_pipe_input() as picker_input, create_pipe_input() as oauth_input:
            monkeypatch.setattr("prompt_toolkit.input.create_input", lambda: oauth_input)
            buffer = Buffer()
            bindings = KeyBindings()

            @bindings.add("enter")
            def confirm(event):
                event.app.exit(result=buffer.text)

            parent = Application(
                layout=Layout(Window(BufferControl(buffer=buffer))), key_bindings=bindings,
                input=picker_input, output=DummyOutput(),
            )
            parent_started = asyncio.Event()
            picker = asyncio.create_task(parent.run_async(pre_run=parent_started.set))
            await parent_started.wait()
            port = mcp_oauth._reserve_callback_port()

            def authorize():
                with oauth_terminal(SimpleNamespace(_app=parent)), mcp_oauth.force_interactive_oauth():
                    return asyncio.run(mcp_oauth._make_callback_waiter(port, timeout=15)())

            oauth = asyncio.create_task(asyncio.to_thread(authorize))
            try:
                assert await asyncio.to_thread(prompt_started.wait, 10)
                if via_browser:
                    await asyncio.to_thread(_browser_callback, port)
                else:
                    oauth_input.send_text("?code=paste-code&state=fixture-state\r")
                result = await oauth
                assert result.code == ("browser-code" if via_browser else "paste-code")
                assert result.state == "fixture-state"
                assert not parent._running_in_terminal
                picker_input.send_text("selected-tool\r")
                assert await picker == "selected-tool"
            finally:
                if not picker.done():
                    picker.cancel()
                    await asyncio.gather(picker, return_exceptions=True)

    asyncio.run(asyncio.wait_for(exercise(), 25))
