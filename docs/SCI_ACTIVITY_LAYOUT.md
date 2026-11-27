# SCI activity and composer layout

The distribution uses SCI's classic terminal presentation. It no longer inherits
Hermes's modern layout default, which places activity statistics and the session
title in the composer's top rule and hides the separate thinking row.

The SCI adapter selects this presentation at CLI initialization without rewriting
a profile's saved settings. The native runtime still owns input handling, tool
execution, sessions, permissions and conversation state.

The layout follows the existing SCI implementation:

- Submitted messages have a full-width session separator and `● You:` prefix.
  Multi-line messages retain SCI's head/tail preview and escaping.
- Thinking and running-tool activity have a separate row above the composer,
  followed by a blank spacer. They do not share the input prompt or its rule.
- Response framing and the separate gateway token/credit footer are documented
  in [SCI response and token-usage presentation](SCI_RESPONSE_FOOTER.md).
- The composer retains plain rules and the original busy-input help. Profile,
  model and context information stay in the status bar below the composer.
- Narrow terminals use the same minimal chrome rules as SCI. The terminal's
  title/progress indicator updates without repainting an idle conversation.
- Native modal, queue, pet and subagent widgets keep their placement and ownership.
  The main/side-view wrapper uses the native `FooterSplit` container, preventing
  a late activity row from replacing the footer with “Window too small”.

The user-message preview methods and terminal activity implementation come from
the existing SCI source. The spinner renderer and minimal-width behavior already
match SCI in native classic mode; they are reused. This is a presentation change:
it does not alter reasoning visibility settings, model effort or cached prompts.

Implementation lives in `science/integrations/hermes/cli_layer/`. No upstream core
patch or additional dependency is needed. Restart `sci-prototype` to load the new
code. Existing viewers keep the code they loaded at startup.

## Verification

Run the profile/ordering regressions through the distribution test runner:

```bash
python3 distribution/scripts/test.py candidate --files test_scientific_activity_layout.py
python3 distribution/scripts/test.py baseline --files test_scientific_activity_layout.py
```

The tests use temporary A → B → A homes and check that credentials, saved layout
settings and reasoning preferences stay unchanged. They also verify separate
activity widgets, footer order, minimal-width behavior, user-message formatting,
overflow-safe main/side composition, and terminal-title restoration.

The real terminal qualification drives thinking, tool-display callbacks and the
actual clarification picker, then returns to idle:

```bash
python3 evals/compatibility/science_activity_ui.py --runtime candidate
python3 evals/compatibility/science_activity_ui.py --runtime baseline
```

It uses fresh state and loopback-only transport confinement. No inference or
scientific operation is executed. Screens and results are stored under the
prototype's `evidence/` directory. This qualification is native Linux terminal
evidence; it does not constitute a new Windows ConPTY run.

Latest qualification on both v0.23.0 and v0.23.1: 539 SCI tests and 63 native
regression tests passed per pin. Each real terminal journey captured thinking,
running-tool, resumed-thinking and idle states with zero overflow placeholders.
Each management journey completed 78 dialogs and 73 exact selected-row RGB
checks. Assembly verification matched 706 owned files per pin, with no new native
patch. The maintained source fingerprint matches the independent test workspace.
Detailed results and retained terminal frames are indexed in
`evidence/activity-layout/REPORT.json` under the prototype workspace.
