# Unreleased Hermes upgrade evidence

Recorded source rehearsal: November 16, 2026. Current release: v0.23.1. Proposed upstream commit: `89488a115aae2d6d5c9cbb2d8547ab4c52149112`.

The current control accepts all 19 patches. The proposed source accepts 15 patches; four require review. Three files have actual three-way conflicts; `tools/skills_tool.py` has a strict patch-context failure despite a clean three-way merge. No runtime tests passed or are claimed for the incomplete proposed assembly.

`conflict-blocks.txt` contains the exact conflict sections and their diagnostic line numbers. `strict-main-assembly.log` records the first stopped patch. The TSV inventories distinguish modified Hermes files, added SCI files and separately generated desktop branding. Absolute local workspace paths in the logs are replaced with `[prototype-workspace]`.

These are saved diagnostic records, not executable runtime files. The proposed commit is recorded in `distribution/upgrade-candidates/main-89488a11.json`; the approved install lock remains unchanged. No merge conflict is marked resolved by publishing this evidence.
