# Package a team

Prepare one package per specialist using the starter. For example:

```text
science/subagent-catalog/table-team/
science/subagent-catalog/table-reader/
science/subagent-catalog/table-auditor/
```

In the lead's complete manifest, set:

```yaml
schema_version: 2
id: table-team
name: table-team
display_name: Table review team
entrypoint: true
tools: [sci_specialist_run]
children:
  - role: reader
    package: table-reader
    version: '>=1,<2'
  - role: auditor
    package: table-auditor
    version: '>=1,<2'
limits:
  max_iterations: 30
  timeout_seconds: 0
```

Its instructions can reference `{{child.reader}}` and `{{child.auditor}}`; installation
resolves their actual local names. Pass the reader's exact returned `report_artifacts`
to the auditor with the specialist dispatcher's `artifacts` argument. Paths mentioned
only in prose do not grant file access.

Children may declare their own descendants. Shared children are resolved once and can
be reused by compatible installed teams. Leave `entrypoint` absent to hide a referenced
worker from the normal catalog, or set it true if independently useful. The full catalog
remains available through Show all packages. Every package needs its own fixtures; the
lead also needs a complete task test. Version ranges must accept the reviewed catalog's
child versions, and the graph must not contain cycles.

Install the lead once. Review its combined requirements; there is no manual child
creation or separate save questionnaire for each worker. Private integration access
remains specific to each worker. Explicit deadlines are retained; timeout zero means
no total deadline, while cancellation and iteration limits remain available.
