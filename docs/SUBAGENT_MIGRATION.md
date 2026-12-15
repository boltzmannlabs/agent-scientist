# Migrated specialist contributions

The distribution includes 18 complete packages, presented as eight catalog entry points.
QA #112 is excluded. Package IDs, contributor authorship, versions, licenses, supporting
files and scientific output contracts are retained.

| Catalog entry | Version | Installed roles | Source |
|---|---|---:|---|
| RNA agent | 1.2.0 | Coordinator, siRNA designer 1.3.0, gRNA designer 1.6.0, model discovery 1.1.1, model execution 1.0.0 | #113 / #124 |
| Antibody specialist | 1.0.0 | Lead, coordinator, five research/review workers | #117 / #124 |
| Enzyme method | 1.1.0 | Standalone read-only method selection | #118 / #124 |
| Enzyme recovery | 1.1.0 | Standalone read-only recovery advice | #118 / #124 |
| Enzyme evaluator | 1.1.0 | Standalone read-only evaluation | #118 / #124 |
| Postrun workflow reviewer | 0.3.0 | Standalone read-only reviewer; automatic eligibility from #120 | #119 + #120 / #124 |
| Route proposer | 0.8.0 | Standalone specialist with its five private tools and the Boltzmann job tools | #116 + #123 + #139 |
| Transcriptomics | 1.0.0 | Standalone analyst for supplied expression data; descriptive CSV fixtures verified | #128 |

The original promoted packages except route-proposer come from promotion commit
`1aad9f2a05226657da83bbaa41843eadf1944d01`. Route-proposer uses the complete
`4cde760be88c819ad86bc53be0aae421b4a57359` result (PR #139), replacing 0.7.0. Its support
plugin is pinned to `fad2592691344ffe0b2ab9ef9c4131f5a7633e9d` in the
[original repository](https://github.com/krish-200212/retrosynthesis-specialists).

Transcriptomics comes directly from PR #128 head
`e085b8845524fcb8f9353e8f06325bda1a0402e5`, explicitly selected for this migration
while the old repository PR remains unmerged. Its ten complete source files, author
Saneeya Kalangutkar, MIT license, 1.0.0 identity, automatic matching and 30-minute
limit are preserved. The original validation evidence remains historical.

The two synthetic fixtures check descriptive CSV counts and output-file consistency.
They do not verify differential expression, clustering, annotation, spatial methods or
optional scientific libraries. Installation requires an approved Python 3.12+ executable;
no Boltzmann authorization, private service, child team or extra scientific library is
required for these stdlib-only fixtures. The existing shared program verifier checks
numeric version requirements, not merely the `Python 3.` marker; older saved bindings
are rechecked during setup review. Saved conversation prompts/tools remain frozen.

[package-sources.lock.json](../distribution/package-sources.lock.json) records each original
manifest, original file hashes and the changed host-adaptation file hashes. The changes are host adaptations, not new scientific
package versions. Original validation records remain historical; they do not certify this
runtime or a newly configured machine.

A package's recorded identity has to agree with the release snapshot, which is what the catalog
checks compare. When a contributor updates a package, record its entry again at the commit that
carries the new version. The snapshot is regenerated only when it is released
(`validate_subagent_catalog.py --write-snapshot`), so a package ahead of it on a development
branch is noted and its entry is recorded again after that:

```bash
python distribution/scripts/record_package_source.py --check                    # what would fail the catalog test
python distribution/scripts/record_package_source.py <package> --commit <sha>    # record it
python distribution/scripts/record_package_source.py --support-plugin            # after the host adapter changes
```

## Runtime adaptations

- The shipped catalog is read from its sealed release snapshot; helper-script bytecode in
  a build reference copy cannot alter installable package bytes. Custom packages still
  undergo full source validation.
- Parent instructions and manifests use `sci_specialist_run`. Its `task` contains the complete
  goal/context; `artifacts` authorizes exact, hash-verified handoffs. Child names are bound at
  installation, including local renames. Reports return through immediate parents.
- Automatic matching is enabled, retaining review, child grants and action permissions.
- Original supplied file paths are pinned before dispatch. Explicit `execute_code` output paths
  survive stdout clipping and are recorded as artifacts. Recovery retains assignment identity,
  input hashes, accepted job IDs, unknown outcomes and completed outputs. A missing summary
  does not authorize a second submission.
- Optional output schemas use Hermes' existing delegation validator. The postrun operator gate
  still requires a frozen packet, ended baseline and approved evidence/model destination. Its
  decision remains advisory and cannot authorize execution.
- RNA's host schema probes and program binding lookup use the new runtime and owning
  `HERMES_HOME`. Optional prediction software remains optional; its absence must be reported
  for tasks needing it. Original platform declarations, executable constraints, setup recipes
  and explicit time limits remain effective.
- The legacy `sci_requires` minimum on postrun is adapted to this prototype's independent
  distribution version, `>=0.0.1`; the original requirement remains in the source lock.
  Route-proposer's contributor carries the same minimum since 0.8.0.

Antibody workers retain research/planning/review duties. Main owns scientific execution.
Enzyme roles and the postrun reviewer retain their read-only tools. No scientific scope was
expanded by importing their source files.

## Route-proposer integration

The specialist is the entry point: Main dispatches it like any other specialist, and its own
answer carries the full verified routes. The package's manifest still declares
`owner_workflow: true`, a request to hosts that give Main a workflow over the specialist. Agent
Scientist does not provide one: that workflow needs a pipeline deployment this distribution never
configures, and the plugin's own native dispatch targets the legacy runtime.

The installer prepares the pinned plugin for the specialist alone. It scans the plugin after
applying the distribution's recorded
[host adapter](../science/integrations/hermes/cli_layer/data/retrosynthesis-v0.7.patch), which
empties the plugin's own Python dependencies so nothing is installed into the specialist's
environment, and it prepares RDKit, jsonschema and the plugin's MCP 2.0 SDK by PM in an isolated
backend. The Hermes host keeps its own MCP version. Native PM publication and capability consent
remain in use. The plugin's chemistry, graph, evidence and receipt validation remain external.
The preparation belongs to the plugin's source at its reviewed revision; `owner_workflow` plays
no part, and another plugin source or pin is installed without it.

The specialist receives its five reviewed primitives and the Boltzmann job tools. It runs the
model search and the literature retrieval, open-source template routes included, together, and
uses the open-source routes when no Boltzmann account with credits is available. The specialist's
own tools are in its direct tool list rather than behind tool search, where the default model
spent its first turns finding them and wrote a large call as text; the job tools come from the
owning profile as for any specialist. Installing requires the owning profile's Boltzmann toolset;
the job tools use that profile's authorization.

Earlier versions copied the plugin into the owning profile as well, enabled it for Main and bound
it to the specialist. The first load of a profile after that retires what was left: the plugin is
unbound, disabled and removed from Main's tools, and the copy the installer pinned has its entry
module emptied, so that load gets a plugin without tools. The next load, or the next install of
the package, deletes that copy. The specialist's own private copy is not touched.

The package's declared platform remains Linux amd64; catalog presence does not claim Windows or
macOS compatibility.

## Use and verify

```text
/subagent catalog
/subagent package install catalog:antibody-specialist --name antibody
/subagent package install catalog:route-proposer --name route-proposer
/subagent package resume route-proposer
/new
/subagent run antibody <complete assignment and approved evidence>
```

Review grouped requirements and complete private setup where needed. New definitions and
tools affect new conversations; current prompts and tools remain frozen. Private programs,
connections, credentials, caches and artifacts stay with the owning profile/specialist.

Fresh migration checks use temporary profile homes, native installation/delegation, controlled
model/service responses and actual local code/artifact I/O. These checks do not establish
live model quality, scientific validity, remote job execution or availability of optional
prediction software. No production scientific jobs are part of migration acceptance.

```bash
python distribution/scripts/prepare_subagent_checks.py --backend --runtime candidate
python distribution/scripts/validate_subagent_catalog.py --runtime candidate --check-snapshot
python distribution/scripts/record_package_source.py --check
python distribution/scripts/test.py candidate --files \
  test_scientific_migrated_catalog.py test_scientific_migrated_execution.py \
  test_scientific_migrated_handoffs.py test_scientific_migrated_route.py \
  test_scientific_migrated_route_execution.py test_scientific_main_workflow_retired.py \
  test_scientific_specialist_private_tools.py test_scientific_route_transport.py \
  test_scientific_transcriptomics.py
```

Repeat with `baseline`. The support source preparation fetches the exact public pin;
controlled tests themselves do not call external services.
