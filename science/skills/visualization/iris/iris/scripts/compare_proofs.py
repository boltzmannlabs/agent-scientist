#!/usr/bin/env python3
"""Compare two local, single-page figure PDFs and adjacent caption, alt text and SVG files.

Requires PyMuPDF and NumPy. A changed figure needs a human decision. This is
a comparison with a previous version, never a judgment of scientific validity.
"""

import argparse
import base64
import difflib
import hashlib
import html
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pymupdf as pdf

DPI = 300
SIDECARS = (".caption.txt", ".alt.txt")


def render(path):
    with pdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or len(doc) != 1:
            raise ValueError("Provide one unencrypted, single-page PDF per input.")
        page = doc[0]
        rect = page.rect
        if rect.get_area() * (DPI / 72) ** 2 > 24_000_000 or max(rect.width, rect.height) > 3000:
            raise ValueError("The page is too large for this figure-size comparison.")
        labels = defaultdict(list)
        for block in page.get_text("dict", flags=pdf.TEXTFLAGS_TEXT)["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    label = span["text"].strip()
                    if label and span.get("alpha", 255) and span.get("char_flags", 16) & 24:
                        font = span["font"].split("+")[-1]
                        labels[label].append(f"{font} {span['size']:.2f} pt")
        unique = {key: items[0] for key, items in labels.items() if len(items) == 1}
        return (
            unique,
            [round(v, 4) for v in (rect.width, rect.height)],
            page.get_pixmap(dpi=DPI, colorspace=pdf.csRGB, alpha=False, annots=True),
        )


def surrounding_text(path):
    return {
        ext: file.read_text(encoding="utf-8") if (file := path.with_suffix(ext)).is_file() else None
        for ext in SIDECARS
    }


def pixels(pix):
    return np.frombuffer(pix.samples_mv, dtype=np.uint8).reshape(pix.height, pix.width, 3)


def change(x, y):
    if x is None and y is None:
        return "absent from both"
    if x is None:
        return "added"
    if y is None:
        return "removed"
    return "unchanged" if x == y else "changed"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def regions(mask, step=48):
    """Group neighboring changed tiles for inspection, preserving exact pixel counts."""
    height, width = mask.shape
    padded = np.pad(mask, ((0, -height % step), (0, -width % step)))
    grid = padded.reshape(padded.shape[0] // step, step, -1, step).any(axis=(1, 3))
    tiles = {tuple(map(int, rc)) for rc in np.argwhere(grid)}
    found = []
    while tiles:
        stack = [tiles.pop()]
        x, y, right, bottom, total = width, height, 0, 0, 0
        while stack:
            row, col = stack.pop()
            i, j = row * step, col * step
            ys, xs = np.nonzero(mask[i : i + step, j : j + step])
            total += len(xs)
            x = min(x, j + int(xs.min()))
            y = min(y, i + int(ys.min()))
            right = max(right, j + int(xs.max()) + 1)
            bottom = max(bottom, i + int(ys.max()) + 1)
            for rr in range(row - 1, row + 2):
                for cc in range(col - 1, col + 2):
                    if (rr, cc) in tiles:
                        stack.append((rr, cc))
                        tiles.remove((rr, cc))
        found.append({"bounds_px": [x, y, right, bottom], "pixels": total})
    return sorted(found, key=lambda entry: entry["bounds_px"][1::-1])


def summarize(left, right):
    before, first, a = render(left)
    after, second, b = render(right)
    side = [surrounding_text(p) for p in (left, right)]
    text = {
        ext: change(*(s[ext].split() if s[ext] is not None else None for s in side))
        for ext in SIDECARS
    }
    svg = change(
        *(digest(f) if (f := p.with_suffix(".svg")).is_file() else None for p in (left, right))
    )
    # Compare within one render engine. Treat a geometry change separately to
    # avoid aligning, stretching or cropping anything to manufacture a match.
    geometry = (first, a.width, a.height) != (second, b.width, b.height)
    region = None
    areas = []
    different = None
    if not geometry:
        changed = np.any(pixels(a) != pixels(b), axis=-1)
        different = int(changed.sum())
        if different:
            areas = regions(changed)
            xs = np.flatnonzero(changed.any(axis=0))
            ys = np.flatnonzero(changed.any(axis=1))
            region = [int(xs[0]), int(ys[0]), int(xs[-1] + 1), int(ys[-1] + 1)]
    label_changes = {
        k: [before[k], after[k]]
        for k in sorted(before.keys() & after.keys())
        if before[k] != after[k]
    }
    flag = (
        geometry
        or bool(label_changes)
        or bool(different)
        or any(s in ("added", "removed", "changed") for s in [*text.values(), svg])
    )
    result = {
        "review_changes": flag,
        "page_size_changed": geometry,
        "page_points": [first, second],
        "render_dpi": DPI,
        "changed_pixels": different,
        "changed_bounds_px": region,
        "changed_regions": areas,
        "unique_label_type_changes": label_changes,
        "companion_text": text,
        "companion_svg_bytes": svg,
        "pdf_sha256": [digest(p) for p in (left, right)],
    }
    return result, (a, b), side


def review_html(result, pixmaps, side):
    h = html.escape

    def tag(pix):
        raw = base64.b64encode(pix.tobytes("png")).decode("ascii")
        return f'<img alt="Rendered figure" src="data:image/png;base64,{raw}">'

    a, b = pixmaps
    box, detail = "", ""
    if result["changed_bounds_px"]:
        x, y, r, d = result["changed_bounds_px"]

        def outline(bounds):
            x0, y0, x1, y1 = bounds
            u, v = max(x0 - 6, 0), max(y0 - 6, 0)
            w, h = min(a.width, x1 + 6) - u, min(a.height, y1 + 6) - v
            return (
                f'<i style="left:{100 * u / a.width}%;top:{100 * v / a.height}%;'
                f'width:{100 * w / a.width}%;height:{100 * h / a.height}%"></i>'
            )

        areas = result["changed_regions"]
        box = (
            "".join(outline(t["bounds_px"]) for t in areas)
            if len(areas) <= 10
            else outline(result["changed_bounds_px"])
        )
        # Enlarge a localized change. For dispersed edits, reveal the actual
        # differences instead of leaving the reader with a page-sized outline.
        if r - x < a.width * 0.42 and d - y < a.height * 0.42:
            crop = np.s_[max(0, y - 65) : d + 65, max(0, x - 85) : r + 85]

            def enlarge(pix):
                data = pixels(pix)[crop]
                return tag(
                    pdf.Pixmap(pdf.csRGB, data.shape[1], data.shape[0], data.tobytes(), False)
                )

            detail = f"<section><h2>Detail of earlier proof and revision</h2><div class=pair>{enlarge(a)}{enlarge(b)}</div></section>"
        else:
            # Use a light context and high contrast differences.
            image = pixels(b) // 5 + 204
            image[np.any(pixels(a) != pixels(b), axis=-1)] = [154, 19, 63]
            mask = pdf.Pixmap(pdf.csRGB, b.width, b.height, image.tobytes(), False)
            detail = f"<section><h2>Changed pixels in dark red</h2>{tag(mask)}</section>"
    title = (
        "Review changes"
        if result["review_changes"]
        else "No changes detected in the checked content"
    )
    verdict = (
        "Page dimensions changed. Compare the two files at their intended placement."
        if result["page_size_changed"]
        else f"{result['changed_pixels']:,} rendered pixels changed at {DPI} ppi. "
        + ("Outlines locate the affected regions." if box else "")
    )
    rows = []
    if result["unique_label_type_changes"]:
        rows.append("<h3>Font or size changes in uniquely matched labels</h3>")
        for key, (old, new) in result["unique_label_type_changes"].items():
            rows.append(f"<p><b>{h(key)}</b> · {h(old)} → {h(new)}</p>")
    for ext, state in result["companion_text"].items():
        diff = ""
        if state in ("added", "removed", "changed"):
            x, y = ((s[ext] or "").split() for s in side)
            parts = []
            for op, i, j, k, end in difflib.SequenceMatcher(
                None, x, y, autojunk=False
            ).get_opcodes():
                if op == "equal":
                    parts.append(h(" ".join(x[i:j])))
                if op in ("delete", "replace"):
                    parts.append("<del>" + h(" ".join(x[i:j])) + "</del>")
                if op in ("insert", "replace"):
                    parts.append("<ins>" + h(" ".join(y[k:end])) + "</ins>")
            diff = "<p>" + " ".join(parts) + "</p>"
        rows.append(f"<h3>{h(ext)} · {h(state)}</h3>{diff}")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Figure proof comparison</title>
<style>
body{{font:16px/1.6 system-ui;margin:2em auto;padding:0 3%;max-width:1500px;color:#152838}}
main,.pair{{display:grid;grid-template-columns:1fr 1fr;gap:3%}}figure{{margin:0;min-width:0}}
img{{width:100%;display:block;min-width:0}}div{{position:relative}}section img{{max-height:500px;object-fit:contain}}
section{{margin:22px 0;border-block:1px solid #ccc;padding-bottom:20px}}p,h3{{overflow-wrap:anywhere}}
i{{position:absolute;box-sizing:border-box;outline:2px solid #bb5566;pointer-events:none}}
h1{{font:34px Georgia,serif}}h2{{font-size:17px}}del{{background:#ffe8e9}}ins{{background:#c2f2df}}
p{{max-width:95ch}}@media(max-width:750px){{main,.pair{{display:block}}}}
</style><h1>{title}</h1><p>{verdict}</p>
<main><figure><h2>Earlier proof · {result["page_points"][0][0] * 25.4 / 72:.1f} mm wide</h2><div>{tag(a)}{box}</div></figure>
<figure><h2>Revision · {result["page_points"][1][0] * 25.4 / 72:.1f} mm wide</h2><div>{tag(b)}{box}</div></figure></main>
{detail}
{"".join(rows)}
<h3>.svg · {result["companion_svg_bytes"]}</h3>
<p>Compare to the intended edits and verify the science separately. Text comparisons ignore changes in whitespace.
The SVG check compares file bytes only. Inspect SVG appearance separately. The PDF comparison excludes hidden metadata. Recheck the underlying data.
The report contains figure content. Keep it private as appropriate.</p></html>"""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("earlier", type=Path)
    cli.add_argument("revision", type=Path)
    cli.add_argument(
        "--out", type=Path, help="Write an optional standalone HTML report to a new file"
    )
    args = cli.parse_args()
    try:
        result, images, side = summarize(args.earlier, args.revision)
        if args.out:
            if args.out.suffix.lower() != ".html":
                cli.error("Choose a new .html path")
            report = review_html(result, images, side)
            with args.out.open("x", encoding="utf-8") as fp:
                fp.write(report)
    except (OSError, ValueError, RuntimeError) as e:
        cli.error(str(e))
    print(json.dumps(result, indent=2))
    return int(result["review_changes"])


if __name__ == "__main__":
    raise SystemExit(main())
