---
name: compound-assay-data-review
description: "Curate public small-molecule bioactivity records for comparable assay evidence."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/chemistry
    tags: [science, chemistry]
  upstream:
    url: https://github.com/google-deepmind/science-skills
    revision: 370f8f33e5bb27dffe8289ea9bdec436686613ce
---

# Compound Assay Data Review

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `ChEMBL_get_molecule`, `PubChemBioAssay_get_assay_summary` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve compound and target identifiers and preserve the source structure or salt form. Use the existing RDKit skill if structural normalization is needed.
2. Keep measured and predicted values distinct. Preserve endpoints, units, censoring qualifiers, assay format, organism, and target assignment confidence. Never equate different endpoint types.
3. Group comparable assays, trace repeated entries to their source publications, and keep both original and normalized values with transformation provenance.

Verify exact stereochemistry or salt form whenever it changes the compound identity. For concentration-response measurements, preserve whether a potency value was observed or fitted and include reported curve quality or uncertainty. Store predictions with model version and applicability context.

For compound screening reports, attach source, measured endpoint, and assay design to each result before comparing compound records.

## Deliverable

Deliver a deduplicated evidence table with assay IDs, comparability notes, unit conversions, and excluded records.

## Sources

- [google-deepmind/science-skills](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/chembl_database/SKILL.md)
- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-drug-research/SKILL.md)
- [ToolUniverse chemical-compound-retrieval](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-chemical-compound-retrieval/SKILL.md)
- [ToolUniverse dose-response](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-dose-response/SKILL.md)
- [ToolUniverse admet-prediction](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-admet-prediction/SKILL.md)
- [ToolUniverse small-molecule-discovery](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-small-molecule-discovery/SKILL.md)
