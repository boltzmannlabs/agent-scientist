# Recorded Hermes upgrade rehearsal

Follow-up: the source conflicts recorded below have been reconciled. Their original evidence is retained; current results are in [UPGRADE_RESOLUTION.md](UPGRADE_RESOLUTION.md).

This records the isolated source/merge rehearsal performed on November 16, 2026. It is not a deployed upgrade or a claim that the proposed runtime passed functional tests.

| Item | Result |
| --- | --- |
| Current candidate | v0.23.1, `3b421578588243f920886e6fe79a6faa87ea026e` |
| Proposed source | Unreleased main snapshot, `89488a115aae2d6d5c9cbb2d8547ab4c52149112` |
| Current-release control assembly | All 19 compatibility patches apply |
| Proposed-source ordered patch diagnostic | 15 patches apply; 4 require review |
| Explicit-base three-way merge | 3 conflicting files |
| Proposed runtime execution | Not run: strict assembly stops at patch 0003 |
| Selected pin changed | No |

## Required reconciliation

| Runtime file | Rejected patch context | Required work |
| --- | --- | --- |
| `agent/tool_executor.py` | Line 911; patch 0003 | Preserve SCI's bridged-tool timeout resolution and upstream's declared deadline floor. |
| `hermes_cli/profiles.py` | Line 1345; patch 0006 | Support SCI's `prepare_staging` callback and upstream's `seed_model` option together. |
| `hermes_cli/config_effective.py` | Line 76; patch 0015 | Preserve the shared inference-library view and upstream's fail-closed cached-config validation. |
| `tools/skills_tool.py` | Line 611; patch 0008 | Refresh the read-only skill-preloading patch. Git three-way merge succeeds for this file. |

The first three files have actual three-way conflicts. The fourth has a strict patch-context failure. Diagnostic checks skip rejected patches and continue, so later results may include effects of an earlier missing patch. Automatic merges still require runtime verification.

## Current ownership footprint

The v0.23.1 source assembly modifies 31 existing Hermes files and adds 661 files, including scientific tools, skills/resources, adapters, seven generic integration helpers and package metadata. These are file counts, not commit or tool counts. The separately generated desktop has another nine existing-file presentation edits and three added SVG assets.

The source package, its installers, tests and owned UI contain 1,200 files in the pre-publication qualification snapshot. Repository documentation and ignore rules were subsequently updated for `sci_test`; this note does not claim those documentation changes were present in the earlier archive.

Compatibility patches and their consumers are listed in [the patch register](../distribution/patches/README.md). [Architecture](ARCHITECTURE.md) explains the SCI/upstream boundary; [upgrade instructions](UPGRADES.md) describe candidate qualification.

## Boundaries and next work

- The rehearsal ran in a separate disposable workspace. No public PR, push, production model request, scientific job or version promotion occurred during it.
- The current pin, installed launcher, original source HEAD and original upstream reference HEAD/configuration matched their before-state. The original checkout's uncommitted-status hash changed during observation; no writes were directed at that checkout, and the exact intervening changes were not established.
- Resolve the conflicts in reviewed patches, refresh the fourth patch, assemble a fresh candidate, and rerun SCI compatibility tests and relevant upstream regressions before promotion.
- Normal desktop sandbox provisioning, native Windows/macOS qualification and approved private-service acceptance remain separate production gates. The local controlled-test results in [the verification report](REPORT.md) are not production scientific results.

The selected version remains the approved v0.23.1 candidate. Unreleased main is not an installation target in the committed version lock.
