# SCI `/usage` in the distribution

The prototype retains the native session usage reader and matches SCI's report:

1. Session model, input/output/reasoning counts, total prompt/completion tokens,
   total tokens, API calls and duration.
2. Current context and model limit, message count and compression count. Newer
   native context-source and pinned/fallback-limit annotations are retained.
3. The owning profile/session's Boltzmann account snapshot, including the gateway
   response identity, billing and per-request details when provided.

Email, Available credits and Frozen credits use SCI's bold accent. Values retain
the existing formatter's two decimal places and thousands separators; missing
values remain explicitly unavailable. The account title distinguishes a gateway
response snapshot from the login-verification snapshot. No price calculation,
deduction, profile/config migration or model inference is added.

`account.get` now also returns the native formatted account lines. Existing
clients still receive their original `details` field. The new viewer also accepts
older owners that return only `details`, so a gateway restart is not required to
get the normal account display. A fresh owner additionally carries unavailable
snapshot notices through the formatted projection.

The CLI binds its worker's output to the current viewer and renders usage rows
through one ordered queue. This prevents the account block from overtaking
buffered token rows. Actual account highlights use the application's declared
color depth, preserving explicit limited-color settings and SCI RGB on a
truecolor terminal. No process-global stdout redirection is used.

Implementation: `cli_layer/usage_view.py` and the profile-scoped `rpc.py` account
projection. Generic patch 0042 supplies a native usage-print hook and honors
application color depth; 0043 preserves the preexisting plain-stdout fallback
when the renderer is unavailable. The inherited `/usage reset` controller and
other providers' account integrations remain native.

Restart `sci-prototype` to load the updated viewer. No login is required again.

## Verification

```bash
python3 distribution/scripts/test.py candidate --files test_scientific_usage.py
python3 evals/compatibility/science_response_ui.py --runtime candidate --usage
python3 evals/compatibility/science_response_ui.py --runtime baseline --usage
```

Tests use real native session/proxy readers, the real plugin account RPC and
formatter, temporary A → B → A profiles and controlled responses. They verify
account/session isolation, unchanged saved prompts/messages/keys, older-owner
compatibility, unavailable data, and accurate error reporting.

Real Linux terminal captures check section order, all three exact RGB/bold
highlights and retained context values. No production model or scientific
requests participate. Evidence is indexed under the prototype workspace's
`evidence/usage-view/` directory.

Final results on both maintained pins (v0.23.0 and v0.23.1): **542 SCI tests and
75 native regression tests passed per pin**, with zero failures. Each real
terminal capture verified report order and all three bold RGB highlights.
Assembly verification matched 707 SCI-owned files per pin. The maintained tree
matches the source fingerprint tested in the independent workspace.
