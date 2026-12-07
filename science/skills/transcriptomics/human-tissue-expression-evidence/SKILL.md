---
name: human-tissue-expression-evidence
description: "Compare published aggregate human tissue RNA expression and protein staining evidence for a reference gene."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/transcriptomics
    tags: [science, transcriptomics, expression]
  upstream:
    url: https://github.com/google-deepmind/science-skills
    revision: 370f8f33e5bb27dffe8289ea9bdec436686613ce
---

# Human Tissue Expression Evidence

Use this workflow for reference tissue expression of a human gene. Use public aggregate evidence or results supplied by the user.

## ToolUniverse lookup

- Use `GTEx_get_median_gene_expression` for tissue-level RNA medians. Verify the gene identifier, GTEx release, and tissue site IDs using the current tool schema and response.
- Use `HPA_get_comprehensive_gene_details_by_ensembl_id` with the versionless Ensembl gene ID. Request expression and set `include_images` and `include_antibodies` to false for a table-only comparison. Use the reported `tissue_expression` values for protein staining, subject to their stated evidence.
- Discover the enabled operations and inspect their schemas before calling. Search for HPA gene details if the runtime abbreviated the tool name. If one source is unavailable, identify the missing source and report the evidence retrieved from the other.

## Workflow

1. Confirm the gene symbol and reference ID. Keep the returned reference ID and release for each dataset.
2. Match tissue labels only at the same anatomical level. Preserve unmatched regions, distinct subregions, and multiple staining observations.
3. Report GTEx RNA in TPM and HPA protein staining in its published categories. Keep missing rows, values reported as zero, and staining reported as not detected distinct. Interpret disagreement in context of the different assays and samples.

## Deliverable

Return a tissue-by-source table with the reference identifier, result, units or staining category, release when available, and source links.

## Sources

- [DeepMind GTEx workflow](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/gtex_database/SKILL.md)
- [DeepMind Human Protein Atlas workflow](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/human_protein_atlas_database/SKILL.md)
