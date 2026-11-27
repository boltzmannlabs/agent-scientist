# Original SCI Boltzmann status box

`/boltzmann_status` now uses the original SCI terminal status panel, rather than
the prototype's plain login-summary string.

The box contains the active profile and login status. A confirmed login also
shows email, available credits and frozen credits, with thousands separators and
two decimal places. Its title and field labels use the active skin's bold
`banner_title`; the border uses `banner_border`, the text uses `banner_text` and
the panel uses `terminal_elevated` when supplied. Custom skins without an elevated
background retain the terminal's existing background. Account text is literal
Rich text, never markup.

The command reads only the active profile's key and authorization. With no key,
or a missing/invalid authorization receipt, it shows `/boltzmann_login` guidance
without contacting the service. With valid local authorization, it makes the
existing bounded, read-only authentication request. Missing account fields are
reported as unavailable; zero credits remain zero. Rejected/unavailable logins
are reported honestly. If the key changes or authorization is revoked during
verification, the old account is not shown.

Status does not save credentials, change authorization, update a model, reset a
conversation or alter its cached prompt. It starts no scientific job. The
Boltzmann job-polling tool also named `boltzmann_status` retains its existing
implementation and schema. Nonterminal plugin command responses retain their
existing plain-text behavior.

The implementation lives in `science/integrations/hermes/cli_layer/boltzmann_status.py`
and the existing SCI command-dispatch table. It requires no Hermes core patch.
Restart `sci-prototype`, then run `/boltzmann_status`.

Use `/boltzmann_logout` to remove the active profile's saved key and authorization.
It is suggested only when that profile has login state, does not revoke the key on
Boltzmann's server, and does not cancel submitted jobs.

## Verification

Focused tests use temporary main/named profile homes and controlled HTTP
responses. They verify main → named → main isolation, the original theme fields,
custom background fallback, literal account text, two-decimal formatting, missing
and zero balances, rejected/expired logins, key rotation, revocation, command
usage and unchanged credentials/configuration/authorization/history/prompts.

Real Linux terminal rendering can be qualified with:

```bash
python3 evals/compatibility/science_response_ui.py --runtime candidate --boltzmann-status
python3 evals/compatibility/science_response_ui.py --runtime baseline --boltzmann-status
```

The terminal fixture supplies a controlled account response and makes no live
authentication, model or scientific request. It checks the single panel, exact
RGB/bold field labels, border and background. Results and changed-file hashes
are recorded under the prototype workspace's `evidence/boltzmann-status/REPORT.json`.

Final results: **550 SCI tests passed on each maintained Hermes version**, with
zero failures or skips. Both real terminal checks passed all five exact RGB/bold
field-label checks, the panel border/background and two-decimal credit display.
Assembly verification matched 711 SCI-owned files on each version. No new
Hermes patch, live authentication request, model request or scientific job was
needed. The status-panel and command-handler functions match the old SCI AST
after adapting only the native home/skin imports and custom-home label.
