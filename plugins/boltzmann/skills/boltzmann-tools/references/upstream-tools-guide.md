# BoltzPro added tools: wrapper contract and upstream references

The exact public request fields in `tool-contracts.v1.json` come from the supplied BoltzPro wrapper handoff. The GitHub projects below explain the scientific software and its native concepts; their CLI flags and input files are not automatically fields accepted by Boltzmann's Node API. If a user asks for additional scientific-method, format, or upstream usage details, search the linked repository (README and relevant docs/source) before answering. Keep the platform wrapper schema authoritative for submission. Do not invent mappings or submit upstream CLI arguments as `experiment_data`.

All listed job names are exact platform wrapper identifiers. Files marked as uploaded inputs must be uploaded with the authorized connector and replaced with the returned storage reference. For array file fields, upload each file separately under the same input field and place the returned storage references in the array in the documented order. The usual `boltzmann_submit` / `boltzmann_status` / `boltzmann_download` flow applies. Acceptance does not mean completed inference.

## AbFlow

**Boltzmann job name:** `abflow_agent`

Upstream project: [https://github.com/WangWenda87/AbFlow](https://github.com/WangWenda87/AbFlow).

AbFlow generates antibody CDR amino acid sequences and matching three-dimensional structures within a supplied antibody-antigen complex. Use it when you already have an antibody bound to a target and want to explore alternative binding-loop designs while retaining the supplied complex as the structural context. Its released model options cover paratope-centric design, multiple-CDR design and structure prediction; the selected checkpoint determines which regions are modeled. The current interface requires an IMGT-numbered PDB and explicit, distinct heavy-chain, light-chain and antigen-chain identifiers. Results include generated complexes, reference structures and a summary identifying the designed region.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## ANARCI

**Boltzmann job name:** `anarci_agent`

Upstream project: [https://github.com/oxpig/ANARCI](https://github.com/oxpig/ANARCI).

ANARCI identifies antibody and T-cell receptor variable domains in amino acid sequences and assigns standardized residue numbering, receptor chain types and species classifications. It can also find the closest supported V- and J-germline sequences. Use it to locate and compare antibody regions consistently, prepare sequences for CDR analysis, classify mixed sequence collections or number many sequences before downstream design work. Supply sequences directly or upload a FASTA or CSV file. The selected numbering scheme controls the numbering convention; IMGT and AHo also support T-cell receptor numbering in the bundled implementation.

ANARCI output numbering is an assignment based on sequence alignment; the upstream README cautions against using its species call as the primary species annotation.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## BindCraft2

**Boltzmann job name:** `bindcraft2_agent`

Upstream project: [https://github.com/PacesaLab/BindCraft2](https://github.com/PacesaLab/BindCraft2).

BindCraft2 designs protein binders against one or more supplied targets using AlphaFold2-guided sequence optimization, ProteinMPNN sequence redesign and native structural filtering. Use it when you have a target and want to search for new binder candidates, choose a binder format or length, and evaluate candidates within one configured design campaign. A native campaign settings file defines the targets, design stages and filters, while the platform accepts uploaded target files and selected overrides. The final-design count is an acceptance goal, and the trajectory count limits search attempts; a completed campaign can produce reports with zero accepted binders when its candidates do not pass.

A requested number of accepted designs is a campaign goal; the trajectory cap can be reached first, so fewer or zero passing designs are possible.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## DiffAb

**Boltzmann job name:** `diffab_agent`

Upstream project: [https://github.com/luost26/diffab](https://github.com/luost26/diffab).

DiffAb uses a diffusion model to generate or refine antibody CDR sequences and structures within a supplied antibody-antigen complex. Use it to redesign a specific loop, jointly redesign several CDRs, sample alternative structures for an existing sequence or design sequences on a fixed loop backbone. The configuration selects the released sampling mode and checkpoint, and the CDR list selects the regions to process. The supplied framework and antigen provide structural context. Results include generated PDB structures, reference structures and metadata identifying the selected CDR variants, so candidates can be compared with the reference.

The upstream repository is archived; this note is context only. The listed wrapper still defines the accepted Boltzmann fields.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## Mol-1

**Boltzmann job name:** `mol1_agent`

Upstream project: [https://github.com/molence/Mol-1](https://github.com/molence/Mol-1).

Mol-1 predicts all-atom three-dimensional structures and confidence scores for molecular systems described by protein, nucleic-acid and ligand inputs in its native input format. Use it when the molecular identities are already known and you need a structural model of a protein or assembled biomolecular complex, or want to compare candidate structural arrangements. It supports repeated sampling with different random seeds and optional prepared alignment or template features. The current Docker interface uses the released mol-1-base model and returns predicted CIF structures with confidence and ranking metadata. The number of samples, diffusion steps and recycling cycles control the computational sampling budget.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## OpenDDE

**Boltzmann job name:** `opendde_agent`

Upstream project: [https://github.com/aurekaresearch/OpenDDE](https://github.com/aurekaresearch/OpenDDE).

OpenDDE predicts all-atom structures of biomolecular systems, including antibody-antigen complexes, and reports local, overall and interface confidence where applicable. Use it to model a prepared molecular system or assess candidate complex arrangements, choosing either the general checkpoint or the antibody-antigen checkpoint for the intended system. The current platform interface accepts native prediction input, optional prepared feature files, sampling controls and an optional attention-memory chunk size. Its outputs include atomic CIF coordinates, summary confidence scores and, when emitted by the native runner, detailed predicted-error and contact arrays. Advanced upstream guidance flags are not additional top-level parameters in this Docker interface.

The upstream project labels its public release a preview and warns that its own interfaces/checkpoints can evolve. Use the platform wrapper schema here.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## PathFold

**Boltzmann job name:** `pathfold_agent`

Upstream project: [https://github.com/kiharalab/PathFold](https://github.com/kiharalab/PathFold).

PathFold predicts candidate coarse-grained protein-folding intermediates using prepared AlphaFold2 embeddings, a folded reference structure and a short history of earlier structural frames. Use it to explore possible folding-pathway steps when you already have these structural inputs and want to sample how a chain may progress toward the reference contact pattern. The selected history length chooses the corresponding released checkpoint. It generates C-alpha coordinates for selected intermediate states and can retain all sampled candidates. The number of trajectory steps and the reference contact-map similarity determine when the prediction stops; a one-step run provides one intermediate rather than a complete folding pathway.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## Protenix v1

**Boltzmann job name:** `protenix_v1_agent`

Upstream project: [https://github.com/bytedance/Protenix](https://github.com/bytedance/Protenix).

Protenix v1 predicts all-atom structures for proteins and biomolecular complexes described in native input, including supported nucleic-acid and ligand components. Use it when you have molecular sequences or identities and want structural hypotheses for a single molecule or an assembled complex, together with confidence information for reviewing the predictions. The current Docker uses the released protenix_base_default_v1.0.0 model, accepts prepared alignment and template features, and supports multiple seeds and samples. It returns atomic CIF structures and confidence reports containing local and global scores, with interface confidence meaningful for systems containing multiple interacting chains.

The platform wrapper pins Protenix v1 (`protenix_base_default_v1.0.0`). Upstream releases outside that wrapper are not implicit platform options.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.

## RFD4-Proteina

**Boltzmann job name:** `rfd4_proteina_agent`

Upstream project: [https://github.com/RosettaCommons/RFD4-Proteina](https://github.com/RosettaCommons/RFD4-Proteina).

RFD4-Proteina generates antibody amino acid identities and all-atom structures while conditioning on the regions and interactions specified in an annotated antibody-target CIF file. Use it when you have a prepared antibody-target design example and want new antibody candidates that follow its supplied sequence, coordinate or interface conditioning. The annotations in the input CIF carry the design instructions, and the released antibody and autoencoder checkpoints must match. You can choose the number of designs, inference batch size and recycling preset. Results include generated annotated CIF structures and native run records for tracing the input, seed, model and generation settings.

Exact field definitions, defaults, enums and constraints are in the generated module sheet linked from the catalog entry.
