---
name: chemical-hazard-evidence
description: "Check published chemical hazard classifications and resolve conflicting safety records."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/chemistry
    tags: [science, chemistry]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Chemical Hazard Evidence

## Workflow

1. Verify compound identifiers and formulation, including concentration when a record concerns a mixture.
2. Retrieve public hazard classifications and safety data sheets from authorized sources. Record the issuer, jurisdiction, revision, and any formulation assumptions.
3. Trace disagreements to different classification schemes, mixtures, or source revisions. Flag missing fields and unresolved conflicts for the responsible lab safety reviewer.

For published toxicology evidence, record population or assay context, endpoint, source, and observation window. Preserve the source’s evidence category and keep qualitative hazard classifications separate from measured outcomes.

## Deliverable

Deliver a cited record comparison with substance identifiers, classification scope, and unresolved discrepancies.

## Sources

- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-chemical-safety/SKILL.md)
- [google-deepmind/science-skills](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/pubchem_database/SKILL.md)
- [ToolUniverse research workflow reference](https://github.com/mims-harvard/ToolUniverse/tree/9b8381515637f7e6724fd698442adf0571b604f9)
