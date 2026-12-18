#!/usr/bin/env python3
"""Modular, planner-agnostic, evidence-based Route Critic engine (RDKit + NetworkX).

Evaluates retrosynthesis routes across 7 dimensions without duplicating stock/inventory checks:
  A. Molecular & Structural Integrity (RDKit + atom-mapping)
  B. Reaction-Level Chemical Validity
  C. Synthetic Feasibility & Chemoselectivity
  D. Route Graph Integrity (NetworkX DAG & intermediate continuity)
  E. Reaction Prediction Reliability (strict null vs 0 distinction)
  F. Route Complexity & Synthetic Practicality
  G. Multi-Route Diversity & Deduplication
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

HAZARD_REAGENTS: dict[str, tuple[str, str]] = {
    "hf": ("Acute toxicity / severe burn hazard (anhydrous HF)", "Use AlCl3, FeCl3, or solid acid catalyst (zeolite/TfOH)."),
    "hydrofluoric acid": ("Acute toxicity / severe burn hazard (HF)", "Use AlCl3, FeCl3, or TfOH."),
    "phosgene": ("Extreme inhalation toxicity (phosgene)", "Use triphosgene, CDI, or diphenyl carbonate."),
    "cro3": ("Carcinogenic Cr(VI) oxidant", "Use DMP, Swern, TEMPO/bleach, or TPAP/NMO."),
    "jones": ("Carcinogenic Cr(VI) oxidant", "Use DMP, Swern, or TEMPO/bleach."),
    "pcc": ("Carcinogenic Cr(VI) oxidant", "Use DMP, Swern, or TEMPO/bleach."),
    "oso4": ("Volatile acute-toxicity oxidant (OsO4)", "Use catalytic K2OsO4·2H2O with NMO or AD-mix."),
    "hmpa": ("Suspected human carcinogen (HMPA)", "Use DMPU or NMP."),
    "benzene": ("Carcinogenic solvent (benzene)", "Use toluene or anisole."),
    "ccl4": ("Ozone-depleting hepatotoxin (CCl4)", "Use DCE, EtOAc, or trifluorotoluene."),
    "nan3": ("Explosion / HN3 toxicity hazard (sodium azide)", "Use DPPA or non-azide amination where feasible."),
    "diazomethane": ("Explosive / toxic gas (CH2N2)", "Use TMS-diazomethane or MeI/K2CO3."),
}

PG_KEYWORDS = ("protect", "deprotect", "boc", "fmoc", "cbz", "tbs", "tbdms", "thp", "benzyl ether", "acetal")

_ROUTE_CACHE: dict[str, dict[str, Any]] = {}
_BIODEG_CACHE: dict[str, dict[str, Any]] = {}
_BIODEG_PREDICTOR: Any = None
_BIODEG_UNAVAILABLE: bool = False


def _score_biodegradability(smiles_list: list[str]) -> dict[str, dict[str, Any]] | None:
    """Batch-score unique SMILES for OECD 301D biodegradability via chemperium-biodeg (cached, optional)."""
    global _BIODEG_PREDICTOR, _BIODEG_UNAVAILABLE
    if _BIODEG_UNAVAILABLE:
        return None
    unique = list(dict.fromkeys(s for s in smiles_list if s))
    if not unique:
        return {}
    missing = [s for s in unique if s not in _BIODEG_CACHE]
    if missing:
        try:
            if _BIODEG_PREDICTOR is None:
                from chemperium_biodeg import BiodegPredictor

                _BIODEG_PREDICTOR = BiodegPredictor()
            df = _BIODEG_PREDICTOR.score(missing)
            rows = df.to_dict(orient="records")
        except ImportError:
            # Fallback to conda/system python where chemperium-biodeg is installed
            ana_py = Path.home() / "anaconda3" / "bin" / "python"
            if not ana_py.is_file():
                _BIODEG_UNAVAILABLE = True
                return None
            import os, subprocess
            clean_env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME")}
            clean_env.setdefault("CHEMPERIUM_BIODEG_OFFLINE", "1")
            code = (
                "import json, sys; "
                "from chemperium_biodeg import BiodegPredictor; "
                "df = BiodegPredictor().score(json.loads(sys.argv[1])); "
                "print(df.to_json(orient='records'))"
            )
            proc = subprocess.run([str(ana_py), "-c", code, json.dumps(missing)], env=clean_env, capture_output=True, text=True, check=False)
            if proc.returncode != 0 or not proc.stdout.strip():
                _BIODEG_UNAVAILABLE = True
                return None
            rows = json.loads(proc.stdout.strip().splitlines()[-1])
        except Exception:
            _BIODEG_UNAVAILABLE = True
            return None

        for row in rows:
            smi = str(row.get("smiles") or "")
            if not smi:
                continue
            _BIODEG_CACHE[smi] = {
                "smiles": smi,
                "status": str(row.get("status") or ""),
                "ready_biodegradable": bool(row.get("rb")) if row.get("status") == "ok" else None,
                "p_cal": round(float(row["p_cal"]), 3) if row.get("p_cal") == row.get("p_cal") and row.get("p_cal") is not None else None,
                "deg_28d": round(float(row["deg"]), 3) if row.get("deg") == row.get("deg") and row.get("deg") is not None else None,
                "deg_sigma": round(float(row["deg_sigma"]), 3) if row.get("deg_sigma") == row.get("deg_sigma") and row.get("deg_sigma") is not None else None,
                "scale": str(row.get("scale") or ""),
                "scale_label": str(row.get("scale_label") or ""),
                "reliable": bool(row.get("reliable")) if row.get("status") == "ok" else None,
                "warnings": str(row.get("warnings") or "") or None,
            }
    return {s: _BIODEG_CACHE[s] for s in unique if s in _BIODEG_CACHE}


class _MolCache:
    """Per-evaluation RDKit Mol cache to avoid repeated SMILES parsing."""

    def __init__(self) -> None:
        self._mols: dict[str, Any] = {}
        self._canonical: dict[str, str] = {}
        try:
            from rdkit import Chem, RDLogger

            RDLogger.DisableLog("rdApp.*")
            self._chem = Chem
        except ImportError:
            self._chem = None

    @property
    def has_rdkit(self) -> bool:
        return self._chem is not None

    def parse(self, smiles: str) -> tuple[bool, Any, str | None]:
        s = (smiles or "").strip()
        if not s:
            return False, None, "Empty SMILES string"
        if s in self._mols:
            mol = self._mols[s]
            return (mol is not None), mol, (None if mol is not None else f"Invalid SMILES: {s}")
        if self._chem is None:
            self._mols[s] = True
            return True, None, None
        mol = self._chem.MolFromSmiles(s)
        self._mols[s] = mol
        if mol is None:
            return False, None, f"RDKit failed to parse/sanitize SMILES: {s}"
        return True, mol, None

    def canonical(self, smiles: str) -> str:
        s = (smiles or "").strip()
        if s in self._canonical:
            return self._canonical[s]
        ok, mol, _ = self.parse(s)
        if not ok or mol is None or self._chem is None:
            self._canonical[s] = s
            return s
        # Strip atom map numbers for canonical identity matching across steps
        copy = self._chem.Mol(mol)
        for atom in copy.GetAtoms():
            atom.SetAtomMapNum(0)
        can = self._chem.MolToSmiles(copy, canonical=True)
        self._canonical[s] = can
        return can


def _flatten_tree_steps(node: dict[str, Any], out_steps: list[dict[str, Any]]) -> None:
    """Flatten AiZynthFinder/Boltzmann recursive mol->reaction->mol trees into forward synthesis steps."""
    if not isinstance(node, dict):
        return
    children = node.get("children") or []
    node_smi = str(node.get("smiles") or node.get("smile") or "")
    is_rxn = (
        node.get("type") == "reaction"
        or ">>" in node_smi
        or (node.get("reacts") == "reacts" and len(children) > 0)
    )
    if is_rxn:
        # Unwrap single-child duplicate wrapper nodes (common in Boltzmann topK trees)
        if len(children) == 1 and isinstance(children[0], dict):
            ch0 = children[0]
            ch0_smi = str(ch0.get("smiles") or ch0.get("smile") or "")
            if ch0_smi == node_smi and (ch0.get("children") or []):
                _flatten_tree_steps(ch0, out_steps)
                return

        reactant_smiles: list[str] = []
        for ch in children:
            if isinstance(ch, dict):
                _flatten_tree_steps(ch, out_steps)
                ch_smi = str(ch.get("smiles") or ch.get("smile") or "")
                if ch_smi:
                    reactant_smiles.append(ch_smi)
        rxn_smi = str(node.get("smiles") or node.get("reaction_smiles") or "")
        prod = str(node.get("product") or (node_smi if ">>" not in node_smi else ""))
        if rxn_smi and ">>" in rxn_smi:
            lhs, rhs = rxn_smi.split(">>", 1)
            if not reactant_smiles:
                reactant_smiles = [x.strip() for x in lhs.split(".") if x.strip()]
            if not prod:
                prod = rhs.split(".")[0].strip()
        if reactant_smiles or prod:
            out_steps.append({
                "name": str(node.get("name") or node.get("reaction_name") or node.get("template") or node.get("templates") or f"Step {len(out_steps) + 1}"),
                "reactants": reactant_smiles,
                "product": prod,
                "reagents": node.get("reagents") or [],
                "conditions": str(node.get("conditions") or ""),
                "reaction_smiles": rxn_smi,
                "confidence": node.get("confidence") or node.get("fwd_feas_probs") or node.get("score"),
            })
        return
    # Molecule node: attach product SMILES to direct reaction children
    for ch in children:
        if isinstance(ch, dict):
            if node_smi and not ch.get("product"):
                ch = dict(ch)
                ch["product"] = node_smi
            _flatten_tree_steps(ch, out_steps)


def extract_routes(raw: Any) -> list[dict[str, Any]]:
    """Extract one or more route dicts from raw Boltzmann (top1/top2/...), route-proposer, AiZynthFinder, or single-route JSON."""
    if isinstance(raw, list):
        return [r for r in raw if isinstance(r, dict)]
    if not isinstance(raw, dict):
        return []
    # Support Boltzmann top1, top2, ... dictionary format
    top_keys = [k for k in raw.keys() if re.fullmatch(r"top\d+", str(k))]
    if top_keys:
        extracted: list[dict[str, Any]] = []
        for tk in sorted(top_keys, key=lambda x: int(x[3:])):
            item = raw[tk]
            if not isinstance(item, dict):
                continue
            path_obj = item.get("path") if isinstance(item.get("path"), dict) else item
            copy = dict(path_obj)
            copy.setdefault("route_id", tk)
            copy.setdefault("planner", "boltzmann")
            if not copy.get("target") and not copy.get("target_mol"):
                copy["target"] = copy.get("smile") or copy.get("smiles") or ""
            extracted.append(copy)
        if extracted:
            return extracted
    # Unwrap common Boltzmann / API envelopes
    for key in ("results", "result", "data", "output"):
        if isinstance(raw.get(key), dict) and any(k in raw[key] for k in ("routes", "trees", "hypotheses")):
            raw = raw[key]
            break
    for list_key in ("routes", "trees", "hypotheses"):
        if isinstance(raw.get(list_key), list):
            target_fallback = raw.get("target") or raw.get("target_mol") or raw.get("target_smiles") or ""
            planner_fallback = raw.get("planner") or "boltzmann"
            extracted = []
            for idx, item in enumerate(raw[list_key], 1):
                if isinstance(item, dict):
                    copy = dict(item)
                    copy.setdefault("route_id", f"route_{idx:03d}")
                    copy.setdefault("planner", planner_fallback)
                    if not copy.get("target") and not copy.get("target_mol"):
                        copy["target"] = target_fallback or copy.get("smiles") or copy.get("smile") or ""
                    extracted.append(copy)
            return extracted
    return [raw]


def _normalize_route(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize contract, Boltzmann, route-proposer, AiZynthFinder tree, and legacy schemas."""
    target_raw = raw.get("target") or raw.get("target_mol") or raw.get("target_smiles") or raw.get("smiles") or ""
    if isinstance(target_raw, dict):
        target_smiles = str(target_raw.get("smiles") or "")
    else:
        target_smiles = str(target_raw or "")

    steps_raw = raw.get("route") if "route" in raw else (raw.get("steps") or raw.get("reactions"))
    if steps_raw is None and isinstance(raw.get("children"), list):
        flat: list[dict[str, Any]] = []
        _flatten_tree_steps(raw, flat)
        steps_raw = flat
    steps: list[dict[str, Any]] = []
    for idx, st in enumerate(steps_raw or [], 1):
        reactants = st.get("reactants") or []
        product = st.get("product") or st.get("product_smiles") or ""
        # Support reaction SMILES string ("A.B>>C") if reactants/product omitted
        rxn_smiles = str(st.get("reaction_smiles") or "")
        if rxn_smiles and ">>" in rxn_smiles and (not reactants or not product):
            lhs, rhs = rxn_smiles.split(">>", 1)
            if not reactants:
                reactants = [x.strip() for x in lhs.split(".") if x.strip()]
            if not product:
                product = rhs.split(".")[0].strip()
        steps.append({
            "step": int(st.get("step") or idx),
            "name": str(st.get("name") or st.get("reaction") or f"Step {idx}"),
            "reactants": [str(x) for x in reactants],
            "product": str(product),
            "reagents": [str(x) for x in (st.get("reagents") or [])],
            "conditions": str(st.get("conditions") or ""),
            "reaction_smiles": rxn_smiles,
            "template": st.get("template"),
            "confidence": st.get("confidence"),
        })

    return {
        "route_id": str(raw.get("route_id") or "route_001"),
        "planner": str(raw.get("planner") or "unknown"),
        "target": target_smiles,
        "steps": steps,
        "metadata": raw.get("metadata") or {},
    }


def route_fingerprint(norm: dict[str, Any]) -> str:
    payload = json.dumps(
        {
            "target": norm["target"],
            "steps": [(s["reactants"], s["product"], s["reagents"], s["conditions"]) for s in norm["steps"]],
            "metadata": norm["metadata"],
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _make_finding(
    fid: str,
    step: int | None,
    category: str,
    severity: str,
    description: str,
    evidence_source: str,
    explanation: str,
    recommendation: str,
    confidence: float | None = None,
) -> dict[str, Any]:
    return {
        "finding_id": fid,
        "step": step,
        "category": category,
        "severity": severity,
        "description": description,
        "evidence_source": evidence_source,
        "explanation": explanation,
        "confidence": confidence,
        "recommendation": recommendation,
    }


def _extract_atom_maps(mol) -> tuple[dict[int, str], list[int]]:
    """Return (map_num -> element_symbol, duplicate_map_nums)."""
    seen: dict[int, str] = {}
    dups: list[int] = []
    if mol is None:
        return seen, dups
    for atom in mol.GetAtoms():
        mnum = atom.GetAtomMapNum()
        if mnum > 0:
            if mnum in seen:
                dups.append(mnum)
            seen[mnum] = atom.GetSymbol()
    return seen, dups


def evaluate_route(raw_route: dict[str, Any], *, use_cache: bool = True, include_biodeg: bool = False) -> dict[str, Any]:
    """Run all modular deterministic & evidence-based evaluators on a normalized route."""
    norm = _normalize_route(raw_route)
    fp = route_fingerprint(norm) + ("_bd" if include_biodeg else "")
    if use_cache and fp in _ROUTE_CACHE:
        cached = dict(_ROUTE_CACHE[fp])
        cached["cached"] = True
        return cached

    mcache = _MolCache()
    findings: list[dict[str, Any]] = []
    f_counter = 0

    def add_f(step, cat, sev, desc, src, expl, rec, confidence=None):
        nonlocal f_counter
        f_counter += 1
        findings.append(_make_finding(f"F{f_counter:03d}", step, cat, sev, desc, src, expl, rec, confidence))

    # --- A. Molecular & Structural Integrity ---
    struct_score = 100
    hard_structural_fail = False

    if not norm["target"]:
        hard_structural_fail = True
        struct_score = 0
        add_f(0, "STRUCTURAL_INTEGRITY", "HIGH", "Missing target SMILES", "deterministic",
              "Route has no target molecule SMILES.", "Provide a valid target SMILES string.")
    else:
        ok, _, err = mcache.parse(norm["target"])
        if not ok:
            hard_structural_fail = True
            struct_score = max(0, struct_score - 50)
            add_f(0, "STRUCTURAL_INTEGRITY", "HIGH", "Invalid target SMILES", "deterministic",
                  err or "Invalid target SMILES.", "Correct the target SMILES syntax/valence.")

    for st in norm["steps"]:
        snum = st["step"]
        r_maps: dict[int, str] = {}
        for r_smi in st["reactants"]:
            ok, mol, err = mcache.parse(r_smi)
            if not ok:
                hard_structural_fail = True
                struct_score = max(0, struct_score - 35)
                add_f(snum, "STRUCTURAL_INTEGRITY", "HIGH", f"Invalid reactant SMILES in step {snum}",
                      "deterministic", err or f"Invalid SMILES: {r_smi}", "Fix reactant SMILES or valence.")
                continue
            amap, dups = _extract_atom_maps(mol)
            if dups:
                hard_structural_fail = True
                struct_score = max(0, struct_score - 25)
                add_f(snum, "ATOM_MAPPING", "HIGH", f"Duplicate atom-map numbers in reactant: {dups}",
                      "deterministic", "Atom-map indices must be unique within a molecule.", "Assign unique atom-map numbers.")
            r_maps.update(amap)

        p_ok, p_mol, p_err = mcache.parse(st["product"])
        if not p_ok:
            hard_structural_fail = True
            struct_score = max(0, struct_score - 35)
            add_f(snum, "STRUCTURAL_INTEGRITY", "HIGH", f"Invalid product SMILES in step {snum}",
                  "deterministic", p_err or f"Invalid SMILES: {st['product']}", "Fix product SMILES or valence.")
        else:
            p_maps, p_dups = _extract_atom_maps(p_mol)
            if p_dups:
                hard_structural_fail = True
                struct_score = max(0, struct_score - 25)
                add_f(snum, "ATOM_MAPPING", "HIGH", f"Duplicate atom-map numbers in product: {p_dups}",
                      "deterministic", "Product atom-map indices must be unique.", "Assign unique atom-map numbers.")
            if r_maps and p_maps:
                for mnum, p_elem in p_maps.items():
                    if mnum in r_maps and r_maps[mnum] != p_elem:
                        hard_structural_fail = True
                        struct_score = max(0, struct_score - 30)
                        add_f(snum, "ATOM_MAPPING", "HIGH",
                              f"Atom-map {mnum} transmuted element {r_maps[mnum]} -> {p_elem}",
                              "deterministic", "An atom-mapped atom cannot change element across a chemical reaction.",
                              "Repair atom mapping or verify reactant/product structures.")

    # --- B. Reaction-Level Chemical Validity ---
    rxn_score = 100
    for st in norm["steps"]:
        snum = st["step"]
        if not st["reactants"]:
            rxn_score = max(0, rxn_score - 30)
            add_f(snum, "REACTION_VALIDITY", "HIGH", f"Step {snum} has no reactants", "deterministic",
                  "A reaction step must specify at least one reactant.", "Supply reactant SMILES for this step.")
            continue
        # Check identical reactant == product (no-op reaction)
        p_can = mcache.canonical(st["product"])
        r_cans = [mcache.canonical(r) for r in st["reactants"]]
        if len(r_cans) == 1 and r_cans[0] == p_can and p_can:
            rxn_score = max(0, rxn_score - 25)
            add_f(snum, "REACTION_VALIDITY", "MODERATE", f"No-op transformation in step {snum}",
                  "deterministic", "Reactant and product are structurally identical.", "Remove redundant step or correct structures.")

    # --- C. Synthetic Feasibility & Chemoselectivity ---
    feas_score = 100
    pg_count = 0
    for st in norm["steps"]:
        snum = st["step"]
        blob = f"{st['name']} {' '.join(st['reagents'])} {st['conditions']}".lower()
        for token, (risk, alt) in HAZARD_REAGENTS.items():
            if re.search(rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])", blob):
                feas_score = max(0, feas_score - 15)
                add_f(snum, "SAFETY_SCALABILITY", "MODERATE", f"Hazardous reagent flagged: {token}",
                      "chemical_reasoning", risk, alt)
        if any(k in blob for k in PG_KEYWORDS):
            pg_count += 1
        # Basic chemoselectivity heuristic: Grignard/organolithium with unprotected OH/COOH/NH2 in reactants
        if any(k in blob for k in ("mgbr", "grignard", "n-buli", "buli", "lialh4")):
            for r_smi in st["reactants"]:
                ok, mol, _ = mcache.parse(r_smi)
                if ok and mol is not None and mcache.has_rdkit:
                    from rdkit import Chem
                    if mol.HasSubstructMatch(Chem.MolFromSmarts("[OX2H,NX3H2]")):
                        feas_score = max(0, feas_score - 15)
                        add_f(snum, "CHEMOSELECTIVITY", "MODERATE",
                              f"Protic functional group (OH/NH2) exposed to strong organometallic/hydride in step {snum}",
                              "chemical_reasoning",
                              "Unprotected protic groups typically quench Grignard/organolithium reagents.",
                              "Consider protecting the protic group or using excess reagent / milder conditions.")
                        break

    # --- D. Route Graph Integrity (NetworkX) ---
    graph_score = 100
    hard_graph_fail = False
    if not norm["steps"]:
        hard_graph_fail = True
        graph_score = 0
        add_f(0, "ROUTE_GRAPH", "HIGH", "Empty route (0 steps)", "deterministic",
              "No reaction steps were provided.", "Provide at least one synthesis step.")
    else:
        import networkx as nx

        g = nx.DiGraph()
        step_products: dict[int, str] = {}
        step_reactants: dict[int, set[str]] = {}
        seen_signatures: set[tuple[tuple[str, ...], str]] = set()

        for st in norm["steps"]:
            snum = st["step"]
            p_can = mcache.canonical(st["product"])
            r_cans = [mcache.canonical(r) for r in st["reactants"]]
            step_products[snum] = p_can
            step_reactants[snum] = set(r_cans)

            sig = (tuple(sorted(r_cans)), p_can)
            if sig in seen_signatures:
                graph_score = max(0, graph_score - 15)
                add_f(snum, "ROUTE_GRAPH", "MODERATE", f"Duplicate reaction step detected at step {snum}",
                      "deterministic", "An identical reactant->product transformation already appears in this route.",
                      "Remove duplicate step.")
            seen_signatures.add(sig)

            for r in r_cans:
                g.add_edge(r, p_can, step=snum)

        if not nx.is_directed_acyclic_graph(g):
            hard_graph_fail = True
            graph_score = max(0, graph_score - 50)
            add_f(None, "ROUTE_GRAPH", "HIGH", "Cycle detected in route graph", "deterministic",
                  "Synthesis route graph contains a cycle (violates DAG requirement).",
                  "Remove circular intermediate dependencies.")

        target_can = mcache.canonical(norm["target"])
        if target_can and target_can not in step_products.values():
            hard_graph_fail = True
            graph_score = max(0, graph_score - 45)
            add_f(None, "ROUTE_GRAPH", "HIGH", "Target molecule is not produced by any step in the route",
                  "deterministic", f"Target {target_can} does not match any step product.",
                  "Verify final step product matches the declared target SMILES.")

        # Intermediate continuity: every intermediate produced by step i (except target) should be consumed by a later step
        all_consumed = set().union(*step_reactants.values()) if step_reactants else set()
        for snum, p_can in step_products.items():
            if p_can and p_can != target_can and p_can not in all_consumed:
                hard_graph_fail = True
                graph_score = max(0, graph_score - 35)
                add_f(snum, "ROUTE_GRAPH", "HIGH", f"Disconnected branch / unused intermediate from step {snum}",
                      "deterministic", f"Product {p_can} of step {snum} is neither the target nor consumed by any subsequent step.",
                      "Connect this intermediate to the downstream step or remove the orphan branch.")

    # --- E. Prediction Reliability (strict null vs 0) ---
    meta = norm["metadata"]
    conf_list = meta.get("model_confidence")
    step_confs = [st["confidence"] for st in norm["steps"] if st.get("confidence") is not None]
    all_confs = [float(c) for c in (conf_list or step_confs) if c is not None]
    pred_score: int | None = None
    if all_confs:
        avg_conf = sum(all_confs) / len(all_confs)
        pred_score = int(round(max(0.0, min(1.0, avg_conf)) * 100))
        for idx, c in enumerate(all_confs, 1):
            if c < 0.5:
                add_f(idx, "PREDICTION_RELIABILITY", "MODERATE", f"Low model confidence ({c:.2f}) at step {idx}",
                      "model_derived", "Planner confidence is low; this does not prove invalidity but warrants review.",
                      "Cross-check step with literature or an independent reaction model.", confidence=c)

    # --- F. Route Complexity ---
    n_steps = len(norm["steps"])
    comp_score = 100
    if n_steps > 6:
        comp_score -= min(30, (n_steps - 6) * 5)
    comp_score -= min(25, pg_count * 8)
    comp_score = max(0, comp_score)
    if pg_count >= 2:
        add_f(None, "ROUTE_COMPLEXITY", "MODERATE", f"High protecting-group overhead ({pg_count} PG steps)",
              "chemical_reasoning", "Multiple protection/deprotection operations reduce step economy.",
              "Look for protecting-group-free or convergent disconnections.")

    # --- F2. Optional Biodegradability & Environmental Fate (chemperium-biodeg, OECD 301D) ---
    biodeg_block: dict[str, Any] | None = None
    biodeg_score: int | None = None
    if include_biodeg and not hard_structural_fail:
        species_list = [norm["target"]] if norm["target"] else []
        for st in norm["steps"]:
            if st["product"]:
                species_list.append(st["product"])
            species_list.extend(st["reactants"])
        bd_map = _score_biodegradability(species_list)
        if bd_map is not None:
            t_bd = bd_map.get(norm["target"])
            inter_bds = [v for k, v in bd_map.items() if k != norm["target"]]
            degs = [v["deg_28d"] for v in bd_map.values() if v.get("deg_28d") is not None]
            if degs:
                biodeg_score = int(round((sum(degs) / len(degs)) * 100))
            for v in bd_map.values():
                if v.get("p_cal") is not None and v.get("deg_28d") is not None and v["p_cal"] < 0.30 and v["deg_28d"] < 0.30:
                    add_f(None, "ENVIRONMENTAL_BIODEG", "LOW",
                          f"Low predicted biodegradability ({v['scale_label'] or 'persistent'}, 28d deg={v['deg_28d']*100:.0f}%) for {v['smiles']}",
                          "model_derived",
                          f"chemperium-biodeg OECD 301D prediction: p_cal={v['p_cal']}, deg_28d={v['deg_28d']}."
                          + (f" Warnings: {v['warnings']}" if v.get("warnings") else ""),
                          "Consider more biodegradable intermediates/solvents or appropriate waste containment.",
                          confidence=v["p_cal"])
            biodeg_block = {"target": t_bd, "intermediates_and_reactants": inter_bds}

    # --- Decision Logic (hard structural/graph failures cannot be compensated) ---
    if hard_structural_fail or hard_graph_fail or struct_score < 60 or graph_score < 60:
        decision = "REJECT"
    elif any(f["severity"] in ("HIGH", "MODERATE") for f in findings) or feas_score < 80 or rxn_score < 80:
        decision = "REVIEW"
    else:
        decision = "ACCEPT"

    recommendations = list(dict.fromkeys(f["recommendation"] for f in findings))
    summary = (
        f"Decision: {decision}. Route '{norm['route_id']}' ({n_steps} steps, planner={norm['planner']}) — "
        f"{len(findings)} finding(s) across structural, graph, feasibility, and complexity checks."
    )

    result = {
        "route_id": norm["route_id"],
        "planner": norm["planner"],
        "fingerprint": fp,
        "cached": False,
        "decision": decision,
        "scores": {
            "structural_integrity": struct_score,
            "reaction_validity": rxn_score,
            "route_graph_integrity": graph_score,
            "synthetic_feasibility": feas_score,
            "prediction_reliability": pred_score,
            "route_complexity": comp_score,
            "biodegradability": biodeg_score,
        },
        "biodegradability_oecd301d": biodeg_block,
        "findings": findings,
        "overall_assessment": summary,
        "recommendations": recommendations,
    }
    if use_cache:
        _ROUTE_CACHE[fp] = dict(result)
    return result


def analyze_route_diversity(routes: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare multiple candidate routes to identify exact duplicates, near-duplicates, and distinct strategies."""
    mcache = _MolCache()
    sigs: list[tuple[str, set[str]]] = []
    for idx, raw in enumerate(routes):
        norm = _normalize_route(raw)
        rid = norm["route_id"] or f"route_{idx + 1:03d}"
        step_set = {
            f"{'.'.join(sorted(mcache.canonical(r) for r in st['reactants']))}>>{mcache.canonical(st['product'])}"
            for st in norm["steps"]
        }
        sigs.append((rid, step_set))

    exact_duplicates: list[tuple[str, str]] = []
    near_duplicates: list[dict[str, Any]] = []
    distinct_ids: list[str] = []

    for i, (rid_i, set_i) in enumerate(sigs):
        is_dup = False
        for j in range(i):
            rid_j, set_j = sigs[j]
            union = set_i | set_j
            jacc = (len(set_i & set_j) / len(union)) if union else 1.0
            if set_i == set_j:
                exact_duplicates.append((rid_j, rid_i))
                is_dup = True
                break
            if jacc >= 0.75:
                near_duplicates.append({"route_a": rid_j, "route_b": rid_i, "jaccard": round(jacc, 2)})
                is_dup = True
                break
        if not is_dup:
            distinct_ids.append(rid_i)

    return {
        "total_routes": len(routes),
        "distinct_strategy_count": len(distinct_ids),
        "distinct_route_ids": distinct_ids,
        "exact_duplicates": exact_duplicates,
        "near_duplicates": near_duplicates,
    }


# Backward-compatible alias
def audit_route(route: dict[str, Any]) -> dict[str, Any]:
    return evaluate_route(route, use_cache=False)


def summarize_batch(evals: list[dict[str, Any]], diversity: dict[str, Any], top_k: int = 5) -> dict[str, Any]:
    """Create a compact executive digest for large route batches (e.g. 50-100+ routes)."""
    decision_counts = {"ACCEPT": 0, "REVIEW": 0, "REJECT": 0}
    for e in evals:
        decision_counts[e["decision"]] = decision_counts.get(e["decision"], 0) + 1

    distinct_set = set(diversity.get("distinct_route_ids") or [])
    rank_order = {"ACCEPT": 0, "REVIEW": 1, "REJECT": 2}

    def _sort_key(e: dict[str, Any]):
        s = e["scores"]
        avg = (s["structural_integrity"] + s["route_graph_integrity"] + s["synthetic_feasibility"] + s["route_complexity"]) / 4.0
        return (rank_order.get(e["decision"], 3), -avg)

    distinct_evals = [e for e in evals if not distinct_set or e["route_id"] in distinct_set]
    top_routes = sorted(distinct_evals, key=_sort_key)[:top_k]
    return {
        "total_evaluated": len(evals),
        "distinct_strategies": diversity.get("distinct_strategy_count", len(evals)),
        "exact_duplicates_collapsed": len(diversity.get("exact_duplicates") or []),
        "near_duplicates_collapsed": len(diversity.get("near_duplicates") or []),
        "decision_counts": decision_counts,
        "top_routes": [
            {
                "route_id": r["route_id"],
                "decision": r["decision"],
                "scores": r["scores"],
                "finding_count": len(r["findings"]),
            }
            for r in top_routes
        ],
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Modular Route Critic deterministic auditor")
    parser.add_argument("inputs", nargs="+", help="One or more route or multi-route bundle JSON files")
    parser.add_argument("--top-k", type=int, default=5, help="Number of top distinct routes in batch digest (default: 5)")
    parser.add_argument("--out-report", default=None, help="Optional path to save full evaluation report JSON")
    parser.add_argument("--no-biodeg", action="store_true", help="Skip OECD 301D biodegradability scoring")
    args = parser.parse_args()
    use_bd = not args.no_biodeg

    all_routes: list[dict[str, Any]] = []
    for p in args.inputs:
        all_routes.extend(extract_routes(json.loads(Path(p).read_text(encoding="utf-8"))))
    if len(all_routes) == 1:
        res = evaluate_route(all_routes[0], include_biodeg=use_bd)
        if args.out_report:
            Path(args.out_report).write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(json.dumps(res, indent=2))
    else:
        evals = [evaluate_route(r, include_biodeg=use_bd) for r in all_routes]
        div = analyze_route_diversity(all_routes)
        digest = summarize_batch(evals, div, top_k=args.top_k)
        full = {"digest": digest, "diversity": div, "evaluations": evals}
        if args.out_report:
            out_p = Path(args.out_report).resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(full, indent=2), encoding="utf-8")
            print(json.dumps({"digest": digest, "full_report_path": str(out_p)}, indent=2))
        else:
            print(json.dumps(full, indent=2))


if __name__ == "__main__":
    main()
