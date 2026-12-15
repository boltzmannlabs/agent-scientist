# Portable specialist packages

Read [the contribution process](../science/subagent-catalog/README.md) for authoring,
PR review and release. A saved definition export is not a complete package.

## Recipient commands

```text
/subagent catalog [search]
/subagent package install <folder|zip|catalog:id> [--profile main|name] [--name local-name]
/subagent package resume <local-name>
/subagent package updates
/subagent package update <local-name> [folder|zip|catalog:id]
```

The catalog shows standalone specialists and team leads. View team shows the hierarchy,
roles, purposes and grouped requirements. Reusable workers may opt into independent
listing; Show all packages includes internal workers. The installer uses the selected
profile, prepares declared descendants in dependency order, and asks once to finish.
Private setup prompts remain when authentication or permissions differ.

Unfinished installations retain sources and completed setup under the owning home:

```text
subagents/<local-name>.json
subagent-data/<extension-id>/
subagent-installations/<installation-id>/setup.json
```

Preparation records are atomic and private. Complete setup rechecks current tool
availability, reuses reviewed setup and revalidates children before parents. It never
silently changes the profile's provider. A failed update preserves the working team.
Approved downloads, credentials and source generations can remain after cancellation;
no automatic uninstall of shared programs or private setup is performed.

Managed workers show their owning team. Leaves show No child agents. For unfinished
packages, saving local text edits keeps them disabled; Complete team setup finishes
installation. Local customizations and managed package updates are distinct operations.

## Manifest

Required fields: `schema_version`, `id`, `name`, `version`, `authors`, `license`,
`description`, `sci_requires`, `instructions`, `output`, `tools`, `skills`,
`dependencies`, `references`, `limits`, `platforms`, `fixtures`.

Optional fields: `display_name`, `entrypoint`, `automatic`, `children`, `skill_files`,
`unresolved`. Use schema v2 for teams and timeout zero. V1 packages remain readable.
`automatic` is enabled on installation; this never bypasses permission or action review.
`unresolved` identifies an unfinished authoring draft, not an installable release.

- IDs and suggested local names are stable lowercase names. Versions use quoted
  package versions; `sci_requires` is a distribution-version requirement.
- `display_name` is a readable label. Without `entrypoint`, unreferenced packages are
  listed and referenced workers are internal. Explicit true lists a reusable worker;
  false hides it from the entry-point view without removing it from the full catalog.
- `instructions` is a relative file. `output` describes actual expected deliverables.
- `tools` contains exact names, including `sci_specialist_run` for team leads and
  `mcp:<dependency-id>/<raw-tool-name>` for declared private MCP tools.
- Skills use `{id, kind: existing}` or `{id, kind: package, path: skills/name}`.
  Include the complete SKILL.md folder and required resources. Optional `sha256`
  requests an exact skill revision. `skill_files` selects maintained skill modules.
- `children` is a list of `{role, package, version}` entries. The installer resolves
  sibling packages or the reviewed release catalog, checks compatible versions and
  cycles, and grants only those children. Shared children do not broaden permissions.
- Limits contain `max_iterations` and `timeout_seconds`; zero timeout in v2 means no
  total deadline. Explicit package deadlines remain effective.
- Platforms use `any`, OS names, or architecture keys such as `linux-amd64`.
- Fixtures contain relative `input` and JSON `expected` paths, optionally `description`.
  Validators inspect them as data; contributor scripts are never run by catalog checks.

## Connections and dependencies

Declare `id`, `kind` and optional `optional: true`. The existing reviewed setup paths
prepare dependencies before skills and instructions. Requirements are not usable merely
because they appear in a manifest. Missing required setup keeps the package disabled.

| Kind | Fields and behavior |
|---|---|
| `mcp` | `config` template and nonempty exact `tools` allowlist. Review an existing connection or create a private one; verify handshake/discovery. No wildcard grant. |
| `plugin` | Public HTTPS `source`, full 40-character `revision`, selected `tools`/`skills`. Existing scanning and PM dependency admission apply. |
| `program` | `version`, `version_args`, `version_contains`; optional per-platform `artifacts` with HTTPS URL, SHA-256, format and relative executable. Review executable/version verification separately. Local backend required. |
| `boltzmann` | Maintained `modules` paths and optional `contract_sha256`. Recipient authorization is required. Module instructions do not grant access or limit workflows by themselves. |

Credential values use `${VARIABLE}` references. Never embed a secret. MCP local
executables reference a declared program. Templates can use `{{workspace}}`,
`{{program.id}}`, `{{program.id.dir}}`, `{{resource.relative/path}}`,
`{{tool.dependency.raw_tool}}` and `{{child.role}}`.

For example, an MCP dependency can declare:

```yaml
dependencies:
  - id: papers
    kind: mcp
    config:
      url: https://example.org/mcp
      headers:
        Authorization: 'Bearer ${PAPERS_API_KEY}'
    tools: [search_papers]
tools: ['mcp:papers/search_papers']
```

This is a format example, not a tested public service. MCP selection in specialist
creation/editing also supports existing profile connections through Edit skills/tools
and MCPs. Private connections remain scoped to the specialist. Profile web search and
extraction are default selectable capabilities when actually enabled and available;
explicit disables still apply. Package manifests grant only their declared tools.

## References, isolation and updates

References contain exactly one relative `path` or public HTTPS `url`, plus `label`,
`license`, optional `required`, and optional `mode: original`. Resource reading/model
transmission requires review. Original mode keeps a location instead of preloading
contents; large reference libraries are read on demand.

Profiles retain separate credentials, private registries and preparation records.
The active conversation's tools and prompt stay frozen; use `/new` for saved changes.
Local-file boundaries and verified artifact handoffs remain enforced. Plugins and local
MCP programs run code with host access; checksums do not establish publisher trust.
Scientific correctness and service execution require separate testing.

Substantive published package changes need a higher version; evidence-only corrections
do not. Managed updates show new requirements and preserve local customizations rather
than silently replacing them. Maintainers generate the embedded release snapshot;
users never need to produce integrity files or submit evidence-only follow-up PRs.

The [migration guide](SUBAGENT_MIGRATION.md) lists the contributed packages, exact sources,
host adaptations and scientific/setup boundaries. A package's plugin is installed into its
specialist's private home. One whose tools need host preparation has a reviewed module keyed by
its source and exact revision (today only Route-proposer's dependency), so another plugin source
or pin is installed without that preparation. `owner_workflow` in a dependency is accepted and not
acted upon: Agent Scientist makes the specialist the entry point.
