# SCI repository branches

This branch structure belongs only to `boltzmannlabs/sci_test`.

| Branch | Purpose | Qualification |
| --- | --- | --- |
| `main` | Current pinned prototype: Hermes v0.23.1 plus SCI | Existing controlled qualification; production acceptance gates remain open |
| `dev` | SCI feature and maintenance development, starting from main | Each change needs its own checks before merging |
| `baseline/hermes-v0.23.0` | Same SCI source with the earlier v0.23.0 pin selected | Historical upgrade baseline; separate data and environments |
| `hermes-update/main-89488a11` | Work-in-progress upgrade to the exact recorded unreleased Hermes snapshot | Blocked: three merge conflicts and one additional patch failure |

The baseline and upgrade branches start from the same reviewed SCI commit. They do not replace or rewrite the existing Agent Scientist repository.

Official Hermes remains external. `distribution/upstream.lock.yaml` records installable release pins, and the installer fetches those sources into a separate push-disabled reference. Hermes history is not merged into the SCI source repository.

On the update branch, `distribution/upgrade-candidates/main-89488a11.json` records the proposed exact upstream SHA and pending work. The approved install lock intentionally stays on v0.23.1 until the upgrade has been reconciled and qualified. Merely checking out this WIP branch does not activate the proposed runtime.

Use a separate clone/workspace for either testing branch; the installed prototype's active source must not be switched under its running processes. Review [upgrade instructions](UPGRADES.md) before building a new pin. No branch has automatic merge or deployment enabled by this change.
