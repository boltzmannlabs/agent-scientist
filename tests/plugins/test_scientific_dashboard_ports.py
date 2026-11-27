"""Dashboard fallback reserves a real socket before startup."""

import errno
import socket

import pytest


def test_dashboard_skips_busy_ports_and_keeps_selected_listener_reserved():
    from hermes_cli.web_server_lifecycle import _bind_next_dashboard_port

    host = "127.0.0.1"
    with socket.socket() as busy:
        busy.bind((host, 0))
        busy.listen()
        port = busy.getsockname()[1]
        with _bind_next_dashboard_port(host, port) as listener:
            selected = listener.getsockname()[1]
            assert selected > port
            with socket.socket() as probe, pytest.raises(OSError) as conflict:
                probe.bind((host, selected))
            assert conflict.value.errno == errno.EADDRINUSE or getattr(conflict.value, "winerror", None) == 10048

        with _bind_next_dashboard_port(host, selected) as listener:
            assert listener.getsockname() == (host, selected)
