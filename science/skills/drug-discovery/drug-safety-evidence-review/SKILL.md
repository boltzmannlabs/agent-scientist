---
name: drug-safety-evidence-review
description: "Review public drug label, warning, and adverse-event reporting evidence for research."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/drug-discovery
    tags: [science, drug-discovery]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Drug Safety Evidence Review

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `OpenFDA_search_drug_events`, `FDA_get_drug_label` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve active ingredient, formulation, route, jurisdiction, and the requested date window. Handle combination products explicitly.
2. Check regulator-issued labeling and communications separately from spontaneous reports and observational studies. Save source versions and retrieval dates.
3. For reports, document case definition, duplicates, denominators if available, and confounding. Treat reporting signals as hypotheses, and never infer incidence or causality from counts alone.

When comparing reported safety signals, preserve case counts, event coding and database releases. Check for overlapping reporting periods or duplicate records before comparing sources. Compare label statements for interaction evidence and keep adverse-event reports as a distinct source.

## Deliverable

Deliver a source-linked evidence table and limitations for research review. Keep regulatory findings distinct from reported associations and avoid patient recommendations.

## Sources

- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-pharmacovigilance/SKILL.md)
- [google-deepmind/science-skills](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/openfda_database/SKILL.md)
- [ToolUniverse adverse-event-detection](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-adverse-event-detection/SKILL.md)
- [ToolUniverse drug-drug-interaction](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-drug-drug-interaction/SKILL.md)
- [ToolUniverse product-safety-surveillance](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-product-safety-surveillance/SKILL.md)
