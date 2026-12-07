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
| Route proposer | 0.7.0 | Standalone private specialist plus the approved Main workflow integration | #116 + #123 |
| Transcriptomics | 1.0.0 | Standalone analyst for supplied expression data; descriptive CSV fixtures verified | #128 |

The original promoted packages except route-proposer come from promotion commit
`1aad9f2a05226657da83bbaa41843eadf1944d01`. Route-proposer uses the complete
`26ef44e43c58d01c6e09b6ca83fbf46e397994ab` result, replacing 0.6.0. Its support
plugin remains pinned to `d6da0f7f65e98cf46f77cca184b32ed0a70a4dde` in the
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
- The legacy `sci_requires` minimum on postrun/route is adapted to this prototype's independent
  distribution version, `>=0.0.1`; the original requirement remains in the source lock.

Antibody workers retain research/planning/review duties. Main owns scientific execution.
Enzyme roles and the postrun reviewer retain their read-only tools. No scientific scope was
expanded by importing their source files.

## Route-proposer integration

The installer reviews the combined Main workflow once and retains unfinished private setup.
It scans the pinned plugin after applying the distribution's recorded
[host adapter](../science/integrations/hermes/cli_layer/data/retrosynthesis-v0.7.patch).
Native PM publication and capability consent remain in use. The adapter changes host
imports and subprocess scoping; its original chemistry, graph, evidence and receipt
validation remain in the external plugin.

RDKit, jsonschema and the plugin's MCP 2.0 SDK are prepared by PM in an isolated backend.
The Hermes host keeps its own MCP version. The native child helper and public Boltzmann
server use the installed host interpreter. No separate LLM login or copied model key is
needed. Main needs its owning profile's Boltzmann authorization.

Main receives `start_retrosynthesis_workflow` and `retrosynthesis_workflow_status`; the
specialist receives only its five reviewed primitives. Main's active model/provider is
captured per workflow. The original controller runs the model search and independent
proposer together, retains completed verified rounds, and stops the pending proposer
round when search ends. Accepted scientific IDs and receipts survive failures. Unknown
submission outcomes are reconciled before retry; local cancellation does not assert that
a remote job was cancelled.

An independent existing Main plugin configuration is preserved instead of overwritten.
The package's declared platform remains Linux amd64; catalog presence does not claim
Windows or macOS compatibility for that external workflow.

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
python distribution/scripts/test.py candidate --files \
  test_scientific_migrated_catalog.py test_scientific_migrated_execution.py \
  test_scientific_migrated_handoffs.py test_scientific_migrated_route.py \
  test_scientific_migrated_route_execution.py test_scientific_route_transport.py \
  test_scientific_transcriptomics.py
```

Repeat with `baseline`. The support source preparation fetches the exact public pin;
controlled tests themselves do not call external services.
