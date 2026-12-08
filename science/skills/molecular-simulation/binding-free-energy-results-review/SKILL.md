---
name: binding-free-energy-results-review
description: "Review completed binding free-energy calculations for uncertainty and consistency."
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

# Binding Free Energy Results Review

## Workflow

1. Check sign convention, units, reference compound or state, and correspondence between calculation labels and the supplied molecule identifiers.
2. Review replicate agreement, reported overlap or convergence diagnostics, and cycle closure when an applicable network is available.
3. Identify comparisons whose reported uncertainty, sampling, or experimental conditions materially change interpretation.

## Deliverable

Deliver a ranked or grouped result table with uncertainty and a record of comparisons excluded from interpretation.

## Sources

- [K-Dense-AI/drug-discovery-agent-skills](https://github.com/K-Dense-AI/drug-discovery-agent-skills/blob/f350656f5c948065175dbca69ad520bc87c42cf2/skills/free-energy-perturbation/SKILL.md)
