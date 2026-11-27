# Clean SCI terminal startup

`^[[?1;2c` is the terminal's Primary Device Attributes reply (`ESC[?1;2c`).
It was echoed as text when a capability reply arrived after a short startup probe
had restored canonical terminal echo but before prompt-toolkit owned input.
Two distribution choices made this more likely: the launcher discarded SSH
metadata used by native probes to avoid slow remote round trips, and it imported
the native CLI before initializing SCI's authored theme.

Startup also inherited a screenful of newline padding before the gateway
connection was ready. This pushed earlier terminal output into scrollback and
left a large blank area while startup waited.

## Current behavior

- The launcher preserves `SSH_CONNECTION`, `SSH_CLIENT` and `SSH_TTY`; native
  terminal probes can again identify remote terminals. Secrets from the shell
  are still excluded.
- SCI loads its active skin before importing the native CLI. Authored terminal
  colors do not need a host-background query.
- Interactive entry temporarily disables terminal echo while late capability
  replies can arrive. It does not read, flush or discard input. Native
  prompt-toolkit raw/cooked contexts retain input ownership and filter protocol
  replies. The shell's original terminal mode is restored on normal exit and
  exceptions. Native Windows does not run these POSIX probes.
- Startup opens a clean screen in the current terminal, clearing old terminal
  scrollback once and displaying a short startup message while connecting.
  Generic patch 0045 replaces the inherited newline fill with an overridable
  canvas hook; native Hermes retains its original default behavior.
- The normal SCI banner, theme, animated logo, composer and current-chat
  scrollback remain. Saved conversation history, profiles, credentials and files
  are not deleted. `/resume` still displays the selected saved conversation.
- Redirected output and `TERM=dumb` receive no screen-clearing escapes.

This creates a fresh application view in the current terminal. It does not
spawn a separate operating-system terminal window or tab.

Restart with the normal command:

```bash
./bin/sci-prototype --state-set parity-review --cli
```

## Verification

Focused tests verify remote metadata propagation, exclusion of shell secrets,
TTY/non-TTY behavior and unchanged saved configuration. Real POSIX PTY tests
exercise the entry point, inject a delayed DA1 reply before the input reader
starts, and verify that a typed `/help` survives exactly while the reply is
ignored. They verify theme initialization order, a clean canvas, no newline
padding and exact terminal-mode restoration on normal and exceptional exits.

The report and updated test results are stored in the prototype workspace under
`evidence/terminal-startup/REPORT.json`.

Both maintained Hermes versions passed **548 SCI tests and 43 native startup
tests per version**, with zero failures or skips. Public-launcher PTY checks
passed for both SSH-metadata and local VS Code protocol scenarios. The remote
scenario sent no terminal capability query; the local scenario safely ignored a
deliberately delayed reply and accepted the next command. Activity/composer UI
checks also passed. These are Linux PTY qualifications, not a native Windows or
VS Code GUI execution. No model inference or scientific jobs were requested.
