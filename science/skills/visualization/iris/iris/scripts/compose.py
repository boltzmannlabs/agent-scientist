#!/usr/bin/env python3
"""Compare three compositions for a receptor model and a quantitative test."""

import argparse
import csv
import json
import sys
from pathlib import Path

import figures as fg
import paper
import reader_test
from canvas import require

QUESTIONS = [
    "What is being compared? Which parts show measurements?",
    "Find an individual observation. Give its state, approximate value and units.",
    "Which condition, if any, distinguishes the two proposals? What are the observed and total counts there?",
    "What evidence limits the interpretation? Note any uncertainty or details that needed zoom.",
]


def materials(root, keys, caption):
    """Make neutral sheets that map to the actual source proofs."""
    files = [root / key / "figure.pdf" for key in keys]
    reader_test.prepare_set(files, caption, QUESTIONS, root / "private-study", pad_height=True)


def identity(folder):
    evidence = json.loads((folder / "marks.json").read_text(encoding="utf-8"))
    return sorted(
        json.dumps(
            {k: v for k, v in r.items() if k not in ("x_mm", "y_mm", "svg_id")}, sort_keys=True
        )
        for r in evidence
    )


def compare(
    out, settings=None, *, data=None, style=None, journal="general", width=None, readers=False
):
    def create(root):
        checks = []
        expected = None
        rows = []
        for design in fg.DESIGNS:
            folder = root / design
            proof = fg.render(
                folder,
                "mechanism",
                settings,
                data=data,
                style=style,
                width=width,
                journal=journal,
                design=design,
            )
            checks.extend(proof["fixes"])
            candidates = (
                identity(folder),
                *[
                    fg.sha(folder / file)
                    for file in ("records.csv", "predictions.csv", "figure.caption.txt")
                ],
            )
            if expected is None:
                expected = candidates
            require(
                candidates == expected,
                "Records, marks, predictions or captions changed across designs.",
            )
            rows.append(
                {
                    "design": design,
                    "width_mm": proof["placed_mm"][0],
                    "height_mm": proof["placed_mm"][1],
                    "fixes": len(proof["fixes"]),
                    "claim_and_control": "",
                    "evidence_and_exceptions": "",
                    "anatomy_and_uncertainty": "",
                    "legibility_at_size": "",
                    "use_of_space": "",
                    "reader_errors": "",
                    "decision_and_reason": "",
                }
            )
        fg.save_rows(root / "decision.csv", rows)
        paper.lock(root, "Three views of the same evidence", {}, fg.DESIGNS, "compare")
        paper.audit(root)
        if readers:
            require(not checks, "Resolve preflight fixes before preparing reader materials.")
            caption = (
                (root / fg.DESIGNS[0] / "figure.caption.txt").read_text(encoding="utf-8").strip()
            )
            materials(root, fg.DESIGNS, caption)
        return checks

    return fg.transaction(out, create)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path)
    cli.add_argument("--settings", type=Path)
    cli.add_argument("--style", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--journal", choices=fg.PROFILES, default="general")
    cli.add_argument("--width-mm", type=float)
    cli.add_argument(
        "--readers",
        action="store_true",
        help="Make three randomized, neutral, equal-size sheets and a separate private key",
    )
    a = cli.parse_args()
    try:
        checks = compare(
            a.out,
            fg.json_file(a.settings),
            data=a.data,
            style=fg.json_file(a.style),
            width=a.width_mm,
            journal=a.journal,
            readers=a.readers,
        )
    except (OSError, RuntimeError, TypeError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(f"Inspect {a.out / 'index.html'}. Record the tradeoffs and choice in decision.csv.")
    if a.readers:
        print("Keep private-study/key.txt private. Give each reader only one HTML sheet.")
    for issue in checks:
        print(issue)
    return int(bool(checks))


if __name__ == "__main__":
    sys.exit(main())
