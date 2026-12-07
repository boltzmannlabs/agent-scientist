---
name: molecular-trajectory-analysis
description: "Analyze results from an existing molecular dynamics trajectory and matched topology."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/molecular-simulation
    tags: [science, molecular-simulation]
  upstream:
    url: https://github.com/K-Dense-AI/drug-discovery-agent-skills
    revision: f350656f5c948065175dbca69ad520bc87c42cf2
---

# Molecular Trajectory Analysis

## Workflow

1. Check topology/trajectory atom identity and order, frame interval, units, periodic boundary handling, and representative analysis groups.
2. Apply task-appropriate alignment or whole-molecule handling before calculating requested quantities such as RMSD, RMSF, or contact persistence. Document the reference frame and selection.
3. Check replicate agreement, changes across time windows, and missing frames. A stable single metric does not establish convergence or experimental binding.

Separate directly measured trajectory summaries from interpretations of the physical mechanism. Confirm reported units and observable definitions before comparing an existing simulation with a publication.

## Deliverable

Deliver a methods record, trajectory plots or tables, and limitations. Use the existing Boltzmann workflow for a separately requested simulation.

## Sources

- [K-Dense-AI/drug-discovery-agent-skills](https://github.com/K-Dense-AI/drug-discovery-agent-skills/blob/f350656f5c948065175dbca69ad520bc87c42cf2/skills/molecular-dynamics/SKILL.md)
- [ToolUniverse computational-biophysics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-computational-biophysics/SKILL.md)
