#!/usr/bin/env python3
"""Prepare two or three neutral, offline reader sheets and a private version key."""

import argparse
import base64
import hashlib
import html
import re
import secrets
from pathlib import Path

import pymupdf as pdf

PROMPTS = [
    "What comparison do you see? State the main result in your own words.",
    "What is one observation? What was measured, where and in what units?",
    "Trace an individual or exception. Give a value, its direction or reference and the relevant count.",
    "Which visual detail helped you decide? What remains ambiguous or cannot be inferred?",
]


def page_size(path):
    with pdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or len(doc) != 1:
            raise ValueError("Use one unencrypted, single-page PDF per version.")
        return doc[0].rect.width, doc[0].rect.height


def stimulus(path, height=None):
    width, own_height = page_size(path)
    final_height = max(own_height, height or 0)
    with pdf.open(path) as doc:
        scale = min(300 / 72, 4400 / max(width, final_height))
        image = doc[0].get_pixmap(matrix=pdf.Matrix(scale, scale), alpha=False, annots=True)
        if own_height < final_height:
            # Center the rendered proof without resampling. This also keeps annotations visible.
            box = (pdf.Rect(0, 0, width, final_height) * pdf.Matrix(scale, scale)).irect
            padded = pdf.Pixmap(pdf.csRGB, box, 0)
            padded.clear_with(255)
            image.set_origin(0, (padded.height - image.height) // 2)
            padded.copy(image, image.irect)
            image = padded
        size = tuple(round(n * 25.4 / 72, 2) for n in (width, final_height))
        return size, base64.b64encode(image.tobytes("png")).decode("ascii")


def prepare(first, second, caption, prompts, out):
    return prepare_set((first, second), caption, prompts, out)


def prepare_set(paths, caption, prompts, out, *, pad_height=False):
    """Strip metadata and randomize two or three same-size proofs."""
    if len(paths) not in (2, 3):
        raise ValueError("Compare two or three proofs.")
    if not prompts or not caption.strip():
        raise ValueError("Supply a nonempty shared caption and at least one prompt.")
    height = max(page_size(path)[1] for path in paths) if pad_height else None
    papers = [(path, *stimulus(path, height)) for path in paths]
    if len({p[1] for p in papers}) != 1:
        raise ValueError("Match the page sizes before comparing comprehension.")
    if len({p[2] for p in papers}) != len(papers):
        raise ValueError("At least two stimuli render identically.")
    secrets.SystemRandom().shuffle(papers)
    items = "".join(
        f'<label>{html.escape(line)}<textarea rows="3"></textarea></label>' for line in prompts
    )
    template = (Path(__file__).resolve().parents[1] / "assets/reader.html").read_text(
        encoding="utf-8"
    )
    out.mkdir(parents=True, exist_ok=False)
    key = ["Private version key", "Keep this file separate from the reader sheets.", ""]
    for label, (path, (w, h), encoded) in zip("ABC"[: len(papers)], papers, strict=True):
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        name = (
            path.name
            if len({p.name for p in paths}) == len(paths)
            else str(Path(path.parent.name) / path.name)
        )
        key.append(f"{label}   {name}   SHA-256 {digest}")
        parts = {
            "CODE": label,
            "WIDTH": str(w),
            "HEIGHT": str(h),
            "PNG": encoded,
            "QUESTIONS": items,
            "CAPTION": html.escape(caption),
        }
        page = re.sub(r"@([A-Z]+)@", lambda m, parts=parts: parts[m.group(1)], template)
        (out / f"{label}.html").write_text(page, encoding="utf-8")
    (out / "key.txt").write_text("\n".join(key) + "\n", encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("first", type=Path)
    p.add_argument("second", type=Path)
    p.add_argument(
        "third", type=Path, nargs="?", help="Optional third composition at the same width"
    )
    p.add_argument(
        "--pad-height",
        action="store_true",
        help="Center shorter proofs in white space without resizing them",
    )
    p.add_argument(
        "--caption", type=Path, required=True, help="Shared plain-text caption revealed on request"
    )
    p.add_argument("--questions", type=Path, help="Optional neutral prompts, one per line")
    p.add_argument("--out", type=Path, required=True, help="New private output directory")
    args = p.parse_args()
    try:
        prompts = PROMPTS
        if args.questions:
            prompts = [
                s.strip()
                for s in args.questions.read_text(encoding="utf-8").splitlines()
                if s.strip()
            ]
        paths = [args.first, args.second] + ([args.third] if args.third else [])
        prepare_set(
            paths,
            args.caption.read_text(encoding="utf-8"),
            prompts,
            args.out,
            pad_height=args.pad_height,
        )
    except (ValueError, RuntimeError, OSError) as e:
        p.error(str(e))
    print(
        f"Prepared {len(paths)} sheets. Keep key.txt private. No responses are sent or collected."
    )


if __name__ == "__main__":
    main()
