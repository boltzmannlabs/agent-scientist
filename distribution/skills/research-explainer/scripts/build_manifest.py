"""Build a deterministic case-study manifest and claims ledger from evidence.

This helper deliberately treats the evidence bundle as data. It does not call a
model, fetch URLs, or infer scientific conclusions that are not present in the
selected artifacts.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

NUMBER = re.compile(r"(?<![A-Za-z])[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?%?(?![A-Za-z])", re.I)
PRIORITY = re.compile(r"(?:sequence[_ ]length|residue(?:s)?|mean[_ ]plddt|confidence|successful|accepted|returned|requested|job[_ ]id)", re.I)
STRUCTURE_SUFFIXES = {".pdb", ".cif", ".mmcif"}
TABLE_SUFFIXES = {".csv", ".tsv", ".parquet", ".json"}
COMPARISON_WORDS = re.compile(r"\b(?:baseline|control|ablation|comparison|versus|vs\.?|model|condition|variant|cohort|sweep)\b", re.I)
FAILURE_WORDS = re.compile(r"\b(?:failed|failure|error|missing|unavailable|timeout|timed out|partial|incomplete|limit exceeded|not found)\b", re.I)


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return " ".join(_text(item) for item in value)
    if isinstance(value, dict):
        return " ".join(f"{key} {_text(item)}" for key, item in value.items())
    return ""


def _source(record: dict[str, Any], fallback: str) -> str:
    for key in ("source_file", "source", "file", "path", "artifact"):
        value = record.get(key)
        if isinstance(value, str) and value:
            return value
    return fallback


def _epistemic(text: str, record: dict[str, Any]) -> str:
    lowered = text.lower()
    if any(word in lowered for word in ("failed", "missing", "error", "unavailable")):
        return "missing_or_failed"
    if any(word in lowered for word in ("limitation", "not validated", "not established")):
        return "limitation"
    if any(word in lowered for word in ("predicted", "prediction", "esmfold", "alphafold", "plddt")):
        return "computational_prediction"
    if record.get("experimental_validation") is True:
        return "observed_metric"
    return "observed_metric"


def _metric_name(text: str) -> str:
    match = PRIORITY.search(text)
    return match.group(0).replace("_", " ") if match else "reported value"


def _unit(token: str, text: str) -> str:
    if token.endswith("%"):
        return "%"
    match = re.search(rf"{re.escape(token)}\s*(%|[a-zA-Zµ]+)", text)
    return match.group(1) if match else ""


def _modalities(records: list[Any], corpus: str) -> list[str]:
    sources = " ".join(_source(item, "") for item in records if isinstance(item, dict)).lower()
    names = (sources + " " + corpus).lower()
    result: list[str] = []
    if any(suffix in names for suffix in (".pdb", ".cif", ".mmcif")) or re.search(r"\b(?:atom|residue|chain)\b", names):
        result.append("structural_3d")
    if any(suffix in names for suffix in (".csv", ".tsv", ".parquet")) or re.search(r"\b(?:metric|benchmark|accuracy|loss|score|distribution|auc|rmse|p[_ -]?value)\b", names):
        result.append("quantitative_tabular")
    if COMPARISON_WORDS.search(corpus) or len({str(item.get("model") or item.get("condition") or item.get("baseline")) for item in records if isinstance(item, dict)}) > 1:
        result.append("comparative_ablation")
    if FAILURE_WORDS.search(corpus):
        result.append("negative_or_partial_result")
    return result or ["quantitative_tabular"]


def build(evidence_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    data = json.loads(evidence_path.read_text(encoding="utf-8"))
    records = data.get("evidence", data.get("records", [])) if isinstance(data, dict) else []
    if not isinstance(records, list):
        records = []
    corpus = _text(data)
    request = str(data.get("request") or data.get("scope_start") or "Scientific case study") if isinstance(data, dict) else "Scientific case study"
    values: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            continue
        text = _text(record)
        source = _source(record, f"evidence.json:record[{index}]")
        # Tool manuals, retry timings and protocol boilerplate are plumbing,
        # not study findings. Prefer records containing scientific result keys.
        tokens = NUMBER.findall(text) if PRIORITY.search(text) else []
        for token in tokens:
            key = (token, source)
            if key in seen:
                continue
            seen.add(key)
            values.append({
                "claim_id": f"C{len(values) + 1:03d}",
                "label": _metric_name(text),
                "metric_name": _metric_name(text),
                "value": token,
                "unit": _unit(token, text),
                "source_file": source,
                "epistemic_status": _epistemic(text, record),
            })
    # Explicit claims supplied by an upstream verifier take precedence and are
    # retained verbatim, while still receiving stable IDs when absent.
    explicit = data.get("claims") if isinstance(data, dict) else None
    if isinstance(explicit, list):
        values = []
        for index, item in enumerate(explicit):
            if not isinstance(item, dict) or "value" not in item:
                continue
            claim = dict(item)
            claim.setdefault("claim_id", f"C{index + 1:03d}")
            claim.setdefault("label", claim.get("metric_name", "reported value"))
            claim.setdefault("metric_name", "reported value")
            claim.setdefault("unit", "")
            claim.setdefault("source_file", "evidence.json")
            claim.setdefault("epistemic_status", "observed_metric")
            values.append(claim)
    length_match = re.search(r"sequence[_ ]length[^\d]{0,20}(\d+)", corpus, re.I)
    plddt_match = re.search(r"mean[_ ]plddt[^\d]{0,20}(0?\.\d+|1(?:\.0+)?)", corpus, re.I)
    if length_match:
        takeaway = f"a verified computational structure prediction covering {length_match.group(1)} residues"
    elif plddt_match:
        takeaway = f"a verified computational prediction with mean pLDDT {plddt_match.group(1)}"
    else:
        takeaway = "the verified result"
    abt_arc = {
        "and": "The selected case study produced the verified artifacts in scope.",
        "but": "The evidence remains subject to the limitations recorded in the artifacts.",
        "therefore": f"The central verified takeaway is {takeaway}.",
    }
    spine = {
        "research_question": request.splitlines()[0][:240],
        "abt_arc": abt_arc,
        "abt_summary": abt_arc,
        "traveling_fact": f"The central verified takeaway is {takeaway}.",
    }
    manifest = {
        "schema_version": 1,
        "source_evidence": str(evidence_path.resolve()),
        "story_spine": spine,
        "study_modality": _modalities(records, corpus),
        "evidence_count": len(records),
        "artifact_corpus_sha256": __import__("hashlib").sha256(corpus.encode()).hexdigest(),
    }
    return manifest, {"schema_version": 1, "claims": values}


def write(evidence_path: Path, output_dir: Path) -> tuple[Path, Path]:
    manifest, claims = build(evidence_path.resolve(strict=True))
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "case_study_manifest.json"
    claims_path = output_dir / "claims.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    claims_path.write_text(json.dumps(claims, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest_path, claims_path


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    for path in write(args.evidence, args.output):
        print(path)
