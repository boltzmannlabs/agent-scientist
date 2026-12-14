# Literature-supported retrosynthesis route proposer

This specialist proposes complete, verified retrosynthetic routes for an exact target molecule. It combines multi-source literature and patent retrieval (Europe PMC, PubMed, OpenAlex, Crossref, and PubChem/EPMC patents) with computational retrosynthesis: when the user has an authenticated Boltzmann account with credits, it submits a `retrosynthesis` job via `boltzmann_submit` / `boltzmann_status` in parallel; otherwise it falls back to bundled open-source RDKit + SynClaw reaction templates (`open_source_routes`). Routes from both branches are merged, deduplicated, checked for stereochemical control, and verified before returning.

## Install and use

Install the catalog package in a recipient profile using the reviewed subagent installer. Provide the profile's normal model and (optionally) Boltzmann scientific-service authentication. Neither credentials nor machine-specific runner paths belong in this package.

Start `/new` and give Main an ordinary retrosynthesis request:

> Propose a practical retrosynthesis route for ibuprofen (CC(C)Cc1ccc(C(C)C(=O)O)cc1).

Main delegates to `route-proposer`, which runs literature/patent/template retrieval alongside `boltzmann_submit` (when available) and returns the full verified routes—including step-by-step reactions, SMILES, reagents/conditions, stereochemical control plan, evidence citations, limitations, and verification receipt metadata.

## Permissions, costs and limits

- **Private tools:** `read_retrosynthesis_task`, `inspect_target_stereochemistry`, `search_route_literature`, `validate_route_hypotheses`, and `verify_retrosynthesis_result`.
- **Shared scientific tools:** `boltzmann_submit` and `boltzmann_status` (used when the user is logged into Boltzmann with credits; otherwise the open-source RDKit + SynClaw template fallback is used).
- Depth (`max_depth`) and total reactions (`max_total_reactions`) are enforced separately.

Linux amd64 is the tested platform. RDKit and jsonschema are required for backend validation. Public literature and patent APIs (Europe PMC, PubMed, OpenAlex, Crossref, PubChem) receive synthesis queries. Model calls and Boltzmann scientific jobs may incur charges. No stock, price, yield, or laboratory outcome is implied by a verified graph.

## Evidence

The achiral, stereochemical, and missing-target fixtures in `tests/` describe observable results. Empty verified output is valid. `tests/validation.json` records local validation metadata for this release. `tests/observed-results.json` is historical output from the earlier 0.6.0 contribution.

Author: Gopi Krishna. License: MIT. The supporting plugin revision is pinned in `manifest.yaml`.
