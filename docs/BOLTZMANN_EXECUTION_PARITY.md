# Boltzmann execution and running-job presentation parity

This follow-up compares the current SCI Boltzmann implementation with the
independent Hermes distribution. The reference checkout is read-only:
`/home/boltzmann20/storage2/Perception_agent`. Implementation changes belong here;
existing SCI profiles, conversations and credential files were not imported.

## Implementation

All 140 distributable reference plugin files are present. Of these, 116 are
byte-identical; 24 contain native integration, storage, model-provider, presentation
or namespace adaptations. This count describes source comparison, not 140 live
service checks. Canonical scientific contracts, all five helper schemas,
`nodeapi_helpers.py`, file/sequence validators, result handling and generated
module instructions retain the reference implementation.

Native plugin discovery registers the five full-schema operations only when the
owning profile has its saved key and matching authorization. Each execution also
checks current authorization. Scientific module restrictions apply at execution;
viewing the scientific catalog grants no execution permission. The helper names
are transport operations; `/boltzmann_tools` remains the scientific catalog.

Receipt storage remains separate and profile-scoped, with pre-upload capacity
reservation, recoverable legacy migration, job links, protected active/unknown
outcomes and terminal retention. Foreground status waits retain the submitted ID,
have bounded individual HTTP requests and no overall queue deadline. Stopping a
wait does not cancel or resubmit the remote job. Missing results and ambiguous
errors retain their uncertainty rather than claiming success.

The foreground dock now uses SCI's original `_duration`, `lines` and `dock_lines`
functions byte-for-byte at the AST level. `PollDock` adapts that display to native
read-only gateway RPC snapshots, uses the SCI dock styles and terminal-width
clipping, shows the latest five updates and redraws only when the snapshot changes.
It clears when the operation ends. A disconnected display reports that progress
is unavailable without changing the scientific operation. The dock never executes,
retries, submits or cancels work.

## Files changed in this follow-up

- `science/integrations/hermes/cli_layer/job_dock.py`: SCI formatting functions.
- `science/integrations/hermes/cli_layer/poll_dock.py`: native renderer/refresh adapter.
- `tests/plugins/test_scientific_poll_dock.py`: scoped RPC and renderer behavior.
- `tests/plugins/test_scientific_foreground_polling.py`: original SCI long-wait,
  transport-error, failure, cancellation and interruption contracts.
- `tests/plugins/test_scientific_mcp_schemas.py`: original SCI decorated MCP
  entry-point/schema/argument forwarding contract.
- `evals/compatibility/scientific_poll_ui.py`: real CLI, native tool dispatch and
  gateway progress display against loopback-only model/status fixtures.
- `distribution/patches/0037-complete-response-wait.patch` and the patch register.
- `tests/plugins/test_scientific_complete_response_wait.py`: actual SDK/socket
  response/Stop behavior, explicit deadlines and unchanged ordinary providers.
- This report and the whole-working-tree change manifest.

The repository already contained extensive earlier parity work. Those existing
changes are preserved and are not attributed to this follow-up. One additional generic runtime seam is required: patch 0037 honors a client's
declared complete-response behavior. The existing Boltzmann adapter already
declares this capability. Without it, the native 90-second silence watchdog can
kill a valid gateway request and retry it before the complete response arrives.
The patch also ports SCI's truthful wait notice and keeps explicit provider/model
deadlines, run budgets and user interruption. It contains no Boltzmann-specific
branch in Hermes core and is listed with its removal condition in the patch register.

## Controlled verification

| Check | Result |
| --- | --- |
| Six focused files | 45 passed, zero failures |
| Complete owned suite, Hermes v0.23.0 | 531 passed, zero failures, 93 files |
| Complete owned suite, Hermes v0.23.1 | 531 passed, zero failures, 93 files |
| Complete-response SDK/socket and interruption cases | 3 passed on each pin as part of the full suite |
| Native watchdog/wait-notice regressions | 48 passed on each pin, zero failures |
| Maintained source versus qualified source | Same SHA-256 fingerprint on both full-suite reports |
| Native registered upload → submit → status → download | Passed on both pins against loopback-only API responses |
| Profile round trip and receipt/auth preservation | Passed on both pins through real imports and temporary homes |
| Contract documentation synchronization | Passed |
| Real CLI progress and completion, loopback fixtures | Both pins: eight same-ID checks, five rolling updates, one status invocation, cleared dock |
| SCI dock formatting functions | All three match the reference AST exactly |
| Maintained assembly boundary/source checks | Passed on both pins |

The focused selection overlaps the full suite; these counts must not be added.
Full tests use `distribution/scripts/test.py` → pinned `scripts/run_tests.sh`.
Controlled API tests block external transports and submit no production jobs.
Full-suite fingerprint:
`72041b8327143084258d53e391a1d5e5a1d48cb1ae69e83fabf04fdeb6290988`.

## Live verification

The user approved 29 random-antibody samples and one Boltz-2 prediction using
one newly generated heavy chain and one newly generated light chain. A fresh
prototype profile was created using native profile publication and an approved
copy of the already-authorized **prototype** key through normal service validation.
No old SCI key, history or persona was copied. Native routing initially attached this test profile to the already-running main
gateway despite a private lock-directory setting. Only the test turn was stopped,
and only after both jobs reached confirmed success. The verification profile was
then explicitly made standalone and its fresh, profile-owned gateway was confirmed.
The user's main gateway was never restarted. Final artifact retrieval used the
native registered tool dispatcher; no scientific job was submitted again.

The independent chains form a test combination; a structure prediction does not
establish cognate pairing, binding or experimental function. Requested and actual
chain counts must be checked from the downloaded artifacts. Two live workflows
cannot establish that every remote scientific service works.

| Live workflow | Verified result |
| --- | --- |
| Random_Antibody_Generation | Requested 29; downloaded 24 unique heavy and 16 unique light sequences; all canonical amino acids and reported lengths match. Job `6b00900f2e63f2bb9bacf667`. |
| Boltz2 | One complex; chain A 119 residues, chain B 110; both sequences exactly match the first generated CSV rows. Job `6b00926d8113790ff9a8c731`. |
| Structure and confidence | 1,725 finite atom coordinates; 229 C-alpha atoms; matching PDBs in both archives; one matching output-index row. pTM 0.952040, ipTM 0.935135, confidence_score 0.948639. |
| Downloads | Both CSVs plus PDB archive, index CSV and complete output archive; archive CRCs verified. Only the model PDB and confidence JSON were unpacked for delivery. |

The verified model is stored at
`../data/parity-review/candidate/profiles/boltz-live-ec5d0fc3/workspace/outputs/verified_boltz2/model.pdb`,
with `confidence.json` beside it. No archive scripts or serialized objects were
executed. Chain validation and archive inspection are local artifact checks;
scientific generation/prediction ran through the Boltzmann tools.

Live outcomes, source hashes, provenance, registered-tool logs and actual-terminal
captures are retained under `../evidence/boltz-live-ec5d0fc3/`. There were exactly
two scientific submissions. No job should be submitted again merely to repeat
this verification.

A fresh CLI conversation on the standalone verification gateway read the verified
summary and completed its final report. Its saved session is
`local-041813f221a4d358b8d717d33a3658aea071fa663690693803329af252262080`.
The final submission audit still finds exactly two scientific submissions.
The interrupted earlier model-report turn and the later successful report are
recorded separately; the old main gateway was not hot-patched or restarted.

## Load the updated implementation

Exit an idle viewer and reopen the same independent installation:

```bash
cd /home/boltzmann20/storage2/sci-hermes-prototype/distribution
./bin/sci-prototype --state-set parity-review --cli
```

A previously running gateway retains its loaded modules. Restart that gateway
normally when no work is running before relying on new gateway/plugin code.
Saving new code does not rewrite an existing conversation's cached prompt or tool
schemas. No commit or push was made in this follow-up.


## Subsequent main-gateway registration repair

The later missing-skill report in main was repaired in the running gateway, and
login now notifies its execution owner. See
[BOLTZMANN_WORKFLOW_ACTIVATION.md](BOLTZMANN_WORKFLOW_ACTIVATION.md) for the cause,
state-preservation checks and current qualification. The earlier main-gateway
restart reminder above describes the previous pass; that restart has now been
performed safely. Existing credentials were retained.
