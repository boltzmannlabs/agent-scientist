# Upgrading the Hermes pin

1. Review official releases and select an exact release plus 40-character commit. Do not assemble moving `main`.
2. Preserve the approved pin as `baseline`; record the proposed pin as `candidate` in `distribution/upstream.lock.yaml`.
3. Run `python3 distribution/scripts/bootstrap.py` to fetch/verify the independent, push-disabled reference.
4. Assemble a fresh candidate. `assemble.py` refuses to overwrite an existing build. Archive changed-pin output inside the prototype first; do not replace a running user's files.
5. Run `python3 distribution/scripts/qualify.py`: PM build, complete SCI compatibility suite, selected native regressions and source/patch verification on baseline and candidate.
6. Run `fresh_assembly_check.py`, UI typechecks/tests/builds and the real CLI/browser/desktop journeys in `TESTING.md`.
7. Review every patch application failure and changed extension contract. Rebase the smallest generic seam; never silently discard SCI functionality to make a patch apply.
8. Check feature-parity and platform qualification, then select the approved candidate. A new SCI release remains a separate publication step. No periodic bots, PRs or automatic upstream promotion are enabled here.

Matching SCI fingerprints across both pins prove that the scientific layer survived this tested upgrade without a per-version rewrite. Older-pin RPC backports are skipped where the new pin already supplies those interfaces. Full upstream regressions, supported platforms and live endpoints remain separate gates.

## State and rollback

```bash
./bin/sci-prototype --runtime baseline --cli
./bin/sci-prototype --runtime candidate --cli
```

Pins and data generations are separate. Selecting a pin does not migrate live `.sci`/`.hermes` data. Interrupted profile/view handoffs retain recovery evidence; an uncertain seed is never automatically resent. Baseline output remains available if candidate qualification fails.

The copy-only migration rehearsal is explicit:

```bash
python3 scripts/migrate_legacy_sci.py --source /explicit/stopped-test-home --destination /home/boltzmann20/storage2/sci-hermes-prototype/data/rehearsal
```

First inspect the dry-run plan. `--apply` publishes a new destination. Credentials, locks and external workspaces are excluded. The source must be stopped/checkpointed; a nonempty SQLite WAL is refused. Migration never checkpoints, repairs or modifies its source. Receipt migration occurs in copied staging. Unresolved legacy receipts stay protected; copied authorization does not authorize a different home.

The production updater/release feed for this new architecture has not been published. Existing SCI GitHub releases and updater settings are unchanged. Do not point the prototype updater at upstream Hermes assets or describe signed installers as available before their build/identity/upgrade tests pass.

The native install stamp identifies `sci-distribution` as the owner and uses the native `external` update mechanism. Both CLI admission and the native dashboard update handler refuse an in-place update; the SCI browser also explains the managed upgrade path. Builds publish the native stamp with this ownership atomically, preserving its commit/version/provenance fields. Use the pin/rebuild procedure above to upgrade. No Hermes updater implementation is replaced.

## Exact unreleased candidates

The source loader also accepts an explicitly reviewed `kind: commit` pin with a 40-character SHA and a descriptive `unreleased-...` label. It fetches that SHA from the locked official repository and checks `FETCH_HEAD` before publishing the reference. This never follows a moving branch or invents a release tag.

The `89488a11` rehearsal recorded base version `0.23.1` and distance `8027` for native install-stamp provenance. The full commit identifies the source. Published-release pins retain tag-to-commit verification.

Four variants under `distribution/patches/variants/main-89488a11/` reconcile the deadline, profile staging, instruction preloading and strict configuration seams. They are selected only for the exact recorded commit. Older-pin patches remain intact.

The current managed and prototype installers select Hermes v0.23.1. During publication of the expanded SCI patch set, strict application against `89488a11` failed, beginning with the context-compression patch `0022`. The previous snapshot qualification remains recorded alongside its variants. Requalify the expanded patch series before selecting that snapshot again.

PM stores are separate for each runtime (`environments/pm-baseline` and `environments/pm-candidate`) so publishing a tool for one pin cannot replace another pin's installation facts. Frontend tools remain explicitly owned by candidate. Dashboard build sources under `ui/scripts/build/` are included in Git for reproducible fresh-clone builds.

See [the dated verification and limits](UPGRADE_RESOLUTION.md). Saved baseline branches are rollback references; they must not be merged into main as an upgrade.
