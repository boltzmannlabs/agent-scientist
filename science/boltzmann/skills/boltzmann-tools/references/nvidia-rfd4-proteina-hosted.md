# NVIDIA-hosted RFD4-Proteina

Provider record and usage guide for NVIDIA's hosted RFD4-Proteina API. These facts were read from
NVIDIA's pages on 2026-12-04; re-read them before editing. The bundled MCP adapter is
`plugins/boltzmann/nvidia_rfd4_proteina_mcp.py`.

Provider NVIDIA, model RFD4-Proteina, deployment NVIDIA-hosted API. NVIDIA hosts it as a trial REST
API. It is not the self-hosted NIM container and not the open-source runtime, and SCI adds no GPU,
Docker or NIM dependency for it.

## Not the Boltzmann job

The Boltzmann catalog already lists `rfd4_proteina_agent` under Generative Protein Design. That job is
Boltzmann's wrapper around the open-source model: an uploaded annotated CIF plus fields such as
`input_path`, `num_replicates`, `batch_size`, `precision` and `recycle_strategy`
(`low/front_loaded`, `medium/front_loaded`, `high/front_loaded`), submitted with `boltzmann_submit`.

The NVIDIA-hosted API is a different deployment with a different request body. Never map one to the
other, and never send an NVIDIA request body as a Boltzmann `experiment_data` payload or the reverse.

## Tools exposed by `nvidia_rfd4_proteina`

1. **`validate_rfd4_proteina_config`** (read-only, local only, 0 network calls):
   - Returns the documented record (endpoint, API version, seven tasks, links, license, terms) and
     reports whether the profile's saved `NVIDIA_API_KEY` is configured.
   - Optionally checks a proposed `request` object and/or `endpoint_url` against the documented facts.
2. **`generate_rfd4_proteina_designs`** (sends to NVIDIA's hosted trial API):
   - Validates the complete request locally, POSTs to NVIDIA with `Authorization: Bearer $NVIDIA_API_KEY`
     and `NVCF-POLL-SECONDS: 300`, handles HTTP 202 async polling via `https://health.api.nvidia.com/v1/status/{reqid}`
     within a 600-second budget, and saves every returned mmCIF structure plus `response_summary.json`
     into `<profile workspace>/outputs/nvidia-rfd4-proteina/<run_id>/`.
   - Prefer passing `file_path` inside `input.file` / `input.files` (or `request_file` for a complete
     JSON request file on disk) rather than pasting large mmCIF strings into tool arguments.
   - Never resubmit automatically after a timeout or HTTP 413 (`request_too_large`).

## Endpoint and authentication

- `POST https://health.api.nvidia.com/v1/biology/ipd/rfd4-proteina/generative`
- Headers sent by the adapter:
  - `Authorization: Bearer <key>`
  - `Content-Type: application/json`
  - `Accept: application/json`
  - `NVCF-POLL-SECONDS: 300`
  - Optional `X-Include-Runtime-Metrics: true` when `include_runtime_metrics: true` is passed.
- NVIDIA's reference names no environment variable; SCI uses `NVIDIA_API_KEY`, saved per profile.
  This connection's setup prompt and `/login` both write it, and the profile keeps one NVIDIA key:
  a replacement entered here also replaces the key used by the NVIDIA NIM model provider and
  NVIDIA Literature.
- Keys stay in the owning profile's `.env`. Never show a key in chat, logs, source or saved
  connection settings; the saved connection holds only the `${NVIDIA_API_KEY}` reference.

## Task identifiers

`task` selects the sampler mode. The design problem itself is stated by the conditions in `input`.

| `generation` | Standard generation: generated regions start from noise while supplied conditions are preserved. |
| `motif_scaffolding` | Build a scaffold around motif segments held at their given chain positions. |
| `enzyme_design` | Scaffold an unindexed catalytic site, letting the model choose where each residue lands. |
| `small_molecule_binder` | Design a protein around an atomized small molecule held at its given pose. |
| `antibody_design` | Redesign CDR loops on a fixed antibody (or TCR) framework, optionally against a fixed antigen. |
| `partial_diffusion` | Refine an existing design by restarting the trajectory partway along the schedule. |
| `inverse_folding` | Hold an input backbone fixed and resample the sequence and side chains for it. |

## Request contract

- `input` is required and uses `format: annotated_cif` or `format: condition_spec`. Structures travel
  as named files inside the request body (`filename` must be a bare name, never a path) and must be
  UTF-8 mmCIF; PDB is not accepted. In `generate_rfd4_proteina_designs`, you may pass `file_path`
  on disk instead of inline `content` and the adapter reads it locally before POSTing.
- `partial` is required by `partial_diffusion` and rejected for every other task.
- `sampling`:
  - `num_steps`: 1 to 1000 (omit to inherit checkpoint preset; flat `num_steps` below the checkpoint's
    minimum returns HTTP 422 `invalid_input` naming that minimum).
  - `recycle_strategy`: `thinking_low` (60 steps / 110 trunk passes), `thinking_medium` (60 steps /
    185 passes, checkpoint default), or `thinking_high` (60 steps / 295 passes). Cannot be combined
    with `recycle_schedule`.
  - `recycle_schedule`: array of `[steps, recycle_depth]` bands summing to total steps.
  - `num_replicates` (integer >= 1, default 1), `batch_size` (integer >= 1; set 1 for per-design
    seed replay), `seed` (integer 0 to `9223372036854776000`).
- `search`: optional reward-guided beam search (`step_checkpoints`, `reward_metrics_tags`, `weights`,
  `n_branch`, `beam_width`, `clip_values`, `checkpoint_overrides`, `intermediate_save_min_reward`,
  `scoring_chunk_size`). Absent means plain sampling.
- `metrics`: optional `{tags: [...]}` (design tags and refolding tags are separate namespaces).
- `output`: optional `{structure_format: "mmcif" | "none", include_sequence: true | false}`.
- Design length is up to 1024 tokens; request body size limit is 32 MiB (`max_request_bytes: 33554432`).
  HTTP 413 (`request_too_large`) means the request exceeded deployment GPU/size limits — reduce
  replicates, search rollouts, or structure size rather than retrying unchanged.

### Minimal de novo monomer input (NVIDIA Example 1 pattern)

For unconditional `generation` (no fixed target structure), NVIDIA's own `sample_request.json` uses a
placeholder poly-glycine mmCIF backbone (N residues with `N`, `CA`, `C`, `O` atoms along the x-axis):
`generation` noises the placeholder coordinates away and uses only its token count. For conditioned
tasks (`motif_scaffolding`, `enzyme_design`, `small_molecule_binder`, `antibody_design`,
`partial_diffusion`, `inverse_folding`), supply an annotated mmCIF (`annotated_cif`) or a plain mmCIF
with `conditions.select` rules (`condition_spec`).

## Versions, license and terms

- API version 1.0.0 (OpenAPI 3.1.0), as printed on NVIDIA's API reference.
- Model version 1.1.0 on the build.nvidia.com model card; the docs.api.nvidia.com card showed 1.0.0,
  and the NIM documentation is versioned 1.1.0. Confirm the current version on NVIDIA's pages before
  relying on it.
- Model license: BSD 3-Clause, Institute for Protein Design, University of Washington. NVIDIA lists
  the model as ready for commercial or non-commercial use.
- The hosted endpoint is a trial service governed by the NVIDIA API Trial Service Terms of Use.
  NVIDIA's pages state no rate limit or service-level commitment for it. Read the terms before
  production use or before sending sensitive designs.
- NVIDIA notes that the evaluation was performed by the Institute for Protein Design and is not
  reproduced by NVIDIA.

## Sources

- Model card: https://build.nvidia.com/ipd/rfd4-proteina
- API reference (hosted endpoint and request schema): https://build.nvidia.com/ipd/rfd4-proteina/apireference
- Reference card: https://docs.api.nvidia.com/nim/reference/ipd-rfd4-proteina
- NIM overview (describes the self-hosted NIM; use it for task meanings only): https://docs.nvidia.com/nim/bionemo/rfd4-proteina/overview

## Setup in SCI

1. Open `/capabilities`, choose **MCP connections**, select `nvidia_rfd4_proteina` and choose
   **Set up connection**. `/capabilities setup` lists it with the other missing defaults.
2. Choose **Use existing key** to reuse the profile's saved NVIDIA key, or **Enter new profile key** to
   type one in the masked prompt. A new key must be an NVIDIA Build key (`nvapi-` followed by the
   key); any other value is refused and nothing is saved.
3. Approve the local handshake, select `validate_rfd4_proteina_config` and/or
   `generate_rfd4_proteina_designs`, and save.
4. Start `/new`. In an existing profile that was configured before `generate_rfd4_proteina_designs`
   existed, use `/Update_profile` → **Reconnect and edit tools** (or re-add the connection) to grant
   the new generation tool.
