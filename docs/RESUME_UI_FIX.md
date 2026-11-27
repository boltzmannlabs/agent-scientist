# Resume picker and Boltzmann login presentation correction

The running `parity-review` CLI was confirmed to use this distribution and the
`builds/candidate` runtime. Its source/runtime files matched. The observed behavior
was an implementation gap, not evidence of launching the old SCI repository.

Previous resume checks verified direct session-ID restoration and complete human
transcripts. They did not verify a searchable bare-command picker. The earlier
statement that all resume behavior was complete was too broad.

Corrections:

- Bare `/resume` and bare/list/browse `/sessions` now use the original SCI
  prompt-toolkit picker: live Search, Conversation / Activity columns, arrow keys,
  Page Up/Down, Enter to resume and Esc/Ctrl+C to cancel. The picker initially loads
  50 conversations and loads more when navigating past them. Rows show titles and
  activity, without IDs or message counts. Current, unnamed and empty native
  conversations remain selectable, matching SCI. Side and internal conversations
  are filtered; scanning continues beyond side-only batches.
- SCI owns the presentation and selection adapter. The native Hermes store,
  ownership checks and restoration still perform the actual switch. Selection does
  not load or rewrite model prompts. Queued messages block switching, including
  messages arriving during selection; they are never discarded.
- Cancellation, an empty list, missing storage and running tasks keep the current
  conversation. Empty homes no longer suggest the retired `/history` command.
- Login prints one structured Rich account panel, preserving literal account text.
  Available and frozen credits display two decimals; stored service values stay unchanged.
- Source changes are mapped to both assembled pins. Existing running clients are not
  hot-reloaded or stopped; restart an idle viewer to load these CLI changes. No live
  credentials, profiles, history or model prompts were modified for this repair.

The source is `science/integrations/hermes/cli_layer/resume_picker.py`, its CLI
adapter, `science/boltzmann/authentication.py` and `onboarding.py`. Tests use new homes,
real native SQLite stores and controlled authentication responses. The standalone
`evals/compatibility/resume_login_ui.py` verifies the actual terminal journey.

Verification of the earlier repair is retained in `../evidence/resume-ui-fix/`.
The subsequent original-SCI picker alignment and its current verification are
documented in [SCI_RESUME_PARITY.md](SCI_RESUME_PARITY.md). Tests and terminal
journeys use isolated homes and controlled responses. No live profile, login or
conversation was changed.
