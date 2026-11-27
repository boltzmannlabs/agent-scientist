# SCI login and command discovery parity

The three delegated reviews are collected here. Changes belong to the SCI
integration layer. The keyboard menu also carries the narrow generic patch
0046 for setup cancellation and back-navigation handoff. Existing profiles,
credentials and conversations from the old SCI installation were not copied.

## Model-provider sign-in: `/login`

`/login` opens SCI's existing model/provider setup in a child process. It does
not open the Nous portal automatically. The setup picker includes normal Hermes
providers, Boltzmann models, custom endpoints, reasoning, auxiliary settings and
Leave unchanged. Selecting a provider can then open that provider's sign-in.

The command binds the active profile before crossing from the command worker
to the terminal event loop. The setup child temporarily owns terminal input;
the composer resumes only after the child has exited or been terminated and
reaped. Busy work and duplicate setup requests are rejected. A closed terminal
loop is reported without leaving setup marked open.

The real terminal check found an assembly-specific import failure: Hermes'
child environment sanitizer removes its runtime path from `PYTHONPATH`.
Launching `python -m science_layer.entry model` from a workspace therefore
failed to find the module. The child now starts in its own assembled runtime
directory. Profile and credential sanitization remain in place; arbitrary
workspace directories cannot shadow the runtime entry point.

An explicit model choice saves the profile default and switches the open
conversation through the normal `/model` checks, with history preserved.
Closing setup without selecting a model keeps the current chat model.

Boltzmann model access requires that profile's verified key. If a profile was
created with a Boltzmann default and has no verified key, the CLI shows
**Boltzmann sign-in required**. New profiles created without a Boltzmann key
start with no model selected when the source default is a Boltzmann model.
Use `/boltzmann_login` to connect that profile, or select a connected provider
with `/model`. A shared OpenAI Codex sign-in can be selected in the same
conversation even when its previous route could not authenticate.

The provider row explicitly starts with **Boltzmann models**, followed by its
supported choices. Setup cancellation uses a `BaseException` control signal;
the keyboard menu transfers it through `Application.exit(exception=...)` so it
reaches the setup owner instead of opening prompt-toolkit’s error screen.
Escape, Back and Ctrl+C retain the normal setup state machine.

## Left-side slash-command suggestions

SCI plugin commands were registered for dispatch but absent from Hermes'
static argument-completion metadata. The SCI input adapter now adds their
metadata to the native left-side dropdown and inline suggestions.

Typing either `/subagent` or `/subagent ` offers:

```text
run show edit copy duplicate export import package catalog
enable disable delete status history stop steer
```

`show` reads a saved specialist definition; there is no `read` verb. Prefixes
filter the actions: `/subagent st` offers `status`, `stop` and `steer`. Selecting
an action retains `/subagent` and inserts the separating space. Assignment text
and specialist names remain free text after the action.

`/login` is described as **Sign in with a model provider**. The SCI entry scopes
the native language-pack API so the command palette and help share that text,
including profiles without Boltzmann enabled. The original labels are restored
when SCI exits.
The SCI completer refreshes this label from the same accessor because native
completion may have imported its command table before language packs loaded.

Additional SCI hints cover `/add_skill status|retry`,
`/capabilities search|setup` and `/boltzmann_tools search`. Other commands retain
their native suggestions. Command availability still follows the active
profile. Native completion threading, history, input processors, callbacks,
dropdown placement and SCI palette are retained.

## Scientific catalog versus execution instructions

| Name | Purpose | Visibility |
| --- | --- | --- |
| `/boltzmann_tools` | User-facing scientific catalog and search | Visible command |
| `boltzmann:tools` | Agent-readable execution manual, modules and contracts | Remains registered and loadable by the agent |
| `/boltzmann:tools`, `/boltzmann-tools` | Instruction-skill shortcuts | Hidden from ordinary completion, history ghosts and the command palette |

The display filter does not delete skills, remove module files, rewrite a
cached prompt or grant access to tools. All Boltzmann instruction shortcuts,
including individual `boltzmann-*` workflows, are hidden from ordinary command
suggestions, history ghosts and the command palette. Unrelated integrations
retain their normal shortcuts. Explicit `/skills`
and `/help skills` inventories still describe installed instruction skills
honestly; this change hides confusing command suggestions, not the underlying
skill inventory.

## Boltzmann setup: `/boltzmann_login`

`/boltzmann_login` is the single terminal command for Boltzmann authorization. The flow is:

1. Verify the saved profile key or enter a replacement in the masked field.
2. Validate with the existing bounded authentication operation.
3. Save the key, profile authorization and tool configuration.
4. Show one SCI-themed account panel with literal email, available credits and
   frozen credits; credit values use thousands separators and two decimals.
   Tool-activation guidance and saved-default notices appear below the box.
5. Offer a new conversation, or retain the current conversation.

The platform link remains `https://app.boltzmann.co/home`. First-time model
default behavior is retained; reconnecting an already authorized profile
preserves its chosen default. Live model selection and cached conversation
state remain unchanged. `--replace` requests masked replacement. `--now` starts
a fresh conversation after successful setup rather than changing the current
conversation's frozen tool schema.

Managed installations refuse self-service setup before key capture, state reads
or authentication, both in the terminal entry and shared onboarding functions.
Cancellation before a change is reported as unchanged. A failure after a key
was saved or authorization was published reports that partial outcome, with
`/boltzmann_status` or verification guidance. Errors do not print secrets or
raw exception messages. Cancelling the optional new-conversation offer keeps
the successful login.

## Implementation and verification

| Owner | Files |
| --- | --- |
| Parent: model setup and integration | `cli_layer/model_login.py`, `cli_layer/cli.py` |
| Slash-command review | `cli_layer/command_completion.py`, `cli_layer/pickers.py` |
| Instruction visibility review | `cli_layer/command_visibility.py` |
| Boltzmann setup review | `cli_layer/boltzmann_login.py`, `science/boltzmann/onboarding.py` |

`cli_layer/` above is `science/integrations/hermes/cli_layer/`.

Focused invariants exercise real native input/completion objects, canonical
skill and module loading, authorization checks, profile A → B → A, masked
capture, managed refusal, cancellation, partial saves and child cleanup. Real
POSIX PTYs exercise large child output without pipe deadlock. The terminal
qualification opens the actual provider picker and Boltzmann login flow, checks
the rendered dropdowns and uses only a loopback authentication fixture.

```bash
python3 distribution/scripts/test.py candidate
python3 distribution/scripts/test.py baseline
python3 evals/compatibility/science_command_setup_ui.py --runtime candidate
python3 evals/compatibility/science_command_setup_ui.py --runtime baseline
python3 distribution/scripts/verify.py candidate
python3 distribution/scripts/verify.py baseline
```

Final results, runtime versions, screenshots-as-terminal-cells, source hashes
and evidence locations are recorded in the workspace's
`evidence/login-menu-cleanup/REPORT.json`. The qualification uses fresh homes,
fake keys and controlled responses; it submits no scientific jobs and performs
no production authentication or model requests. Native Windows terminal behavior
is not certified by the Linux PTY check.

Restart `sci-prototype` to load these UI changes. No commit or push is part of
this change request.

Final verification on both Hermes v0.23.1 (candidate) and v0.23.0 (baseline):

| Check | Result per runtime |
| --- | --- |
| Complete SCI suite | 560 passed, 0 failed, 0 skipped |
| Native menus, completion, palette and login regressions | 62 passed, 0 failed |
| Real Linux terminal: suggestions, provider setup and Boltzmann login | Passed |
| Source-to-assembly comparison | 714 SCI-owned files matched |

Generic patch 0046 fixes menu control-flow handoff; the candidate/baseline
patch counts are now 43/46. Both reported defects were first reproduced as
failing invariants, then passed after applying the fix and refreshing SCI edges. The independent test snapshot's source fingerprint matched
the maintained distribution. All three delegated reviews were integrated and
their findings are retained in this document and the evidence report.

Account-box presentation follow-up: tool-activation and saved-default notices
are printed below the box, rather than inside it. All 17 focused login,
activation and view checks passed on each maintained runtime after this display
change; the full suites above describe the preceding command/navigation
qualification. Evidence: `evidence/account-login-panel/REPORT.json`.

Provider-login label follow-up: all 12 focused command, profile, startup and
login checks passed on each maintained runtime. Both real Linux terminal
checks rendered the generic provider label beside `/login` and retained
normal setup/cancellation. Evidence: `evidence/login-command-label/REPORT.json`.
