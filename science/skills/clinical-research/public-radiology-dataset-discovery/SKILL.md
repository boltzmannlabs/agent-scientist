---
name: public-radiology-dataset-discovery
description: "Find public radiology research datasets and verify study, modality, and access metadata."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/clinical-research
    tags: [science, clinical-research]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Public Radiology Dataset Discovery

## Inputs and dependencies

An approved public imaging catalog. Access to individual collections varies by repository and license. Discover and inspect available lookup schemas before querying an enabled connector.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `TCIA_list_collections` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Define research modality, anatomy, study population, metadata and labels needed. Confirm repository and collection version.
2. Verify accession, imaging format, documented de-identification, population coverage, and license or access conditions.
3. Record which sample and series labels are available before proposing reuse. Keep the workflow at collection and metadata level.

## Deliverable

A collection shortlist with access, format, cohort, labels, and reuse limitations.

## Sources

- [ToolUniverse medical-imaging-radiology](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-medical-imaging-radiology/SKILL.md)
