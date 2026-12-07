# Scientific skills

Agent Scientist ships 105 skills in its standard scientific bundle, including 70 workflow additions to the original 35. The DeepMind review added human tissue expression evidence and local molecular figure rendering, and extended the existing terminology and protein-reference workflows.

The bundle uses the normal SCI skill picker, skill loader, and profile settings. It is assembled from `science/skills` and seeded through the existing bundled-skill mechanism. Each new skill has one distinct task, a defined deliverable, and source links pinned to a reviewed revision. Existing profile selection and opt-outs control what an active conversation sees.

These additions are original SCI workflow instructions informed by the cited upstream skills. Their source files identify the primary reference and link to supporting references. Runtime execution uses the configured tools and dependencies of the active profile.

## Upstream review

| Primary source | Upstream entrypoints scanned | New SCI skills |
| --- | ---: | ---: |
| [ToolUniverse](https://github.com/mims-harvard/ToolUniverse/tree/9b8381515637f7e6724fd698442adf0571b604f9) | 231 | 56 |
| [DeepMind Science Skills](https://github.com/google-deepmind/science-skills/tree/370f8f33e5bb27dffe8289ea9bdec436686613ce) | 40 | 5 |
| [K-Dense Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills/tree/4c84072e38c381581b8217a314211d24cc20a4d3) | 177 | 2 |
| [K-Dense Drug Discovery Agent Skills](https://github.com/K-Dense-AI/drug-discovery-agent-skills/tree/f350656f5c948065175dbca69ad520bc87c42cf2) | 37 | 2 |
| [GPTomics bioSkills](https://github.com/GPTomics/bioSkills/tree/d91ed3d563019e649dc854c56ccd62551359488a) | 562 | 1 |
| [ClawBio](https://github.com/ClawBio/ClawBio/tree/3edf0a7aaf4bf5dcb4a0b92c0f285c8ae4d00971) | 113 | 1 |
| [R Consortium Pharma Skills](https://github.com/RConsortium/pharma-skills/tree/734a7237e2f1030e0a13af34ffaacc5823793fa5) | 20 | 2 |
| [Aipoch Medical Research Skills](https://github.com/aipoch/medical-research-skills/tree/e12621d6a3bdc8ef2def65d467bcf0590cbf761a) | 605 | 1 |
| [Agentic Awesome Skills](https://github.com/sickn33/agentic-awesome-skills/tree/e4dcf3977b6d1e18a2539f630bd82c2433d283e2) | 3,192 | 0 |

Counts describe the pinned source trees. For ToolUniverse, DeepMind, K-Dense, and Agentic Awesome Skills the count is from their `skills/` directory. Other rows count skill entrypoints across their repositories and may include mirrored entries.

ToolUniverse has one native SCI connector. The SCI bundle maps 130 pinned ToolUniverse entries across 72 workflows, including 56 skills for which ToolUniverse is the primary source. It cites 117 entries at the file level and uses collection-level provenance for narrowed adaptations of other source workflows. The catalog has 61 remote model or tool setup guides. The review prioritized distinct scientific research workflows. Platform-specific setup, backend-specific aliases, overlapping workflow collections, and unrelated domains were excluded from the standard bundle. The installed ToolUniverse version still determines which tools users can discover. The new skills do not assume operation names found only on upstream main.

Agentic Awesome Skills was scanned for relevant additions. Its UniProt workflow duplicates the selected reference-record work and its Assay skill tests web pages. The scientific bundle keeps one primary workflow for each task. Existing K-Dense adaptations retain their provenance and related skills.

SCI's managed ToolUniverse MCP offers 72 individual operations for 36 lookup workflows. Each profile explicitly selects which operations its model can use. The DeepMind additions use ToolUniverse for GTEx, Human Protein Atlas, OLS, QuickGO, and InterPro. Molecular figures use a separate, optional PyMOL environment and local coordinates. See [ToolUniverse skill compatibility](TOOLUNIVERSE_SKILL_COMPATIBILITY.md) and [Molecular Figure Rendering](../science/skills/visualization/molecular-figure-rendering/SKILL.md) for setup.

The [scientific provider directory](SCIENTIFIC_PROVIDERS.md) also offers g:Profiler for Pathway Enrichment and OpenAlex for Scientific Literature Search.

## ToolUniverse overlap decisions

| Upstream themes | Existing SCI owner |
| --- | --- |
| Literature deep research | Scientific Literature Search and Systematic Study Screening |
| Lab exports, data wrangling, and data integration | Scientific Data Workflows |
| Trial design and protocol | Clinical Trial Protocol Review, Clinical Interim Analysis Review, and Statistical Power |
| Safety signals, interaction evidence, and surveillance | Drug Safety Evidence Review |
| Target validation, gene-disease association, and mechanism evidence | Drug Target Evidence Review |
| Compound retrieval, assay curves, and property evidence | Compound Assay Data Review |
| Structure retrieval and annotation | Protein Reference Record Review |
| nf-core pipelines and reproducible execution | Nextflow Workflow Reproducibility |
| Single-cell analysis and batch integration | Scanpy |
| Gene-set enrichment | Pathway Enrichment |
| Statistical modeling | Statistical Analysis |
| Metabolomics annotation and pathway mapping | Metabolomics Feature QC |
| Manuscript and workflow review | Scientific Critical Thinking and Scientific Data Workflows |
| Human GWAS study comparison, fine-mapping, and locus-to-gene evidence | Human GWAS Evidence Review |
| Small, structural, and somatic variant records | Human Variant Evidence Review, Public Structural Variant Review, and Public Cancer Variant Evidence |
| Gene-regulatory, systems-biology, and network pathway evidence | Curated Pathway Evidence Review |
| Risk score and cohort stratification studies | Clinical Risk Model Evidence Review |
| Population reference panel comparisons | Population Genetics Reference Review |
| Published brain atlas and regional findings | Public Brain Atlas Evidence |


## Review of the remaining 43 domain entries

| Decision | Upstream entries |
| --- | ---: |
| Added as distinct SCI workflows | 11 |
| Consolidated into SCI workflows | 10 |
| Routed to an existing workflow | 2 |
| Deferred outside the scientific research scope of this bundle | 20 |

The two existing routes are Boltzmann structure prediction and Rare Disease Gene Evidence Review for public gene–condition records. The 20 deferred entries include 5 outside the research or infrastructure scope and 15 operational or specialist workflows. The 61 remote setup guides and 18 ToolUniverse infrastructure entries were tracked separately from these 43 domain entries.

The new workflows cover public HLA references, immunology study discovery, aggregate immune-repertoire QC, organoid reference records, appraisal of published variant-predictor benchmarks, functional screen summary QC, public radiology dataset discovery, food-composition evidence, protocol provenance, public research funding, and published solution properties.

## Complete SCI scientific bundle

| Domain | Total |
| --- | ---: |
| Agriculture | 5 |
| Bioinformatics | 19 |
| Chemistry | 5 |
| Clinical research | 11 |
| Computing | 1 |
| Data analysis | 6 |
| Drug discovery | 7 |
| Genomics | 15 |
| Mass spectrometry | 3 |
| Mathematics | 2 |
| Molecular simulation | 2 |
| Proteomics | 3 |
| Research methods | 12 |
| Scientific software integration | 1 |
| Single-cell | 2 |
| Transcriptomics | 5 |
| Visualization | 4 |

| Domain | Skill | Primary source | Status |
| --- | --- | --- | --- |
| Agriculture | [`agri-evidence-and-data`](../science/skills/agriculture/agri-evidence-and-data/SKILL.md) | Existing SCI bundle | Existing |
| Agriculture | [`agri-formulation-workflow`](../science/skills/agriculture/agri-formulation-workflow/SKILL.md) | Existing SCI bundle | Existing |
| Agriculture | [`agri-models-and-design`](../science/skills/agriculture/agri-models-and-design/SKILL.md) | Existing SCI bundle | Existing |
| Agriculture | [`formulation-results`](../science/skills/agriculture/formulation-results/SKILL.md) | Existing SCI bundle | Existing |
| Agriculture | [`plant-reference-annotation-review`](../science/skills/agriculture/plant-reference-annotation-review/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`biopython`](../science/skills/bioinformatics/biopython/SKILL.md) | K-Dense Scientific Agent Skills | Updated |
| Bioinformatics | [`bioservices`](../science/skills/bioinformatics/bioservices/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Bioinformatics | [`cell-line-reference-review`](../science/skills/bioinformatics/cell-line-reference-review/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`curated-pathway-evidence-review`](../science/skills/bioinformatics/curated-pathway-evidence-review/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`glycan-reference-evidence-review`](../science/skills/bioinformatics/glycan-reference-evidence-review/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`human-immunology-study-discovery`](../science/skills/bioinformatics/human-immunology-study-discovery/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`immune-repertoire-summary-qc`](../science/skills/bioinformatics/immune-repertoire-summary-qc/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`model-organism-orthology-review`](../science/skills/bioinformatics/model-organism-orthology-review/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`multiomics-cohort-integration-review`](../science/skills/bioinformatics/multiomics-cohort-integration-review/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`nextflow-workflow-reproducibility`](../science/skills/bioinformatics/nextflow-workflow-reproducibility/SKILL.md) | K-Dense Scientific Agent Skills | Added |
| Bioinformatics | [`organoid-model-reference-review`](../science/skills/bioinformatics/organoid-model-reference-review/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`pathway-enrichment`](../science/skills/bioinformatics/pathway-enrichment/SKILL.md) | K-Dense Scientific Agent Skills | Updated |
| Bioinformatics | [`protein-interaction-evidence`](../science/skills/bioinformatics/protein-interaction-evidence/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`protein-modification-evidence`](../science/skills/bioinformatics/protein-modification-evidence/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`protein-reference-record-review`](../science/skills/bioinformatics/protein-reference-record-review/SKILL.md) | DeepMind Science Skills | Added, extended with QuickGO and InterPro |
| Bioinformatics | [`public-brain-atlas-evidence`](../science/skills/bioinformatics/public-brain-atlas-evidence/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`public-life-science-dataset-discovery`](../science/skills/bioinformatics/public-life-science-dataset-discovery/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`public-microbiome-study-qc`](../science/skills/bioinformatics/public-microbiome-study-qc/SKILL.md) | ToolUniverse | Added |
| Bioinformatics | [`sequencing-multiqc-report-review`](../science/skills/bioinformatics/sequencing-multiqc-report-review/SKILL.md) | ClawBio | Added |
| Chemistry | [`chemical-hazard-evidence`](../science/skills/chemistry/chemical-hazard-evidence/SKILL.md) | ToolUniverse | Added |
| Chemistry | [`compound-assay-data-review`](../science/skills/chemistry/compound-assay-data-review/SKILL.md) | DeepMind Science Skills | Added |
| Chemistry | [`published-solution-property-review`](../science/skills/chemistry/published-solution-property-review/SKILL.md) | ToolUniverse | Added |
| Chemistry | [`rdkit`](../science/skills/chemistry/rdkit/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Chemistry | [`reported-enzyme-kinetics-review`](../science/skills/chemistry/reported-enzyme-kinetics-review/SKILL.md) | ToolUniverse | Added |
| Clinical research | [`clinical-analysis-dataset-qc`](../science/skills/clinical-research/clinical-analysis-dataset-qc/SKILL.md) | R Consortium Pharma Skills | Added |
| Clinical research | [`clinical-guideline-provenance-review`](../science/skills/clinical-research/clinical-guideline-provenance-review/SKILL.md) | ToolUniverse | Added |
| Clinical research | [`clinical-interim-analysis-review`](../science/skills/clinical-research/clinical-interim-analysis-review/SKILL.md) | R Consortium Pharma Skills | Added |
| Clinical research | [`clinical-risk-model-evidence-review`](../science/skills/clinical-research/clinical-risk-model-evidence-review/SKILL.md) | ToolUniverse | Added |
| Clinical research | [`clinical-terminology-crosswalk`](../science/skills/clinical-research/clinical-terminology-crosswalk/SKILL.md) | ToolUniverse | Added, extended with OLS |
| Clinical research | [`clinical-trial-protocol-review`](../science/skills/clinical-research/clinical-trial-protocol-review/SKILL.md) | ToolUniverse | Added |
| Clinical research | [`clinical-trial-registry-review`](../science/skills/clinical-research/clinical-trial-registry-review/SKILL.md) | DeepMind Science Skills | Added |
| Clinical research | [`diagnostic-accuracy-evidence-review`](../science/skills/clinical-research/diagnostic-accuracy-evidence-review/SKILL.md) | ToolUniverse | Added |
| Clinical research | [`food-composition-evidence-review`](../science/skills/clinical-research/food-composition-evidence-review/SKILL.md) | ToolUniverse | Added |
| Clinical research | [`observational-study-evidence-review`](../science/skills/clinical-research/observational-study-evidence-review/SKILL.md) | ToolUniverse | Added |
| Clinical research | [`public-radiology-dataset-discovery`](../science/skills/clinical-research/public-radiology-dataset-discovery/SKILL.md) | ToolUniverse | Added |
| Computing | [`get-available-resources`](../science/skills/computing/get-available-resources/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Data analysis | [`evidence-meta-analysis-review`](../science/skills/data-analysis/evidence-meta-analysis-review/SKILL.md) | ToolUniverse | Added |
| Data analysis | [`experimental-design`](../science/skills/data-analysis/experimental-design/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Data analysis | [`exploratory-data-analysis`](../science/skills/data-analysis/exploratory-data-analysis/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Data analysis | [`statistical-analysis`](../science/skills/data-analysis/statistical-analysis/SKILL.md) | K-Dense Scientific Agent Skills | Updated |
| Data analysis | [`statistical-power`](../science/skills/data-analysis/statistical-power/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Data analysis | [`statsmodels`](../science/skills/data-analysis/statsmodels/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Drug discovery | [`drug-combination-assay-review`](../science/skills/drug-discovery/drug-combination-assay-review/SKILL.md) | ToolUniverse | Added |
| Drug discovery | [`drug-regulatory-history`](../science/skills/drug-discovery/drug-regulatory-history/SKILL.md) | ToolUniverse | Added |
| Drug discovery | [`drug-repurposing-evidence-review`](../science/skills/drug-discovery/drug-repurposing-evidence-review/SKILL.md) | ToolUniverse | Added |
| Drug discovery | [`drug-safety-evidence-review`](../science/skills/drug-discovery/drug-safety-evidence-review/SKILL.md) | ToolUniverse | Added |
| Drug discovery | [`drug-target-evidence-review`](../science/skills/drug-discovery/drug-target-evidence-review/SKILL.md) | ToolUniverse | Added |
| Drug discovery | [`pharmacogenomic-reference-evidence`](../science/skills/drug-discovery/pharmacogenomic-reference-evidence/SKILL.md) | ToolUniverse | Added |
| Drug discovery | [`reported-pharmacokinetics-review`](../science/skills/drug-discovery/reported-pharmacokinetics-review/SKILL.md) | ToolUniverse | Added |
| Genomics | [`epigenomics-signal-qc`](../science/skills/genomics/epigenomics-signal-qc/SKILL.md) | ToolUniverse | Added |
| Genomics | [`functional-screen-summary-qc`](../science/skills/genomics/functional-screen-summary-qc/SKILL.md) | ToolUniverse | Added |
| Genomics | [`genomic-coordinates`](../science/skills/genomics/genomic-coordinates/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Genomics | [`human-gwas-evidence-review`](../science/skills/genomics/human-gwas-evidence-review/SKILL.md) | ToolUniverse | Added |
| Genomics | [`human-hla-reference-review`](../science/skills/genomics/human-hla-reference-review/SKILL.md) | ToolUniverse | Added |
| Genomics | [`human-regulatory-annotation-review`](../science/skills/genomics/human-regulatory-annotation-review/SKILL.md) | ToolUniverse | Added |
| Genomics | [`human-variant-benchmark-appraisal`](../science/skills/genomics/human-variant-benchmark-appraisal/SKILL.md) | ToolUniverse | Added |
| Genomics | [`human-variant-evidence-review`](../science/skills/genomics/human-variant-evidence-review/SKILL.md) | ToolUniverse | Added |
| Genomics | [`mendelian-randomization-evidence-review`](../science/skills/genomics/mendelian-randomization-evidence-review/SKILL.md) | ToolUniverse | Added |
| Genomics | [`population-genetics-reference-review`](../science/skills/genomics/population-genetics-reference-review/SKILL.md) | ToolUniverse | Added |
| Genomics | [`public-cancer-cohort-review`](../science/skills/genomics/public-cancer-cohort-review/SKILL.md) | ToolUniverse | Added |
| Genomics | [`public-cancer-variant-evidence`](../science/skills/genomics/public-cancer-variant-evidence/SKILL.md) | ToolUniverse | Added |
| Genomics | [`public-structural-variant-review`](../science/skills/genomics/public-structural-variant-review/SKILL.md) | ToolUniverse | Added |
| Genomics | [`pysam`](../science/skills/genomics/pysam/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Genomics | [`rare-disease-gene-evidence-review`](../science/skills/genomics/rare-disease-gene-evidence-review/SKILL.md) | ToolUniverse | Added |
| Mass spectrometry | [`matchms`](../science/skills/mass-spectrometry/matchms/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Mass spectrometry | [`metabolomics-feature-qc`](../science/skills/mass-spectrometry/metabolomics-feature-qc/SKILL.md) | ToolUniverse | Added |
| Mass spectrometry | [`natural-product-annotation-review`](../science/skills/mass-spectrometry/natural-product-annotation-review/SKILL.md) | ToolUniverse | Added |
| Mathematics | [`sympy`](../science/skills/mathematics/sympy/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Mathematics | [`uncertainty-and-units`](../science/skills/mathematics/uncertainty-and-units/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Molecular simulation | [`binding-free-energy-results-review`](../science/skills/molecular-simulation/binding-free-energy-results-review/SKILL.md) | K-Dense Drug Discovery Agent Skills | Added |
| Molecular simulation | [`molecular-trajectory-analysis`](../science/skills/molecular-simulation/molecular-trajectory-analysis/SKILL.md) | K-Dense Drug Discovery Agent Skills | Added |
| Proteomics | [`proteomics-dataset-discovery`](../science/skills/proteomics/proteomics-dataset-discovery/SKILL.md) | ToolUniverse | Added |
| Proteomics | [`proteomics-quantification-qc`](../science/skills/proteomics/proteomics-quantification-qc/SKILL.md) | GPTomics bioSkills | Added |
| Proteomics | [`structural-proteomics-evidence-review`](../science/skills/proteomics/structural-proteomics-evidence-review/SKILL.md) | ToolUniverse | Added |
| Research methods | [`api-integration-review`](../science/skills/research/api-integration-review/SKILL.md) | Existing SCI bundle | Existing |
| Research methods | [`bioinformatics`](../science/skills/research/bioinformatics/SKILL.md) | Existing SCI bundle | Existing |
| Research methods | [`citation-management`](../science/skills/research/citation-management/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Research methods | [`life-science-query-review`](../science/skills/research/life-science-query-review/SKILL.md) | Existing SCI bundle | Existing |
| Research methods | [`paired-antibody-generation`](../science/skills/research/paired-antibody-generation/SKILL.md) | Existing SCI bundle | Existing |
| Research methods | [`public-research-funding-discovery`](../science/skills/research/public-research-funding-discovery/SKILL.md) | ToolUniverse | Added |
| Research methods | [`published-protocol-record-review`](../science/skills/research/published-protocol-record-review/SKILL.md) | ToolUniverse | Added |
| Research methods | [`scientific-critical-thinking`](../science/skills/research/scientific-critical-thinking/SKILL.md) | K-Dense Scientific Agent Skills | Updated |
| Research methods | [`scientific-data-workflows`](../science/skills/research/scientific-data-workflows/SKILL.md) | Existing SCI bundle | Updated |
| Research methods | [`scientific-literature-search`](../science/skills/research/scientific-literature-search/SKILL.md) | Existing SCI bundle | Updated |
| Research methods | [`scientific-writing`](../science/skills/research/scientific-writing/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Research methods | [`systematic-study-screening`](../science/skills/research/systematic-study-screening/SKILL.md) | Aipoch Medical Research Skills | Added |
| Scientific software integration | [`scientific-software-integration`](../science/skills/scientific-software-integration/SKILL.md) | Existing SCI bundle | Existing |
| Single-cell | [`anndata`](../science/skills/single-cell/anndata/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Single-cell | [`scanpy`](../science/skills/single-cell/scanpy/SKILL.md) | K-Dense Scientific Agent Skills | Updated |
| Transcriptomics | [`bulk-rna-count-qc`](../science/skills/transcriptomics/bulk-rna-count-qc/SKILL.md) | K-Dense Scientific Agent Skills | Added |
| Transcriptomics | [`human-noncoding-rna-annotation`](../science/skills/transcriptomics/human-noncoding-rna-annotation/SKILL.md) | ToolUniverse | Added |
| Transcriptomics | [`human-tissue-expression-evidence`](../science/skills/transcriptomics/human-tissue-expression-evidence/SKILL.md) | DeepMind Science Skills | Added |
| Transcriptomics | [`public-expression-dataset-discovery`](../science/skills/transcriptomics/public-expression-dataset-discovery/SKILL.md) | ToolUniverse | Added |
| Transcriptomics | [`pydeseq2`](../science/skills/transcriptomics/pydeseq2/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Transcriptomics | [`spatial-transcriptomics-qc`](../science/skills/transcriptomics/spatial-transcriptomics-qc/SKILL.md) | ToolUniverse | Added |
| Visualization | [`matplotlib`](../science/skills/visualization/matplotlib/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Visualization | [`molecular-figure-rendering`](../science/skills/visualization/molecular-figure-rendering/SKILL.md) | DeepMind Science Skills | Added |
| Visualization | [`scientific-microscopy-image-qc`](../science/skills/visualization/scientific-microscopy-image-qc/SKILL.md) | ToolUniverse | Added |
| Visualization | [`scientific-visualization`](../science/skills/visualization/scientific-visualization/SKILL.md) | K-Dense Scientific Agent Skills | Existing |
| Visualization | [`seaborn`](../science/skills/visualization/seaborn/SKILL.md) | K-Dense Scientific Agent Skills | Existing |

This total covers the standard scientific bundle. The separate Boltzmann plugin workflow skill, distribution overlays, optional Hermes skills, profile-local skills, and specialist packages have their own inventories.
