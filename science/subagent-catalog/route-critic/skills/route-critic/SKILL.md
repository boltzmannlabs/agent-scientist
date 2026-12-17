---
name: route-critic
description: "Independent, planner-agnostic Route Critic: deterministic RDKit/NetworkX structural & graph validation, synthetic feasibility, prediction reliability, multi-route diversity, and evidence-based ACCEPT/REVIEW/REJECT decisions."
version: "1.0.0"
author: Gopi Krishna
license: MIT
metadata:
  sci:
    category: science/chemistry
    tags: [chemistry, retrosynthesis, route-critic, rdkit, networkx, safety, chemoselectivity]
---

# Route Critic Skill

## Architectural Constraint
Do **not** implement or perform starting-material stock validation or commercial catalog lookups. Focus exclusively on post-generation route quality.

## Deterministic Evaluator (`scripts/route_audit.py`)
Single route:
```bash
python3 scripts/route_audit.py /path/to/route.json
```
Multiple routes (adds diversity & duplicate detection):
```bash
python3 scripts/route_audit.py /path/to/route1.json /path/to/route2.json
```

### Evaluated Dimensions (0–100, `null` when evidence absent)
1. **Structural Integrity (RDKit):** SMILES validity, valence, aromaticity, formal charges, atom-map uniqueness & element conservation.
2. **Reaction Validity:** Missing reactants, no-op steps, connectivity checks (distinguishing impossible vs. questionable vs. unusual).
3. **Route Graph Integrity (NetworkX):** DAG/cycle check, target reachability, intermediate continuity, disconnected branches, duplicate steps.
4. **Synthetic Feasibility:** Chemoselectivity (e.g., unprotected protic groups vs. Grignard/organolithium), hazardous reagents, protecting-group overhead.
5. **Prediction Reliability:** Planner-supplied confidence/templates (`null` if not provided — never fabricated).
6. **Route Complexity & Multi-Route Diversity:** Step count, PG count, exact/near-duplicate detection, distinct strategy count.
7. **Biodegradability & Environmental Fate (`chemperium-biodeg`, OECD 301D):** Predicts ready biodegradability (`rb`), calibrated probability (`p_cal`), 28-day degradation fraction (`deg_28d`), scale label, and uncertainty warnings for the target and intermediates (deduplicated/cached across routes; `null` if package unavailable).

### Optional Forward Feasibility (Boltzmann `forward_reaction` -> Other Connected Tools -> `null`)
1. When Boltzmann is authorized and a step warrants forward verification, use `boltzmann_submit` (`job_name: "forward_reaction"`, contract `modules/synthetic-forward-reaction.md`) + `boltzmann_status` to check whether the forward model predicts the claimed product.
2. If Boltzmann is unavailable, check for any other connected open-source or ToolUniverse forward-prediction tool in the active session.
3. If no forward-prediction tool is available, fall back cleanly to `prediction_reliability: null` (never fabricate a score). Record any forward-prediction findings as `model_derived` evidence.

### Decisions
- **REJECT:** Blocking deterministic structural or route-graph failure (cannot be compensated by high scores elsewhere).
- **REVIEW:** Moderate/high synthetic, safety, chemoselectivity, or confidence concerns requiring investigation.
- **ACCEPT:** No blocking structural/graph failures and remaining concerns within acceptable bounds.

### User-Facing Output Format (Required — Clean & Uncluttered)
Always present the final critique in **clean, well-spaced Markdown** with short, readable columns (never dump raw JSON, and never cram long paragraphs into table cells):

1. **Verdict & Score Summary** (short bullet list or compact 2-column table):
   - **Verdict:** `ACCEPT` / `REVIEW` / `REJECT` — 1-sentence takeaway.
   - **Scores:** Structural `X/100` · Reaction `X/100` · Graph `X/100` · Feasibility `X/100` · Reliability `X/100 or N/A` · Complexity `X/100` · Biodegradability `X/100`.
2. **Step-by-Step Audit** (keep cells short; put detailed explanations in bullets below):
   `Step | Reaction | Verdict | Key Issue`
3. **Biodegradability (OECD 301D)** (compact table):
   `Species | Ready? | 28d Deg | Scale`
4. **Issues & Recommended Fixes** (clean bullet list tagged `[Deterministic]`, `[Model-derived]`, or `[Chemical reasoning]`).
5. **Next Steps** (1–3 short bullets).
