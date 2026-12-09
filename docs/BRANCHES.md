# SCI repository branches

This branch structure belongs only to `boltzmannlabs/Agent-Scientist`.

| Branch | Purpose | Qualification |
| --- | --- | --- |
| `main` | Current tested SCI integration with the exact Hermes snapshot `89488a11` | Existing controlled qualification; production acceptance gates remain open |
| `dev` | SCI feature and maintenance development, starting from main | Each change needs its own checks before merging |
| `baseline/hermes-v0.23.1` | Previous main before this upgrade | Rollback source with v0.23.1 selected |
| `baseline/hermes-v0.23.0` | Same SCI source with the earlier v0.23.0 pin selected | Historical upgrade baseline; separate data and environments |
| `hermes-update/main-89488a11` | Upgrade changes and diagnostic history for the exact recorded Hermes snapshot | Source conflicts reconciled; see `UPGRADE_RESOLUTION.md` for actual qualification |

The branches preserve their own history and locked runtime selections. They do not replace or rewrite the existing Agent Scientist repository.

Official Hermes remains external. `distribution/upstream.lock.yaml` records installable release pins, and the installer fetches those sources into a separate push-disabled reference. Hermes history is not merged into the SCI source repository.

`distribution/upgrade-candidates/main-89488a11.json` retains the initial failures and resolved source diagnostics for the exact upstream SHA. The candidate lock now selects that snapshot. Source checkout alone does not replace an already running assembled runtime; rebuild and launch in a separate workspace.

Use a separate clone/workspace for either testing branch; the installed prototype's active source must not be switched under its running processes. Review [upgrade instructions](UPGRADES.md) before building a new pin. No branch has automatic merge or deployment enabled by this change.

**Do not merge baseline branches into main.** They preserve earlier runtime selections for comparison or rollback; merging one can restore an older default, as PR #1 demonstrated.
