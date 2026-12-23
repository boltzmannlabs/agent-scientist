#!/usr/bin/env python3
"""Measure a one-page figure PDF at its intended print width. See references/journals.md."""

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

try:
    import pymupdf as pdf
except ImportError:
    print(
        "PDF checks need PyMuPDF. Install with python -m pip install 'pymupdf>=1.25.3'.",
        file=sys.stderr,
    )
    raise SystemExit(2) from None

from figure_checks import Render, check_evidence, load_checks, mark_boxes, screen_marks

PROFILES = Path(__file__).resolve().parents[1] / "references" / "journal-profiles.csv"
with PROFILES.open(encoding="utf-8") as fh:
    TARGETS = {row["journal"]: row for row in csv.DictReader(fh)}
MM = 25.4 / 72


def positive(value):
    n = float(value)
    if not math.isfinite(n) or n <= 0:
        raise argparse.ArgumentTypeError("expected a positive finite number")
    return n


def check_fonts(page, fixes, review):
    names = set()
    type3 = set()
    for ref, _, kind, name, *_ in page.get_fonts():
        if kind == "Type3":
            # Some Cairo devices use separate Type 3 fonts for spaces only.
            type3.add(name.split("+")[-1])
            continue
        names.add(name.split("+")[-1])
        if not ref or not page.parent.extract_font(ref)[3]:
            fixes.append(f"Embed or replace {name}.")
    if type3:
        drawn = any(
            (span["font"].startswith("Type3") or span["font"].split("+")[-1] in type3)
            and any(not chr(c[0]).isspace() for c in span["chars"])
            for span in page.get_texttrace()
        )
        if drawn:
            fixes.append("Replace Type 3 glyphs with live embedded text.")
        else:
            review.append("Inspect Type 3 resources. Some Cairo exports use these only for spaces.")
    return sorted(names)


def overlapping_labels(spans):
    """Flag substantial text-box overlap for review. Glyphs can occupy less space."""
    active = []
    for s in sorted(spans, key=lambda s: s["bbox"][0]):
        rect = pdf.Rect(s["bbox"])
        if rect.is_empty:
            continue
        active = [(r, name) for r, name in active if r.x1 > rect.x0]
        for r, name in active:
            if (rect & r).get_area() > 0.3 * min(r.get_area(), rect.get_area()):
                yield (name, s["text"][:32])
        active.append((rect, s["text"][:32]))


def check_text(page, scale, target, letters, fixes, review):
    bounds = page.rect * page.derotation_matrix + (-0.5, -0.5, 0.5, 0.5)
    raw = page.get_text(
        "dict", flags=pdf.TEXTFLAGS_TEXT & ~pdf.TEXT_MEDIABOX_CLIP, clip=pdf.INFINITE_RECT()
    )
    spans = [
        s
        for b in raw["blocks"]
        for line in b.get("lines", [])
        for s in line["spans"]
        if s["text"].strip() and s.get("alpha", 255) and s.get("char_flags", 16) & 24
    ]
    if not spans:
        fixes.append("No visible, extractable labels. Check for outlines or flattened text.")
    outside = [s["text"].strip() for s in spans if not bounds.contains(pdf.Rect(s["bbox"]))]
    if outside:
        fixes.append(f"Check {len(outside)} text spans outside the page, including {outside[:3]}.")
    clash = next(overlapping_labels(spans), None)
    if clash:
        review.append(f"Possible text overlap near {clash}. Inspect at final size.")
    if any("\ufffd" in s["text"] for s in spans):
        review.append("Check missing or unmapped characters in the PDF.")
    if target["journal"] == "nature" and any(
        len(set(s["color"].to_bytes(3, "big"))) > 1 for s in spans
    ):
        review.append("Check colored text. Prefer neutral ink and separate colored keys.")
    if target["panel_case"] != "any":
        letters = letters.lower() if target["panel_case"] == "lower" else letters.upper()
    panels = {}
    for key in letters:
        candidates = [s for s in spans if s["text"].strip() == key]
        if not candidates:
            fixes.append(f"Missing standalone panel label {key!r}. Check case and editability.")
            continue
        if len(candidates) > 1:
            review.append(f"Multiple possible labels for panel {key}. Check identity and position.")
        label = max(candidates, key=lambda s: (s["flags"] & pdf.TEXT_FONT_BOLD, s["size"]))
        pt = scale * label["size"]
        panels[key] = round(pt, 2)
        if target["panel_pt"]:
            size = float(target["panel_pt"])
            if (
                abs(pt - size) > 0.12
                or not label["flags"] & pdf.TEXT_FONT_BOLD
                or label["flags"] & pdf.TEXT_FONT_ITALIC
            ):
                fixes.append(
                    f"Set panel {key} to upright bold {size:g} pt at print size (found {pt:.2f} pt)."
                )
        spans.remove(label)
    sizes = [s["size"] * scale for s in spans]
    if panels and not sizes:
        review.append("Only panel tags were extracted. Check for rasterized or outlined labels.")
    if sizes:
        if min(sizes) < float(target["min_pt"]) - 0.06:
            small = spans[sizes.index(min(sizes))]["text"].strip()[:50]
            fixes.append(
                f"Smallest text is {min(sizes):.2f} pt ({small!r}). Target ≥ {target['min_pt']} pt. Check scripts separately."
            )
        if target["max_pt"] and max(sizes) > float(target["max_pt"]) + 0.06:
            # Without --panels a standalone 8 pt letter may be a valid panel tag.
            excess = [
                s for s, pt in zip(spans, sizes, strict=True) if pt > float(target["max_pt"]) + 0.06
            ]
            tags_only = not letters and all(
                len(s["text"].strip()) == 1
                and s["text"].strip().isalpha()
                and abs(s["size"] * scale - 8) < 0.12
                and s["flags"] & pdf.TEXT_FONT_BOLD
                for s in excess
            )
            destination = fixes if target["journal"] == "nature" and not tags_only else review
            destination.append(
                f"Text reaches {max(sizes):.2f} pt. Check the {target['max_pt']} pt body target and panel labels."
            )
    return {
        "panel_pt": panels,
        "body_pt": [round(min(sizes), 2), round(max(sizes), 2)] if sizes else [],
    }


def inspect(page, args):
    target = TARGETS[args.journal]
    native = page.rect.width * MM
    width = args.at_width_mm or native
    scale = width / native
    height = page.rect.height * MM * scale
    fixes, review = [], []
    if target["provisional"] == "yes":
        review.append("Provisional profile. Confirm the current Cell guide and editor instructions.")
    # PDF writers that round to integer points can shift a dimension by up to 0.353 mm.
    if target["widths_mm"] and all(abs(width - float(w)) > 0.4 for w in target["widths_mm"].split("|")):
        fixes.append(
            f"Placed width {width:.2f} mm differs from the profile ({target['widths_mm']} mm)."
        )
    if target["max_height_mm"] and height > float(target["max_height_mm"]) + 0.4:
        fixes.append(f"Height exceeds {target['max_height_mm']} mm.")
    fonts = check_fonts(page, fixes, review)
    text = check_text(page, scale, target, args.panels, fixes, review)
    drawings = page.get_cdrawings()
    strokes = [
        d["width"] * scale
        for d in drawings
        if "s" in d["type"] and d.get("stroke_opacity", 1) and d.get("width") is not None
    ]
    if strokes and (min(strokes) == 0 or min(strokes) < float(target["min_stroke_pt"] or 0) - 0.01):
        fixes.append(
            f"Thinnest stroke measures {min(strokes):.3g} pt. Increase hairlines and thin rules."
        )
    if target["min_marker_pt"]:
        review.append(
            f"Measure plot symbols manually against {target['min_marker_pt']} pt at placement."
        )
    # Measure each placement, including a reused, rotated or anisotropically scaled image.
    ppi = []
    floor = max(float(target["photo_ppi"]), args.min_ppi or 0)
    for im in page.get_image_info():
        a, b, c, d, _, _ = im["transform"]
        pitch = max(math.hypot(a, b) / im["width"], math.hypot(c, d) / im["height"])
        if pitch:
            ppi.append(72 / (pitch * scale))
    if ppi and min(ppi) < floor - 0.5:
        fixes.append(
            f"Lowest effective raster density {min(ppi):.1f} ppi. Supply original detail for ≥ {floor:g} ppi."
        )
    if ppi:
        review.append(
            "Check original pixels, resizing history and any stricter line-art or mixed-image requirements."
        )
    words = None
    caption = args.caption.read_text(encoding="utf-8") if args.caption else None
    if caption is not None:
        words = len(caption.split())
        if not words or (target["caption_words"] and words > int(target["caption_words"])):
            fixes.append(f"Check legend length ({words} words).")
    alt = args.alt.read_text(encoding="utf-8") if args.alt else None
    if alt is not None and not alt.strip():
        fixes.append("Supply nonempty alt text.")
    checks = load_checks(args.checks) if args.checks else []
    boxes = mark_boxes(page, drawings)
    render = Render(page) if boxes or any(c["target"] in ("mark", "pdf") for c in checks) else None
    marks = screen_marks(boxes, render)
    if marks["screened"] < marks["candidates"]:
        review.append("Sampled repeated vector shapes. Check the remaining marks separately.")
    if marks["flat_centers_mm"]:
        review.append(
            f"Possible obscured marks at {len(marks['flat_centers_mm'])} positions. "
            "Inspect mark_visibility for centers in mm from the page's upper left. Intentionally clipped textures can also trigger review."
        )
    fixes.extend(check_evidence(page, render, checks, caption, alt))
    review.append(
        "Inspect the print proof for clipping, overlaps, symbol identity and scale. Check evidence, consent, rights and AI disclosures separately."
    )
    return dict(
        sha256=hashlib.sha256(args.pdf.read_bytes()).hexdigest(),
        journal=args.journal,
        native_width_mm=round(native, 2),
        placed_mm=[round(width, 2), round(height, 2)],
        scale=scale,
        fonts=fonts,
        **text,
        min_stroke_pt=round(min(strokes), 3) if strokes else None,
        raster_ppi=[round(x, 1) for x in ppi],
        caption_words=words,
        alt_words=len(alt.split()) if alt is not None else None,
        evidence_checked=[c["id"] for c in checks],
        mark_visibility=marks,
        fixes=sorted(set(fixes)),
        review=review,
    )


def write_proofs(page, report, args):
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    # Limit the longest edge in very large figures. These are inspection copies only.
    zoom = min(200 * report["scale"] / 72, 3200 / max(page.rect.width, page.rect.height))
    matrix = pdf.Matrix(zoom, zoom)
    rgb = page.get_pixmap(matrix=matrix)
    rgb.save(out / "color.png")
    page.get_pixmap(matrix=matrix, colorspace=pdf.csGRAY).save(out / "gray.png")
    if args.vision:
        import numpy as np
        from colorspacious import cspace_convert

        source = np.frombuffer(rgb.samples, np.uint8).reshape(-1, 3)
        result = np.empty_like(source)
        for kind in ("deuteranomaly", "protanomaly", "tritanomaly"):
            spec = {"name": "sRGB1+CVD", "cvd_type": kind, "severity": 100}
            for i in range(0, len(source), 65536):
                sl = slice(i, i + 65536)
                screen = cspace_convert(source[sl] / 255, spec, "sRGB1")
                result[sl] = np.rint(np.clip(screen, 0, 1) * 255)
            pdf.Pixmap(pdf.csRGB, rgb.width, rgb.height, result.tobytes(), False).save(
                out / (kind + ".png")
            )
    (out / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("--journal", choices=TARGETS, default="general")
    p.add_argument(
        "--at-width-mm", type=positive, help="Planned placed width, default is native PDF width"
    )
    p.add_argument(
        "--panels",
        default="",
        help="Expected standalone panel letters, e.g. abc. Inspect reading order manually.",
    )
    p.add_argument("--caption", type=Path, help="Plain-text legend for this figure")
    p.add_argument("--alt", type=Path, help="Plain-text accessible description")
    p.add_argument(
        "--checks", type=Path, help="Source-derived JSON checks. See references/proof-review.md"
    )
    p.add_argument("--min-ppi", type=positive, help="Raise the raster density floor")
    p.add_argument(
        "--out", type=Path, help="Dedicated directory for report.json and color and gray proofs"
    )
    p.add_argument(
        "--vision",
        action="store_true",
        help="Also simulate three color vision deficiencies (colorspacious)",
    )
    args = p.parse_args()
    if args.vision and not args.out:
        p.error("--vision requires --out")
    if args.panels and (not args.panels.isalpha() or len(set(args.panels.lower())) != len(args.panels)):
        p.error("Provide distinct panel letters without separators")
    try:
        with pdf.open(args.pdf) as doc:
            if not doc.is_pdf or doc.needs_pass or len(doc) != 1:
                p.error("Use one unencrypted, single-page PDF per figure")
            page = doc[0]
            report = inspect(page, args)
            if args.out:
                write_proofs(page, report, args)
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        p.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(bool(report["fixes"]))


if __name__ == "__main__":
    raise SystemExit(main())
