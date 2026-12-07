---
name: clinical-trial-registry-review
description: "Retrieve and compare public trial records by study identifiers, status, design, and endpoints."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/clinical-research
    tags: [science, clinical-research]
  upstream:
    url: https://github.com/google-deepmind/science-skills
    revision: 370f8f33e5bb27dffe8289ea9bdec436686613ce
---

# Clinical Trial Registry Review

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `search_clinical_trials`, `get_clinical_trial_status_and_dates` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Define research scope with condition, intervention, geography, or dates as applicable. Find available registry operations and verify each selected record by its stable registration identifier.
2. Extract registry status and update date, phase and design, planned or actual enrollment, outcomes as registered, and whether results are posted. Keep posted results, linked publications, and registry plans distinguishable.
3. When requested, summarize published eligibility criteria as written, preserving exceptions and missing entries. Protect private inputs and keep the analysis at the study level.

## Deliverable

Deliver a cited study comparison with the search date, exact IDs, study status, primary outcomes, and limitations.

## Sources

- [google-deepmind/science-skills](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/clinical_trials_database/SKILL.md)
- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-clinical-trial-matching/SKILL.md)
