# ToolUniverse skill compatibility

This table covers SCI scientific skills with ToolUniverse provenance and the DeepMind tissue-expression workflow that also uses this connector. SCI’s managed setup installs ToolUniverse 1.5.7.

The standard scientific catalog has 105 skills. The managed ToolUniverse MCP supports 36 lookup workflows with 72 individually callable operations. The [operation manifest](../science/boltzmann/tooluniverse-research.json) maps each lookup workflow to its operations. The 37 input-led workflows with ToolUniverse provenance can work from supplied evidence and the local software listed for each workflow.

A skill and its source link provide instructions. Tool access comes from the owning profile's explicit MCP selection. SCI's managed server publishes the reviewed read-only operations with their ToolUniverse input schemas. The profile's selected operation names determine which tools the model can call. Each supporting service can still have its own availability, credential, and rate limits.

To add ToolUniverse, use `/capabilities` in an existing profile or select it during `/create_profile`. Approve the managed setup and discovery, then select individual operations or use **Select all**. For a saved connection, use `/update_profile`, edit its MCP connections, and choose **Reconnect and edit tools** to review newly available operations. Review and save the selection, then start a new conversation with `/new`.

| SCI skill | Required input or ToolUniverse 1.5.7 catalog anchors |
| --- | --- |
| [`biopython`](../science/skills/bioinformatics/biopython/SKILL.md) | Supplied sequence files or established public reference records. Biopython is needed for local parsing and analysis. |
| [`bulk-rna-count-qc`](../science/skills/transcriptomics/bulk-rna-count-qc/SKILL.md) | Provided count matrix and sample metadata. |
| [`cell-line-reference-review`](../science/skills/bioinformatics/cell-line-reference-review/SKILL.md) | `cellosaurus_search_cell_lines`, `cellosaurus_get_cell_line_info` |
| [`chemical-hazard-evidence`](../science/skills/chemistry/chemical-hazard-evidence/SKILL.md) | Published safety data sheets or primary regulator records supplied or accessed through the approved lookup route. |
| [`clinical-analysis-dataset-qc`](../science/skills/clinical-research/clinical-analysis-dataset-qc/SKILL.md) | Authorized analysis datasets and specifications. Local R is optional for execution. |
| [`clinical-guideline-provenance-review`](../science/skills/clinical-research/clinical-guideline-provenance-review/SKILL.md) | `MAGICapp_list_guidelines`, `MAGICapp_get_guideline` |
| [`clinical-risk-model-evidence-review`](../science/skills/clinical-research/clinical-risk-model-evidence-review/SKILL.md) | Published model validation reports and cohort-level metrics. |
| [`clinical-terminology-crosswalk`](../science/skills/clinical-research/clinical-terminology-crosswalk/SKILL.md) | `RxTerms_search_drugs`, `HealthConditions_search`, `ols_search_terms`, `ols_get_term_info`, `ols_get_term_xrefs` |
| [`clinical-trial-protocol-review`](../science/skills/clinical-research/clinical-trial-protocol-review/SKILL.md) | Provided protocol and publication or registry record, when available. |
| [`clinical-trial-registry-review`](../science/skills/clinical-research/clinical-trial-registry-review/SKILL.md) | `search_clinical_trials`, `get_clinical_trial_status_and_dates` |
| [`compound-assay-data-review`](../science/skills/chemistry/compound-assay-data-review/SKILL.md) | `ChEMBL_get_molecule`, `PubChemBioAssay_get_assay_summary` |
| [`curated-pathway-evidence-review`](../science/skills/bioinformatics/curated-pathway-evidence-review/SKILL.md) | `ReactomeContent_search`, `PathwayCommons_get_pathway` |
| [`diagnostic-accuracy-evidence-review`](../science/skills/clinical-research/diagnostic-accuracy-evidence-review/SKILL.md) | Published accuracy studies and study-level denominators. |
| [`drug-combination-assay-review`](../science/skills/drug-discovery/drug-combination-assay-review/SKILL.md) | Published assay reports and comparator or response summaries. |
| [`drug-regulatory-history`](../science/skills/drug-discovery/drug-regulatory-history/SKILL.md) | `OpenFDA_search_drug_approvals`, `OpenFDA_get_approval_history` |
| [`drug-repurposing-evidence-review`](../science/skills/drug-discovery/drug-repurposing-evidence-review/SKILL.md) | `ChEMBL_get_molecule`, `search_clinical_trials` |
| [`drug-safety-evidence-review`](../science/skills/drug-discovery/drug-safety-evidence-review/SKILL.md) | `OpenFDA_search_drug_events`, `FDA_get_drug_label` |
| [`drug-target-evidence-review`](../science/skills/drug-discovery/drug-target-evidence-review/SKILL.md) | `OpenTargets_get_graphql_schema`, `OpenTargets_query_graphql` |
| [`epigenomics-signal-qc`](../science/skills/genomics/epigenomics-signal-qc/SKILL.md) | Existing chromatin QC outputs, coordinate conventions, and matching reference release. |
| [`evidence-meta-analysis-review`](../science/skills/data-analysis/evidence-meta-analysis-review/SKILL.md) | Study effects and reported analyses. Statistical software is optional for review. |
| [`food-composition-evidence-review`](../science/skills/clinical-research/food-composition-evidence-review/SKILL.md) | `FoodDataCentral_search_foods`, `FoodDataCentral_get_food` |
| [`functional-screen-summary-qc`](../science/skills/genomics/functional-screen-summary-qc/SKILL.md) | Provided public study reports or existing gene-level result and QC tables. |
| [`glycan-reference-evidence-review`](../science/skills/bioinformatics/glycan-reference-evidence-review/SKILL.md) | `GlyGen_search_glycans`, `GlyGen_get_glycan` |
| [`human-gwas-evidence-review`](../science/skills/genomics/human-gwas-evidence-review/SKILL.md) | `gwas_search_studies`, `gwas_search_associations` |
| [`human-hla-reference-review`](../science/skills/genomics/human-hla-reference-review/SKILL.md) | `IPD_search_hla_alleles`, `IPD_get_hla_allele` |
| [`human-immunology-study-discovery`](../science/skills/bioinformatics/human-immunology-study-discovery/SKILL.md) | `ImmPort_search_studies`, `PubMed_search_articles` |
| [`human-noncoding-rna-annotation`](../science/skills/transcriptomics/human-noncoding-rna-annotation/SKILL.md) | `RNAcentral_search`, `RNAcentral_get_xrefs_and_pubs` |
| [`human-regulatory-annotation-review`](../science/skills/genomics/human-regulatory-annotation-review/SKILL.md) | `ENCODE_search_annotations`, `Ensembl_get_region_features` |
| [`human-tissue-expression-evidence`](../science/skills/transcriptomics/human-tissue-expression-evidence/SKILL.md) | `GTEx_get_median_gene_expression`, `HPA_get_comprehensive_gene_details_by_ensembl_id` |
| [`human-variant-benchmark-appraisal`](../science/skills/genomics/human-variant-benchmark-appraisal/SKILL.md) | Published benchmark results or supplied aggregate performance tables for human variant datasets. |
| [`human-variant-evidence-review`](../science/skills/genomics/human-variant-evidence-review/SKILL.md) | `ClinVar_search_variants`, `ClinVar_get_variant_details` |
| [`immune-repertoire-summary-qc`](../science/skills/bioinformatics/immune-repertoire-summary-qc/SKILL.md) | Existing cohort reports or summary tables with de-identified sample IDs and aggregate metrics. |
| [`mendelian-randomization-evidence-review`](../science/skills/genomics/mendelian-randomization-evidence-review/SKILL.md) | Published Mendelian randomization studies and sensitivity outputs. |
| [`metabolomics-feature-qc`](../science/skills/mass-spectrometry/metabolomics-feature-qc/SKILL.md) | Feature table, quality controls, and sample and batch metadata. |
| [`model-organism-orthology-review`](../science/skills/bioinformatics/model-organism-orthology-review/SKILL.md) | `EnsemblCompara_get_orthologues`, `MGI_search_genes` |
| [`molecular-trajectory-analysis`](../science/skills/molecular-simulation/molecular-trajectory-analysis/SKILL.md) | Matched topology and trajectory. An approved local trajectory reader is needed for computation. |
| [`multiomics-cohort-integration-review`](../science/skills/bioinformatics/multiomics-cohort-integration-review/SKILL.md) | Matched modality matrices, sample metadata, and local tabular analysis. |
| [`natural-product-annotation-review`](../science/skills/mass-spectrometry/natural-product-annotation-review/SKILL.md) | Supplied spectral evidence and reported annotations. MatchMS is optional for spectrum processing. |
| [`nextflow-workflow-reproducibility`](../science/skills/bioinformatics/nextflow-workflow-reproducibility/SKILL.md) | Optional Nextflow or nf-core runtime for execution. Review of existing run records can run from supplied files. |
| [`observational-study-evidence-review`](../science/skills/clinical-research/observational-study-evidence-review/SKILL.md) | Published study reports or supplied evidence tables. |
| [`organoid-model-reference-review`](../science/skills/bioinformatics/organoid-model-reference-review/SKILL.md) | Provided study papers, repository records, or model descriptions. |
| [`pathway-enrichment`](../science/skills/bioinformatics/pathway-enrichment/SKILL.md) | Input gene sets, reference background, and an approved enrichment backend. |
| [`pharmacogenomic-reference-evidence`](../science/skills/drug-discovery/pharmacogenomic-reference-evidence/SKILL.md) | `PharmGKB_search_drugs`, `PharmGKB_search_genes` |
| [`plant-reference-annotation-review`](../science/skills/agriculture/plant-reference-annotation-review/SKILL.md) | `Planteome_search_annotations`, `PlantReactome_search_pathways` |
| [`population-genetics-reference-review`](../science/skills/genomics/population-genetics-reference-review/SKILL.md) | `dbsnp_get_frequencies`, `EnsemblVar_get_population_frequencies` |
| [`protein-interaction-evidence`](../science/skills/bioinformatics/protein-interaction-evidence/SKILL.md) | `STRING_get_interaction_partners`, `ReactomeInteractors_get_protein_interactors` |
| [`protein-modification-evidence`](../science/skills/bioinformatics/protein-modification-evidence/SKILL.md) | `iPTMnet_search`, `iPTMnet_get_ptm_sites` |
| [`protein-reference-record-review`](../science/skills/bioinformatics/protein-reference-record-review/SKILL.md) | `UniProt_get_entry_by_accession`, `UniProtIDMap_to_pdb`, `QuickGO_annotations_by_gene`, `InterPro_get_protein_domains` |
| [`proteomics-dataset-discovery`](../science/skills/proteomics/proteomics-dataset-discovery/SKILL.md) | `PRIDE_search_proteomics`, `MassIVE_search_datasets` |
| [`proteomics-quantification-qc`](../science/skills/proteomics/proteomics-quantification-qc/SKILL.md) | Provided proteomics quantification tables and acquisition metadata. |
| [`public-brain-atlas-evidence`](../science/skills/bioinformatics/public-brain-atlas-evidence/SKILL.md) | `AllenBrain_search_structures`, `AllenBrain_get_structure` |
| [`public-cancer-cohort-review`](../science/skills/genomics/public-cancer-cohort-review/SKILL.md) | `GDC_list_projects`, `cBioPortal_get_cancer_studies` |
| [`public-cancer-variant-evidence`](../science/skills/genomics/public-cancer-variant-evidence/SKILL.md) | `civic_search_variants`, `civic_get_variant` |
| [`public-expression-dataset-discovery`](../science/skills/transcriptomics/public-expression-dataset-discovery/SKILL.md) | `geo_search_datasets`, `biostudies_search` |
| [`public-life-science-dataset-discovery`](../science/skills/bioinformatics/public-life-science-dataset-discovery/SKILL.md) | `biostudies_search`, `ebi_search_domain` |
| [`public-microbiome-study-qc`](../science/skills/bioinformatics/public-microbiome-study-qc/SKILL.md) | Published community-level summaries or supplied count tables, plus sample metadata. |
| [`public-radiology-dataset-discovery`](../science/skills/clinical-research/public-radiology-dataset-discovery/SKILL.md) | `TCIA_list_collections` |
| [`public-research-funding-discovery`](../science/skills/research/public-research-funding-discovery/SKILL.md) | `NIHReporter_search_projects`, `NIHReporter_get_project` |
| [`public-structural-variant-review`](../science/skills/genomics/public-structural-variant-review/SKILL.md) | Public reference records supplied as inputs or retrieved through an approved source. |
| [`published-protocol-record-review`](../science/skills/research/published-protocol-record-review/SKILL.md) | Supplied public protocol metadata or publication records. |
| [`published-solution-property-review`](../science/skills/chemistry/published-solution-property-review/SKILL.md) | Provided published property tables or reference records for ordinary research solutions. |
| [`rare-disease-gene-evidence-review`](../science/skills/genomics/rare-disease-gene-evidence-review/SKILL.md) | `ClinGen_search_gene_validity`, `Orphanet_get_genes` |
| [`reported-enzyme-kinetics-review`](../science/skills/chemistry/reported-enzyme-kinetics-review/SKILL.md) | Published assay reports for benign enzymes and any matching supplied tables. |
| [`reported-pharmacokinetics-review`](../science/skills/drug-discovery/reported-pharmacokinetics-review/SKILL.md) | Published pharmacokinetic reports, original parameter records, and study context. |
| [`scanpy`](../science/skills/single-cell/scanpy/SKILL.md) | Local Scanpy for analysis, with optional approved scvi-tools for model-based integration. |
| [`scientific-critical-thinking`](../science/skills/research/scientific-critical-thinking/SKILL.md) | Supplied scientific claims, papers, or analysis artifacts. |
| [`scientific-data-workflows`](../science/skills/research/scientific-data-workflows/SKILL.md) | Supplied artifacts or the specific service and authorization requested by the task. |
| [`scientific-literature-search`](../science/skills/research/scientific-literature-search/SKILL.md) | `PubMed_search_articles`, `PubMed_get_article` |
| [`scientific-microscopy-image-qc`](../science/skills/visualization/scientific-microscopy-image-qc/SKILL.md) | Original microscopy images plus available calibration and acquisition metadata. |
| [`sequencing-multiqc-report-review`](../science/skills/bioinformatics/sequencing-multiqc-report-review/SKILL.md) | Existing MultiQC report and source logs. MultiQC is optional for reading an existing report. |
| [`spatial-transcriptomics-qc`](../science/skills/transcriptomics/spatial-transcriptomics-qc/SKILL.md) | Spatial expression matrix, coordinates, and image or masking metadata. |
| [`statistical-analysis`](../science/skills/data-analysis/statistical-analysis/SKILL.md) | Approved local analysis environment when calculations are requested. |
| [`structural-proteomics-evidence-review`](../science/skills/proteomics/structural-proteomics-evidence-review/SKILL.md) | Provided models and published structural proteomics measurements. |
