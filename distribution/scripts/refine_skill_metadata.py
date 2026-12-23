"""SKILL++-inspired offline routing-aware skill metadata refinement (arXiv:2611.00544v1).

Refines ONLY the YAML frontmatter ``description`` of incoming skills against an
existing (frozen) baseline skill library, without modifying earlier skills or
any skill body:

1. Nearest-neighbor retrieval (TF-IDF cosine similarity over name, description,
   and body headings/passages) to detect routing interference with existing skills.
2. Scope exclusion synthesis: appends a concise ``Does not cover ...`` clause
   naming up to 3 closest competing baseline skills when similarity exceeds
   ``--threshold``, dropping trailing exclusion items before truncating core text.
3. Name-head overlap audit (Eq. 9 of SKILL++): flags incoming skills sharing a
   leading token with an existing skill (keeping directory-name parity intact for
   Agent Scientist's ``skill_file.parent.name`` loader).

Stdlib-only and deterministic so it runs cleanly offline and in CI.

Usage:
    python distribution/scripts/refine_skill_metadata.py \\
        --incoming science/skills/visualization/iris science/skills/atomistic-skills \\
        --report /tmp/skillpp-report.json

    python distribution/scripts/refine_skill_metadata.py \\
        --incoming science/skills/visualization/iris science/skills/atomistic-skills \\
        --apply
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import re
import sys
from typing import Iterable

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASE_ROOTS = (ROOT / "science" / "skills", ROOT / "distribution" / "skills")
EXCLUSION_MARKER = "Does not cover "
DEFAULT_THRESHOLD = 0.16
DEFAULT_MAX_DESC_LEN = 360
PROMPT_INDEX_LIMIT = 60

_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "into",
    "is", "it", "its", "of", "on", "or", "that", "the", "this", "to", "use",
    "using", "when", "with", "you", "your", "skill", "skills", "tool", "tools",
    "file", "files", "data", "run", "running", "create", "build", "make", "work",
})
_TOKEN_RE = re.compile(r"[a-z0-9]+")
_FRONTMATTER_RE = re.compile(r"\A(---\r?\n)(.*?)(\r?\n---\r?\n)(.*)\Z", re.DOTALL)


@dataclass
class SkillRecord:
    path: Path
    folder_name: str
    name: str
    description: str
    body: str
    tokens: Counter[str]

    @property
    def name_head(self) -> str:
        parts = [p for p in re.split(r"[-_\s]+", self.name.lower()) if p]
        return parts[0] if parts else self.folder_name.lower()


@dataclass
class RefinementResult:
    skill: str
    path: str
    original_description: str
    refined_description: str
    changed: bool
    top_neighbors: list[dict[str, object]]
    name_head_conflicts: list[str]
    prompt_prefix_60: str


def _tokenize(text: str) -> Counter[str]:
    return Counter(
        tok for tok in _TOKEN_RE.findall(text.lower())
        if len(tok) > 1 and tok not in _STOPWORDS
    )


def _strip_existing_exclusion(description: str) -> str:
    idx = description.find(EXCLUSION_MARKER)
    if idx == -1:
        return description.strip()
    return description[:idx].rstrip(" ;.")


def _parse_skill_md(path: Path) -> tuple[dict[str, str], str, re.Match[str]]:
    raw = path.read_text(encoding="utf-8")
    match = _FRONTMATTER_RE.match(raw)
    if not match:
        raise ValueError(f"Missing or malformed YAML frontmatter: {path}")
    fm_text = match.group(2)
    body = match.group(4)
    meta: dict[str, str] = {}
    current_key: str | None = None
    multiline_buf: list[str] = []

    def _flush() -> None:
        nonlocal current_key, multiline_buf
        if current_key is not None:
            meta[current_key] = " ".join(
                line.strip() for line in multiline_buf if line.strip()
            ).strip()
            current_key = None
            multiline_buf = []

    for line in fm_text.splitlines():
        if line.startswith((" ", "\t")) and current_key is not None:
            multiline_buf.append(line)
            continue
        _flush()
        if ":" in line:
            key, _, value = line.partition(":")
            key = key.strip()
            val = value.strip()
            if val in {">", "|", ">-", "|-"}:
                current_key = key
                multiline_buf = []
            else:
                meta[key] = val.strip('"').strip("'")
    _flush()
    return meta, body, match


def _load_skill(path: Path) -> SkillRecord:
    meta, body, _ = _parse_skill_md(path)
    name = meta.get("name") or path.parent.name
    description = meta.get("description") or ""
    base_desc = _strip_existing_exclusion(description)
    # Weight name + description higher than body sample (first 1500 chars)
    weighted = f"{name} {name} {base_desc} {base_desc} {body[:1500]}"
    return SkillRecord(
        path=path,
        folder_name=path.parent.name,
        name=name,
        description=description,
        body=body,
        tokens=_tokenize(weighted),
    )


def _collect_skills(roots: Iterable[Path], *, exclude: set[Path] | None = None) -> list[SkillRecord]:
    excluded = {p.resolve() for p in (exclude or set())}
    found: list[SkillRecord] = []
    seen: set[Path] = set()
    for root in roots:
        resolved_root = root.resolve()
        if not resolved_root.exists():
            continue
        for skill_md in sorted(resolved_root.rglob("SKILL.md")):
            resolved = skill_md.resolve()
            if resolved in seen:
                continue
            if any(resolved.is_relative_to(ex) for ex in excluded):
                continue
            seen.add(resolved)
            found.append(_load_skill(skill_md))
    return found


def _build_idf(records: list[SkillRecord]) -> dict[str, float]:
    n = max(len(records), 1)
    df: Counter[str] = Counter()
    for rec in records:
        for tok in rec.tokens:
            df[tok] += 1
    return {tok: math.log((n + 1) / (count + 1)) + 1.0 for tok, count in df.items()}


def _tfidf_vector(tokens: Counter[str], idf: dict[str, float]) -> dict[str, float]:
    vec = {tok: (1.0 + math.log(cnt)) * idf.get(tok, 1.0) for tok, cnt in tokens.items()}
    norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return {tok: v / norm for tok, v in vec.items()}


def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b[k] for k, v in a.items() if k in b)


def _short_neighbor_label(neighbor: SkillRecord) -> str:
    """Compact identifier + topic phrase for a competing baseline skill."""
    desc = _strip_existing_exclusion(neighbor.description)
    first_clause = re.split(r"[.;]", desc, maxsplit=1)[0].strip()
    if len(first_clause) > 55:
        first_clause = first_clause[:52].rsplit(" ", 1)[0].rstrip(" ,:-")
    if first_clause:
        return f"{neighbor.folder_name} ({first_clause})"
    return neighbor.folder_name


def _assemble_description(base_desc: str, exclusion_phrases: list[str], max_len: int) -> str:
    """SKILL++ Eq. 10: append scope exclusions, dropping trailing phrases before truncating core."""
    core = base_desc.strip()
    if not core:
        return core
    if not core.endswith((".", "!", "?")):
        core = core + "."
    if not exclusion_phrases:
        return core
    kept = list(exclusion_phrases)
    while kept:
        candidate = f"{core} {EXCLUSION_MARKER}" + "; ".join(kept) + "."
        if len(candidate) <= max_len:
            return candidate
        kept.pop()
    return core


def _quote_yaml_scalar(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _rewrite_description_in_frontmatter(path: Path, new_description: str) -> None:
    raw = path.read_text(encoding="utf-8")
    match = _FRONTMATTER_RE.match(raw)
    if not match:
        raise ValueError(f"Missing or malformed YAML frontmatter: {path}")
    open_delim, fm_text, close_delim, body = match.groups()
    lines = fm_text.splitlines()
    out_lines: list[str] = []
    i = 0
    replaced = False
    while i < len(lines):
        line = lines[i]
        if not line.startswith((" ", "\t")) and line.partition(":")[0].strip() == "description":
            out_lines.append(f"description: {_quote_yaml_scalar(new_description)}")
            replaced = True
            i += 1
            # Skip any indented continuation lines of a previous multiline description.
            while i < len(lines) and lines[i].startswith((" ", "\t")):
                i += 1
            continue
        out_lines.append(line)
        i += 1
    if not replaced:
        out_lines.append(f"description: {_quote_yaml_scalar(new_description)}")
    newline = "\r\n" if "\r\n" in open_delim else "\n"
    updated = open_delim + newline.join(out_lines) + close_delim + body
    path.write_text(updated, encoding="utf-8")


def refine_incoming_skills(
    *,
    incoming_roots: list[Path],
    baseline_roots: list[Path],
    threshold: float = DEFAULT_THRESHOLD,
    max_exclusions: int = 3,
    max_length: int = DEFAULT_MAX_DESC_LEN,
    apply: bool = False,
) -> list[RefinementResult]:
    incoming_set = {p.resolve() for p in incoming_roots}
    baseline = _collect_skills(baseline_roots, exclude=incoming_set)
    incoming = _collect_skills(incoming_roots)

    idf = _build_idf(baseline + incoming)
    base_vecs = {rec.path: _tfidf_vector(rec.tokens, idf) for rec in baseline}
    base_heads: dict[str, list[str]] = {}
    for rec in baseline:
        base_heads.setdefault(rec.name_head, []).append(rec.folder_name)

    results: list[RefinementResult] = []
    for inc in incoming:
        inc_vec = _tfidf_vector(inc.tokens, idf)
        scored = [
            (_cosine(inc_vec, base_vecs[b.path]), b)
            for b in baseline
            if b.folder_name != inc.folder_name
        ]
        scored.sort(key=lambda item: item[0], reverse=True)
        top = [(score, b) for score, b in scored[:max_exclusions] if score >= threshold]

        exclusions = [_short_neighbor_label(b) for _, b in top]
        base_desc = _strip_existing_exclusion(inc.description)
        refined = _assemble_description(base_desc, exclusions, max_length)

        conflicts = sorted(
            name for name in base_heads.get(inc.name_head, [])
            if name != inc.folder_name
        )

        changed = refined != inc.description.strip()
        if apply and changed:
            _rewrite_description_in_frontmatter(inc.path, refined)

        results.append(RefinementResult(
            skill=inc.folder_name,
            path=str(inc.path),
            original_description=inc.description,
            refined_description=refined,
            changed=changed,
            top_neighbors=[
                {"skill": b.folder_name, "score": round(score, 4)}
                for score, b in top
            ],
            name_head_conflicts=conflicts,
            prompt_prefix_60=refined[:PROMPT_INDEX_LIMIT],
        ))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--incoming",
        nargs="+",
        required=True,
        help="One or more directories containing incoming SKILL.md packs to refine.",
    )
    parser.add_argument(
        "--baseline",
        nargs="*",
        default=[str(p) for p in DEFAULT_BASE_ROOTS],
        help="Baseline skill roots to compare against (incoming roots are excluded automatically).",
    )
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument("--max-exclusions", type=int, default=3)
    parser.add_argument("--max-length", type=int, default=DEFAULT_MAX_DESC_LEN)
    parser.add_argument("--apply", action="store_true", help="Write refined descriptions into incoming SKILL.md files.")
    parser.add_argument("--report", type=Path, default=None, help="Optional JSON report output path.")
    args = parser.parse_args(argv)

    results = refine_incoming_skills(
        incoming_roots=[Path(p) for p in args.incoming],
        baseline_roots=[Path(p) for p in args.baseline],
        threshold=args.threshold,
        max_exclusions=args.max_exclusions,
        max_length=args.max_length,
        apply=args.apply,
    )

    changed_count = sum(1 for r in results if r.changed)
    overlap_count = sum(1 for r in results if r.top_neighbors)
    head_conflicts = sum(1 for r in results if r.name_head_conflicts)

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(
                {
                    "total_incoming": len(results),
                    "with_routing_overlap": overlap_count,
                    "changed": changed_count,
                    "name_head_conflicts": head_conflicts,
                    "applied": args.apply,
                    "results": [asdict(r) for r in results],
                },
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )

    mode = "APPLIED" if args.apply else "DRY-RUN"
    print(
        f"[{mode}] incoming={len(results)} overlapping={overlap_count} "
        f"changed={changed_count} name_head_conflicts={head_conflicts}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
