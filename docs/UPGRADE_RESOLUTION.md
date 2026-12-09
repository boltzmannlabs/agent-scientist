# Hermes snapshot upgrade: resolution and verification

Verified on Linux on November 18, 2026. This report qualifies an internal prototype against controlled services; it is not a production release or a full upstream test-suite result.

This report records the earlier 19-patch candidate. The expanded SCI patch series uses Hermes v0.23.1. See [the current pin and upgrade procedure](UPGRADES.md).

## Source and workspace

The candidate is the exact official Hermes commit `89488a115aae2d6d5c9cbb2d8547ab4c52149112`, labelled `unreleased-main-89488a11`. It is not a published Hermes release. Its native build provenance records base version `0.23.1` and distance `8027`; the full SHA identifies the source.

The upgrade was built in a separate workspace, `sci-upgrade-work/distribution`, with its own reference, builds, environments, data and evidence. The original Agent Scientist repository, previous prototype, installed launchers and live `.sci`/`.hermes` homes were not updated. Reading cached public source/artifacts did not change those installations.

Main was first restored from the accidental v0.23.0 selection to v0.23.1 in commit `c8c509f112ef576608ae8af4fe47f96e41fb45af`. `baseline/hermes-v0.23.1` preserves that rollback source. The two-pin compatibility run below uses the locked **v0.23.0** baseline and new snapshot; it is not a claim that v0.23.1 was retested in this round.

## Conflicts resolved

| Upstream file | Conflict or failure | Resolution |
| --- | --- | --- |
| `agent/tool_executor.py` | SCI bridge deadlines overlapped native declared-tool timeout handling. | Keep native timeout floors and peel bridge calls to the actual tool and arguments; transport-owned deadlines remain transport-owned. |
| `hermes_cli/profiles.py` | SCI staging callback overlapped the new `seed_model` argument. | Preserve both arguments; invoke reviewed SCI staging before native atomic profile publication. |
| `hermes_cli/config_effective.py` | SCI effective provider view overlapped stricter validation of cached configuration roots. | Run native validation first, then SCI's view for the explicit owning home, including cache hits. |
| `tools/skills_tool.py` | The existing instruction-preloading patch no longer matched its source context. | Rebase the read-only preloading seam without replacing native skill loading. This was a strict patch-application failure, separate from the three Git conflicts. |

The four variants live under `distribution/patches/variants/main-89488a11/` and apply only to that exact commit. All **19 candidate patches** apply and pass ordered reverse/reapply verification. The v0.23.0 baseline retains its **21 patches**, including two native RPC backports. Historical failures remain recorded in `UPGRADE_REHEARSAL.md` and the candidate diagnostic JSON.

## Integration fixes found during qualification

- **Authorized Boltzmann routing:** newer Hermes could interpret a Boltzmann endpoint override as a generic custom provider and use a placeholder credential. SCI's effective provider view now keeps service-owned transports on their registered client. Raw endpoint settings and explicit revocation are preserved. Tests cover authorized A → unauthorized B → A and both synchronous and asynchronous clients; the actual model-switch/compression journey then passed.
- **Shared LLM credentials:** newer Hermes writes generated custom-provider keys to `.env`. SCI now verifies the shared copy before removing an unused matching local key. Referenced keys, concurrently rotated keys and unrelated research-service secrets remain intact. Profiles retain their own selected model.
- **Independent managed tools:** baseline and candidate have separate PM stores so incompatible Node/npm/tool installation facts cannot overwrite each other. Frontend tooling explicitly uses the candidate store.
- **Fresh-clone dashboard builds:** three required SCI build modules under `ui/scripts/build/` were excluded by the generic build-directory ignore rule. They are now tracked.
- **Reliable qualification:** receipt/contract tests now create profile homes within the isolated test workspace. The dashboard navigation check compares its displayed Hermes version with native runtime metadata, rather than expecting the snapshot's descriptive source label.

Hermes still owns the agent loop, sessions, database, delegation and execution backends. Scientific changes remain in SCI-owned code; unavoidable native seams remain reviewed patches.

## Verification results

All final Python runs used the pinned runtime's canonical `scripts/run_tests.sh`, isolated per-file processes, temporary homes and controlled authentication. Four workers were used, without a shared `--basetemp`. Source fingerprints were unchanged throughout every final run.

| Suite | v0.23.0 baseline | Exact snapshot candidate |
| --- | --- | --- |
| Complete packaged SCI Python suite, 48 files | 376 passed, 4 skipped | 380 passed |
| Selected native regressions, 31 files | 525 passed | 528 passed |

The four baseline skips cover capabilities introduced by newer native code. No final test failures or retries were reported. Selected native regressions are not the full upstream suite.

Additional checks passed:

- SCI browser: typecheck, **366 tests across 61 files**, production build and actual navigation through **21 pages**.
- Native desktop: typecheck, **20 focused tests across three files**, production bundle and Electron chat/reload with retained context.
- Actual CLI: main and side chat, long side scrollback, parent completion buffering, profile A → B → A context restoration and saved side restoration; **13 loopback model requests**.
- Named specialist: native child file execution, exact report delivery and persisted outcome; **four loopback model requests**.
- Shared model setup/removal/re-addition across profiles; **three loopback model requests**.
- Compression: twelve ordinary exchanges, switch from an advertised 131,072-token window to 65,536 tokens, native summarization before continuation, retained identifier and byte-stable system instructions before compression; **15 loopback requests**, including one summary call.
- Scientific wire path on **both pins**: native dispatcher, exact uploaded bytes, separate receipt linked to one returned fixture job ID, confirmed terminal status, artifact download and profile/authorization/retention separation.
- Fresh archive assembly reproduced both qualified source trees byte for byte with identical SCI-layer fingerprints. See `upgrade-rehearsals/2026-11-18-main-89488a11/verification.json` for counts and hashes.

All authentication, upload, job, model and billing responses in these journeys were local fixtures. **No production scientific jobs, real uploads or credit deductions were made.** Compression fixture windows are test limits, not advertised limits for the deployed private gateway.

## Failures and recovery retained

Earlier failed runs were not counted as passing evidence. They exposed the missing dashboard build modules, PM-store collision, local-key consolidation and Boltzmann transport bug described above. Final checks were rerun after the relevant fixes.

A cold baseline download of the locked ripgrep archive stalled. A public archive was retrieved separately, verified against its locked SHA-256 and published through native PM into this workspace's cache; the baseline build then passed. This does not establish uninterrupted cold-download reliability.

The first browser check started before the copied browser cache was complete. After completing that copy, the actual browser check passed. An initial dashboard session-store HTTP 503 recovered after native gateway initialization; final navigation reported no failed pages or browser errors.

Desktop runtime testing used an isolated Xvfb display and an explicit test-only sandbox override. Normal launch behavior was not weakened. Two exploratory compression diagnostic drivers also failed; only the final checked-in compression journey is qualifying evidence.

## Remaining acceptance gates

- Provision and test normal Chromium sandboxing on supported Linux hosts.
- Build, sign and test native Windows/macOS installers on those platforms.
- Verify intended installations can reach the private model gateway and complete approved live authentication/model/scientific acceptance, without assuming loopback fixtures prove deployed-service availability.
- Run broader upstream release qualification and publish an approved SCI update/release channel before describing this architecture as a production replacement.

The source conflicts are resolved and the tested upgrade is suitable for continued prototype development. Existing running installations are unchanged; a source push is not an automatic deployment.

## Reproduce in a separate workspace

```bash
git clone https://github.com/boltzmannlabs/Agent-Scientist.git sci-upgrade-lab/distribution
cd sci-upgrade-lab/distribution
./install-prototype.sh
python3 distribution/scripts/qualify.py
python3 distribution/scripts/fresh_assembly_check.py
```

See `TESTING.md` for frontend and actual CLI/browser/desktop journeys and `UPGRADES.md` for pin changes and rollback. Never switch the source checkout beneath a running prototype. Baseline branches are rollback references, not branches to merge into main.
