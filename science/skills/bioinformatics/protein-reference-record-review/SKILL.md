---
name: protein-reference-record-review
description: "Review public UniProt, PDB, Gene Ontology and domain annotations for human reference proteins."
version: 1.1.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/bioinformatics
    tags: [science, bioinformatics]
  upstream:
    url: https://github.com/google-deepmind/science-skills
    revision: 370f8f33e5bb27dffe8289ea9bdec436686613ce
---

# Protein Reference Record Review

## ToolUniverse lookup

Use enabled `UniProt_get_entry_by_accession` to resolve the reference record and `UniProtIDMap_to_pdb` for its structure links. For additional published annotations, use `QuickGO_annotations_by_gene` with the human UniProtKB accession and `InterPro_get_protein_domains` with the same accession. Inspect each operation's schema before running it. If a required tool is missing, report the missing capability or use an approved source when the task permits it.

## Workflow

1. Resolve the requested reference to its organism, accession, isoform, and entry release. Preserve synonyms and conflicting mappings as separate fields.
2. Match structure chain coverage to the cited sequence record. Separate experimentally resolved regions from predicted or unobserved regions.
3. Record classification, experimental method, coordinate coverage, and limitations with the original entry identifiers. Use the literature skill for primary papers.
4. When function or domains are requested, record the GO term, evidence code, qualifier, and source reference. Keep negated and inferred annotations distinct from experimentally supported evidence. For InterPro, include entry IDs, signature source, and the residue intervals reported for the cited accession. Distinguish domain coverage from experimentally observed PDB residues.

For multiple structures of one reference protein, compare chain coverage, construct differences, experimental method, and method-specific quality flags. Label predicted model confidence separately from experimental quality metrics.

When comparing public receptor structures, keep the documented construct, experimental state, and bound molecules as explicit evidence context.

## Deliverable

Deliver an accession-to-structure crosswalk with evidence, chain coverage, discrepancies, and source links. For annotation requests, include the GO evidence or InterPro intervals separately.

## Sources

- [google-deepmind/science-skills](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/uniprot_database/SKILL.md)
- [google-deepmind/science-skills](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/pdb_database/SKILL.md)
- [DeepMind QuickGO](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/quickgo_database/SKILL.md)
- [DeepMind InterPro](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/interpro_database/SKILL.md)
- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-protein-structural-annotation-pdb/SKILL.md)
- [ToolUniverse protein-structure-retrieval](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-protein-structure-retrieval/SKILL.md)
- [ToolUniverse gpcr-structural-pharmacology](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-gpcr-structural-pharmacology/SKILL.md)
