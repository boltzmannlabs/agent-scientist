# Contribute a specialist or team

**Create and test in SCI → prepare a portable package → PR to dev → test merged dev
→ tell maintainers → reviewed promotion to main and release.**

There is no evidence-only follow-up PR, exact-commit receipt requirement, automatic
merge, or package-export wizard. Submit corrective changes when a test finds a problem.
The SCI main profile and the Git main branch are different things.

## Prepare

Start a contribution branch from dev, in a separate checkout. Keep your working SCI
profiles and conversations unchanged. Copy [the starter](../templates/subagent/README.md)
to `science/subagent-catalog/<package-id>/`. Translate your tested specialist's
instructions, capabilities and child relationships into the manifest; do not copy
its private directory. See [the package format](../../docs/SUBAGENT_PACKAGES.md) and
[the team example](../templates/subagent-hierarchy.md).

```text
science/subagent-catalog/<package-id>/
  manifest.yaml
  instructions.md
  README.md
  skills/<skill>/SKILL.md       # include supporting resources when needed
  references/                  # optional, redistributable resources
  tests/input.csv
  tests/expected.json
  tests/validation.json        # actual local checks, never invented results
```

Use one package per specialist, including children. Children keep independent IDs
and versions. The normal catalog shows unreferenced packages as entry points;
`entrypoint: true` also exposes a reusable child independently. `entrypoint: false`
keeps an internal package out of the normal view. Show all packages remains available.
`display_name` provides a readable label without changing stable package identities.

Include author/license information, requirements, external destinations, permissions,
costs, supported platforms and limitations. Include synthetic or approved fixtures.
Never include credentials, authorization receipts, chats, memory, private datasets,
absolute machine paths, environments or installed software. Reference maintained
Boltzmann modules rather than copying the connector. Do not submit generated locks
or the shared catalog snapshot as part of an ordinary package PR.

## Test the package

Use the new distribution's launcher with a disposable state set, not a global SCI
installation. Build the chosen pinned runtime through PM if it is not already built:

```bash
python3 distribution/scripts/bootstrap.py
python3 distribution/scripts/build.py candidate
./bin/sci-prototype --state-set package-test --cli
```

Configure your own test model and required services through supported setup. In SCI:

```text
/subagent package install /absolute/checkout/science/subagent-catalog/my-team
/new
/subagent run my-team Inspect /absolute/path/to/approved-fixture.csv
```

Choose the destination profile, review the full team and requirements, complete any
private setup, then finish once. Children are prepared automatically. Repeated
owning-profile tool requirements appear together; private connections retain their
individual permissions and authentication. Missing setup leaves the team disabled:

```text
/subagent package resume my-team
```

Complete the shared requirement once in that profile, then resume the lead. Completed
preparation is reused. Cancellation retains preparation without publishing it, and
an unfinished update preserves the working installation. No active conversation's
prompt or tool snapshot is rebuilt; start `/new` to use saved changes.

Inspect real outputs, permissions, missing-input/setup behavior and cancellation.
For teams verify actual nested runs and result/artifact handoffs. Test a renamed
installation and profiles A → B → A. MCP discovery alone is not proof of business
execution. Record only checks actually performed in `tests/validation.json`:

```json
{
  "package_id": "my-team",
  "package_version": "1.0.0",
  "local": {
    "status": "passed",
    "environment": "Actual SCI/runtime version, OS, backend, model and integrations",
    "checks": ["Actual observed checks and fixture results"]
  }
}
```

An existing `integrated` section may remain pending; it is optional supporting data.

## Submit and release

Commit only your package folders and necessary related changes. Open a PR to **dev**
using the specialist PR template. Catalog validation checks source, portability,
child/version relationships and local test descriptions without executing contributed
code. Separate CI steps run selected package fixture tests and controlled regressions
on both pinned Hermes runtimes. Production API keys are not supplied.

After merge, test the merged dev build and report results in the existing PR or to
the maintainer. No extra evidence PR is needed. Maintainers review the tested package
versions and promote the approved changes to main. Substantive package changes bump
the package version; evidence-only corrections do not.

Maintainers generate and check the release snapshot on the promotion checkout:

```bash
python3 distribution/scripts/validate_subagent_catalog.py --write-snapshot
python3 distribution/scripts/validate_subagent_catalog.py --check-snapshot
```

The workflow also checks snapshot freshness for PRs to main. Configure the two
`Specialist package acceptance` runtime checks and review requirements in GitHub if
branch protection is wanted; repository files do not change remote protections.

SCI releases distribute the catalog as inert data. Recipients choose `/subagent catalog`,
review and install the lead, and use their own profile credentials. Merging or updating
SCI never silently installs a team, grants access, or overwrites local customizations.

## Included contributions

The release includes RNA and antibody teams, three enzyme specialists, the postrun
workflow reviewer 0.3.0, route-proposer 0.7.0 and transcriptomics 1.0.0 from PR #128. See the
[migration guide](../../docs/SUBAGENT_MIGRATION.md) for exact source commits, preserved
contracts, platform/setup requirements and fresh verification scope. Original package
validation records are historical evidence, not live tests of this distribution.
