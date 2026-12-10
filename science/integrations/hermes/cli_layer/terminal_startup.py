"""A clean SCI canvas and ownership of echo while terminal replies can arrive."""
from contextlib import contextmanager
import os
import sys


@contextmanager
def quiet_terminal_input(enabled=True):
    """Prevent late capability replies echoing before the interactive parser owns input.

    Keep canonical input and signals unchanged. Native prompt-toolkit raw/cooked
    contexts still own interactive input; restore the shell's exact mode on exit.
    No input is flushed or consumed here.
    """
    if not enabled or not (sys.stdin.isatty() and sys.stdout.isatty()):
        yield
        return
    try:
        import termios
    except ImportError:  # Native Windows does not run the POSIX capability probes.
        termios = None
    if termios is None:
        yield
        return
    try:
        fd = sys.stdin.fileno()
        previous = termios.tcgetattr(fd)
        quiet = previous.copy()
        quiet[3] &= ~(termios.ECHO | termios.ECHONL)
        termios.tcsetattr(fd, termios.TCSANOW, quiet)
    except (OSError, ValueError, termios.error):
        yield
        return
    try:
        yield
    finally:
        try:
            termios.tcsetattr(fd, termios.TCSANOW, previous)
        except (OSError, termios.error):  # A disconnected PTY cannot be restored.
            pass


def prepare_screen(stream=None):
    """Start new terminal scrollback without altering saved sessions or files."""
    stream = sys.stdout if stream is None else stream
    if not stream.isatty() or os.environ.get('TERM') == 'dumb':
        return False
    stream.write('\033[2J\033[3J\033[H')
    stream.flush()
    return True
