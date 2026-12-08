---
name: natural-product-annotation-review
description: "Compare candidate identities for supplied natural-product spectra and literature records."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/mass-spectrometry
    tags: [science, mass-spectrometry]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Natural Product Annotation Review

## Inputs and dependencies

Supplied spectral evidence and reported annotations. MatchMS is optional for spectrum processing.

## Workflow

1. Verify acquisition metadata and the reported mass or spectral evidence. Record library source, precursor assignment, and matching context.
2. Separate class-level or formula matches from confirmed structure. Use MatchMS for spectrum processing when appropriate.
3. Preserve unresolved isomers and distinguish evidence associated with the supplied data from public annotations.

## Deliverable

A cited candidate identity table with evidence levels, original identifiers, and unresolved alternatives.

## Sources

- [ToolUniverse natural-product-dereplication](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-natural-product-dereplication/SKILL.md)
