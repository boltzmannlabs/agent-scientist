# SCI response and token-usage presentation

Boltzmann model replies now show the existing gateway usage metadata below the
response's closing separator, followed by another separator above the composer:

```text
  Token usage: input 18,725 · output 24 · total 18,749
  Input credits: 1.76 · Output credits: 0.01 · Total credits: 1.77 Available Credits: 8,498.67
  Type /usage to view detailed token usage, credits, and account information.
```

These are example values. Actual counts and credits come from the gateway
response. The CLI does not calculate charges, deduct credits or fetch a second
balance for this footer. Email, frozen credits and other account details remain
in `/usage`.

The presentation layer recognizes the Boltzmann plugin's existing three-line
suffix only on a native transformed reply from `boltzmann_models`. It checks the
exact suffix format and, when exposed by the native transform, its original
answer. Ordinary model prose, other providers, failed replies and mismatched
transform output are left intact. Missing values keep the formatter's honest
`not provided` text. Displaying the footer does not change persisted results,
message history, credentials or the model's cached prefix.

Complete answers use SCI's horizontal response panel and original padding.
Streamed answers use matching horizontal opening/closing rules. The native
stream parser, markdown/table handling, speech streaming, interruptions,
transformation handling and billing/usage-limit actions retain their controllers.
The completed answer and its footer are each displayed once.

## Implementation boundary

`science/integrations/hermes/cli_layer/response_presentation.py` owns the SCI
formatting. Compatibility patch `0041-response-presentation-hooks.patch` adds
three generic wrapper seams to Hermes: `_build_response_panel`,
`_stream_response_header` and `_stream_response_footer`. Their default native
implementations retain Hermes's existing appearance. The patch has no Boltzmann
logic, financial operations, agent-loop changes or model tools. It can be retired
when the pinned runtime supplies equivalent response-presentation hooks.

Both assembled runtimes receive the same SCI adapter. Restart `sci-prototype` to
load it; no login or profile migration is needed for this presentation change.

## Verification

```bash
python3 distribution/scripts/test.py candidate --files test_scientific_response_presentation.py test_scientific_usage.py test_scientific_side_rendering.py
python3 evals/compatibility/science_response_ui.py --runtime candidate
python3 evals/compatibility/science_response_ui.py --runtime baseline
```

Focused tests exercise the actual plugin metadata formatter and renderer with
temporary A → B → A profiles, exact gateway amounts, output ordering, unchanged
stored results, streaming, and duplicate prevention. The side-rendering test
continues to verify the owning output scope using a valid native turn object.

Real Linux PTY qualification captures complete and streamed answers, their footer,
the composer and the profile status bar. It uses fresh homes, controlled response
metadata and loopback-only transports, with zero model/scientific requests. This
is display-path validation, not a production gateway billing test.

Final qualification on each of v0.23.0 and v0.23.1: **541 SCI tests and 77 native
regression tests passed**, with zero failures. Both complete and streamed terminal
captures verified the requested order and exactly one separator before the
composer. Assembly verification matched 707 owned files per pin. The maintained
source fingerprint matches the independent test workspace. Logs, captures and
source identities are indexed in the prototype workspace under
`evidence/response-footer/REPORT.json`.
