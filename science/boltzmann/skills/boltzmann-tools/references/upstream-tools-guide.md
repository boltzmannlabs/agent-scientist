# Boltzmann structure prediction and numbering references

Use the job contracts in this distribution for request fields. Upstream documentation describes the scientific software; its native flags do not automatically map to the Boltzmann service.
The connector validates uploaded inputs individually, including each element of a declared file array. A submission acknowledgment confirms receipt; check the returned job ID for completion.

## ANARCI

Upstream project: [https://github.com/oxpig/ANARCI](https://github.com/oxpig/ANARCI).

ANARCI identifies antibody and T-cell receptor variable domains in amino acid sequences and assigns standardized residue numbering, receptor chain types and species classifications. It can also find the closest supported V- and J-germline sequences. Use it to locate and compare antibody regions consistently, prepare sequences for CDR analysis, classify mixed sequence collections or number many sequences before downstream design work. Supply sequences directly or upload a FASTA or CSV file. The selected numbering scheme controls the numbering convention; IMGT and AHo also support T-cell receptor numbering in the bundled implementation.

ANARCI output numbering is an assignment based on sequence alignment; the upstream README cautions against using its species call as the primary species annotation.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## Mol-1

Upstream project: [https://github.com/molence/Mol-1](https://github.com/molence/Mol-1).

Mol-1 predicts all-atom three-dimensional structures and confidence scores for molecular systems described by protein, nucleic-acid and ligand inputs in its native input format. Use it when the molecular identities are already known and you need a structural model of a protein or assembled biomolecular complex, or want to compare candidate structural arrangements. It supports repeated sampling with different random seeds and optional prepared alignment or template features. The current Docker interface uses the released mol-1-base model and returns predicted CIF structures with confidence and ranking metadata. The number of samples, diffusion steps and recycling cycles control the computational sampling budget.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## OpenDDE

Upstream project: [https://github.com/aurekaresearch/OpenDDE](https://github.com/aurekaresearch/OpenDDE).

OpenDDE predicts all-atom structures of biomolecular systems, including antibody-antigen complexes, and reports local, overall and interface confidence where applicable. Use it to model a prepared molecular system or assess candidate complex arrangements, choosing either the general checkpoint or the antibody-antigen checkpoint for the intended system. The current platform interface accepts native prediction input, optional prepared feature files, sampling controls and an optional attention-memory chunk size. Its outputs include atomic CIF coordinates, summary confidence scores and, when emitted by the native runner, detailed predicted-error and contact arrays. Advanced upstream guidance flags are not additional top-level parameters in this Docker interface.

The upstream project labels its public release a preview and warns that its own interfaces/checkpoints can evolve. Use the platform wrapper schema here.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## PathFold

Upstream project: [https://github.com/kiharalab/PathFold](https://github.com/kiharalab/PathFold).

PathFold predicts candidate coarse-grained protein-folding intermediates using prepared AlphaFold2 embeddings, a folded reference structure and a short history of earlier structural frames. Use it to explore possible folding-pathway steps when you already have these structural inputs and want to sample how a chain may progress toward the reference contact pattern. The selected history length chooses the corresponding released checkpoint. It generates C-alpha coordinates for selected intermediate states and can retain all sampled candidates. The number of trajectory steps and the reference contact-map similarity determine when the prediction stops; a one-step run provides one intermediate rather than a complete folding pathway.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

The connector checks the declared frame count, distinct references, and each upload receipt. PDB inspection covers coordinate syntax. Comparing residue counts across structures remains a scientific input check.

## Protenix v1

Upstream project: [https://github.com/bytedance/Protenix](https://github.com/bytedance/Protenix).

Protenix v1 predicts all-atom structures for proteins and biomolecular complexes described in native input, including supported nucleic-acid and ligand components. Use it when you have molecular sequences or identities and want structural hypotheses for a single molecule or an assembled complex, together with confidence information for reviewing the predictions. The current Docker uses the released protenix_base_default_v1.0.0 model, accepts prepared alignment and template features, and supports multiple seeds and samples. It returns atomic CIF structures and confidence reports containing local and global scores, with interface confidence meaningful for systems containing multiple interacting chains.

The platform wrapper pins Protenix v1 (`protenix_base_default_v1.0.0`). Upstream releases outside that wrapper are not implicit platform options.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.


## AbFlow — `abflow_agent`

Upstream repository: [https://github.com/WangWenda87/AbFlow](https://github.com/WangWenda87/AbFlow).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.


## DiffAb — `diffab_agent`

Upstream repository: [https://github.com/luost26/diffab](https://github.com/luost26/diffab).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.


## BindCraft2 — `bindcraft2_agent`

Upstream repository: [https://github.com/PacesaLab/BindCraft2](https://github.com/PacesaLab/BindCraft2).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.


## RFD4-Proteina — `rfd4_proteina_agent`

Upstream repository: [https://github.com/RosettaCommons/RFD4-Proteina](https://github.com/RosettaCommons/RFD4-Proteina).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

### NVIDIA-hosted API (MCP integration)

NVIDIA also hosts RFD4-Proteina as a trial API at
`https://health.api.nvidia.com/v1/biology/ipd/rfd4-proteina/generative`. That is a different
deployment with a different request body (`task`, `input`, `sampling`, `partial`, `search`,
`metrics`, `output`). It is not the `rfd4_proteina_agent` job above; never map its fields into or
out of a Boltzmann payload. SCI documents it in
[`nvidia-rfd4-proteina-hosted.md`](nvidia-rfd4-proteina-hosted.md) and offers the
`nvidia_rfd4_proteina` MCP connection under `/capabilities` → **MCP connections** with two tools:
`validate_rfd4_proteina_config` (local dry-run validation) and `generate_rfd4_proteina_designs`
(live submission to NVIDIA's hosted API, saving returned mmCIF structures to the profile workspace).

## AlphaFold Multimer (ColabFold) — `Multimer_Structure_Prediction_agent`

Upstream repository: [https://github.com/sokrypton/ColabFold.git](https://github.com/sokrypton/ColabFold.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## AlphaFold Monomer (ColabFold) — `Protein_Structure_Prediction_agent`

Upstream repository: [https://github.com/sokrypton/ColabFold.git](https://github.com/sokrypton/ColabFold.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## AntiBMPNN — `AntiBMPNN_agent`

Upstream repository: [https://github.com/zeysun/AntiBMPNN.git](https://github.com/zeysun/AntiBMPNN.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## BoltzGen 0.3.2 — `boltzgen_agent`

Upstream repository: [https://github.com/HannesStark/boltzgen.git](https://github.com/HannesStark/boltzgen.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## Cyclic Binder Design (ColabDesign) — `cyclic_binder_agent`

Upstream repository: [https://github.com/ohuelab/ColabDesign-cyclic-binder.git](https://github.com/ohuelab/ColabDesign-cyclic-binder.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## EvoBind — `Evobind_agent`

Upstream repository: [https://github.com/patrickbryant1/EvoBind.git](https://github.com/patrickbryant1/EvoBind.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## EvoDiff (Antibody CDR Generator) — `CDR_Generator_agent`

Upstream repository: [https://github.com/microsoft/evodiff.git](https://github.com/microsoft/evodiff.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## IgDesign — `igdesign_agent`

Upstream repository: [https://github.com/AbSciBio/igdesign.git](https://github.com/AbSciBio/igdesign.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## ipSAE-Protein — `ipsae-protein_agent`

Upstream repository: [https://github.com/DunbrackLab/IPSAE.git](https://github.com/DunbrackLab/IPSAE.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## MEGADOCK v02 (GPU) — `MegaDock_agent`

Upstream repository: [https://github.com/akiyamalab/MEGADOCK.git](https://github.com/akiyamalab/MEGADOCK.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## PeptiVerse — `peptiverse_agent`

Upstream repository: [https://huggingface.co/ChatterjeeLab/PeptiVerse](https://huggingface.co/ChatterjeeLab/PeptiVerse).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## PPIFlow (Protein, Nanobody, Antibody, Monomer) — `ppiflowprotein_agent`

Upstream repository: [https://github.com/Mingchenchen/PPIFlow.git](https://github.com/Mingchenchen/PPIFlow.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## PRODIGY — `Prodigy_agent`

Upstream repository: [https://github.com/haddocking/prodigy.git](https://github.com/haddocking/prodigy.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## PXDesign (Infer & Pipeline) — `pxdesigninfer_agent`

Upstream repository: [https://github.com/bytedance/PXDesign.git](https://github.com/bytedance/PXDesign.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## RFantibody (RFdiffusion+ProteinMPNN & RoseTTAFold2) — `rfdiffusion_proteinmpnn_agent`

Upstream repository: [https://github.com/RosettaCommons/RFantibody.git](https://github.com/RosettaCommons/RFantibody.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## StaB-ddG — `stability-binding-ddg_agent`

Upstream repository: [https://github.com/LDeng0205/StaB-ddG.git](https://github.com/LDeng0205/StaB-ddG.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.

## ThermoMPNN-D — `Thermal_MPNN_agent`

Upstream repository: [https://github.com/Kuhlman-Lab/ThermoMPNN-D.git](https://github.com/Kuhlman-Lab/ThermoMPNN-D.git).

Use this repository for additional scientific-method and native-format questions. Its native CLI and configuration options are not automatically Boltzmann API fields; the exact wrapper schema in `tool-contracts.v1.json` controls submissions.
