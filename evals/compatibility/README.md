# Compatibility acceptance

The baseline and candidate must run the same SCI component suite and selected native regression paths. Use `distribution/scripts/qualify.py`; then `fresh_assembly_check.py` verifies that clean archive assembly reproduces qualified source bytes. Additional application journeys and UI gates are documented in `docs/TESTING.md`.

Acceptance covers authorization, pre-upload validation/reservations, receipt recovery, scientific registry/schema integrity, profile A → B → A scope, shared LLM add/remove/re-add, rotating Codex references, native child grants, saved specialist instructions, exact report delivery, complete human resume, separate side-view queues and cached-prompt preservation.

`docs/FEATURE_PARITY.md` is the acceptance ledger. A green mock/unit test does not replace a real CLI/browser/desktop request path, native OS execution or a live-service qualification. No test may submit a production scientific job or issue a credit-deduction POST.

`conversation_endurance.py` extends the real CLI journey to three profile round trips, four independent main/side conversations, complete human resume and a continued request with stable prompt/tool/history bytes. `dashboard_navigation.py` visits every registered SCI browser route through each pinned backend, waits for ready content, and checks local documentation and managed-update identity. Both use independent state; the conversation model is loopback-only, and the browser never submits a prompt or login.
