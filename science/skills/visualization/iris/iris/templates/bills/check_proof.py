#!/usr/bin/env python3
"""Recover measurements from these particular PDFs without importing the plotting code."""

import argparse
import csv
import statistics
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf as pdf
from read_panels import KEY, SEASONS, check_keys_and_estimates, check_landmarks, signed

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from figure_checks import Render, normalize, occurrences, printed_text  # noqa: E402

SOURCE = Path(__file__).with_name("measurements.csv")
COLORS = {color: species or "Pooled" for species, color, shape in KEY.values()}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def group(rgb):
    code = "".join(f"{round(v * 255):02x}" for v in rgb)
    require(code in COLORS, f"Unrecognized group color #{code}")
    return COLORS[code]


def decode(ticks, words, axis):
    # Match each tick to the adjacent printed number, then invert that axis.
    pos, values = [], []
    for tick in ticks:
        x, y, x1, y1 = tick
        near = [
            w
            for w in words
            if w[4].isdigit()
            and (
                (abs((w[0] + w[2]) / 2 - x) < 0.5 and 0 < (w[1] + w[3]) / 2 - y1 < 10)
                if axis == 0
                else (abs((w[1] + w[3]) / 2 - y) < 1 and 0 < x - (w[0] + w[2]) / 2 < 10)
            )
        ]
        require(len(near) == 1, f"Ambiguous tick at {tick}")
        pos.append(tick[axis])
        values.append(int(near[0][4]))
    m, b = statistics.linear_regression(pos, values)
    require(
        max(abs(m * v + b - w) for v, w in zip(pos, values, strict=True)) < 0.001,
        "Nonlinear or mislabeled axis",
    )
    return lambda v: m * v + b


def check_text(path, values, total, ties, illustrated, issues):
    # This independent answer key describes this particular template. Reworded
    # prose requires an author read even when all quoted numbers are correct.
    pooled, n = values["Pooled", "All seasons"]
    within = [
        f"{name} {signed(values[name, 'All seasons'][0])}" for name in KEY if name != "Pooled"
    ]
    reversal = all((r < 0 if name == "Pooled" else r > 0) for (name, _), (r, _) in values.items())
    require(reversal, "Review the direction claim for these data.")
    claim = (
        "Bill length and depth correlate positively within each species and negatively when pooled."
    )
    caption = normalize(path.with_suffix(".caption.txt").read_text(encoding="utf-8"))
    alt = normalize(path.with_suffix(".alt.txt").read_text(encoding="utf-8"))
    for label, content, facts in [
        (
            "caption",
            caption,
            [
                f"Of {total} records, {n} have both measurements.",
                f"The pooled correlation is {signed(pooled)}",
                f"Rings mark the {ties} positions shared by two records each.",
                "Schematic Adélie head"
                if illustrated
                else "Pooled measurements with a dashed fitted line.",
            ],
        ),
        (
            "alt text",
            alt,
            [
                f"For {n} complete records pooled r is {signed(pooled)}.",
                "A schematic shows bill length from base to tip and depth near the base."
                if illustrated
                else "Two scatterplots show the same records before and after grouping by species.",
            ],
        ),
    ]:
        for fact in [claim, *within, *facts]:
            if occurrences(content, fact) != 1:
                issues.append(f"Check {label} against the source. Expected {fact!r} once.")
    return claim, alt


def verify(path):
    with SOURCE.open(encoding="utf-8") as fh:
        source = list(csv.DictReader(fh))
    rows = [r for r in source if "NA" not in (r["length_mm"], r["depth_mm"])]
    require(
        len({(r["season"], r["species"], r["individual"]) for r in source}) == len(source),
        "Repeated source record.",
    )
    issues = []
    with pdf.open(path) as doc:
        require(doc.is_pdf and not doc.needs_pass and len(doc) == 1, "Supply a single-page PDF.")
        page = doc[0]
        require(page.rotation == 0, "Inspect rotated exports separately.")
        drawings = page.get_cdrawings()
        words = page.get_text("words")
        labels = [
            (s["text"], s["bbox"])
            for b in page.get_text("dict", flags=pdf.TEXTFLAGS_TEXT)["blocks"]
            for line in b.get("lines", [])
            for s in line["spans"]
        ]
        render = Render(page)
        if normalize(printed_text(page, render)) != normalize(page.get_text()):
            issues.append("Inspect hidden or obscured PDF characters.")
    text = [w[4] for w in words]
    compact = any(t == "r (n)" for t, b in labels)
    science = path.stem.startswith("bills_science")
    double = "penguin" not in text
    require(not science or double, "Check data-only selection for Science.")
    for trait in ("length", "depth"):
        label = f"Bill {trait} (mm)"
        expected = 2 if double and compact and trait == "depth" else 1
        require(
            sum(t == label for t, b in labels) == expected, f"Check label and units for {label}"
        )
    if not double:
        check_landmarks(drawings, issues)

    raw = [(r["species"], float(r["length_mm"]), float(r["depth_mm"])) for r in rows]
    names = {species: label for label, (species, _, _) in KEY.items()}
    records = defaultdict(list)
    for row, (species, length, depth) in zip(rows, raw, strict=True):
        records[length, depth].append(
            f"{names[species]} {row['sample']} ({row['season']}, {row['individual']})"
        )
    # Locate the 2.3 pt axis ticks, the translucent data marks and the outline rings.
    boxes = [pdf.Rect(d["rect"]) for d in drawings]
    xt = [r for r in boxes if r.width < 0.01 and abs(r.height - 2.3) < 0.01]
    yt = [r for r in boxes if r.height < 0.01 and abs(r.width - 2.3) < 0.01]
    pts = [d for d in drawings if 0 < d.get("fill_opacity", 1) < 0.5]
    fits = [d for d in drawings if abs(d.get("width", 0) - 1.05) < 0.01]
    rings = [
        r for d, r in zip(drawings, boxes, strict=True) if abs(d.get("width", 0) - 0.76) < 0.01
    ]
    panels = 2 if double else 1
    svg = path.with_suffix(".svg")
    if not svg.is_file():
        raise ValueError(f"Missing editable companion {svg.name}")
    tree = ET.parse(svg)
    # The Matplotlib SVG uses PDF points in its viewBox. Check every public
    # sample key against the same axes, including both members of each tie.
    marks = [m for m in tree.iter("{http://www.w3.org/2000/svg}use") if m.get("id")]
    by_id = {m.get("id"): m for m in marks}
    require(len(marks) == len(by_id) == panels * len(rows), "Missing or repeated SVG keys")
    require(
        (len(xt), len(yt), len(pts), len(fits), len(rings))
        == (6 * panels, 5 * panels, len(raw) * panels, 4, 1 + 4 * panels),
        "Incorrect tick, point, fit or ring count",
    )
    require(
        {group(line["color"]) for line in fits} == set(COLORS.values()),
        "Expected one fit per species and one pooled fit.",
    )
    for i in range(panels):
        x = decode(xt[6 * i : 6 * i + 6], words, 0)
        y = decode(yt[5 * i : 5 * i + 5], words, 1)

        def center(rect, x=x, y=y):
            a, b, c, d = rect
            return round(x((a + c) / 2), 3), round(y((b + d) / 2), 3)

        pooled_only = double and i == 0
        prefix = "pooled" if pooled_only else "split"
        for row, (name, length, depth) in zip(rows, raw, strict=True):
            key = f"{prefix}-{name}-{row['sample']}"
            require(key in by_id, f"Missing SVG mark {key}")
            m = by_id[key]
            require("x" in m.attrib and "y" in m.attrib, f"Missing SVG position for {key}")
            require(
                abs(x(float(m.get("x"))) - length) < 0.001
                and abs(y(float(m.get("y"))) - depth) < 0.001,
                f"Check SVG position for {key}",
            )
            ids = ", ".join(records[length, depth])
            title = f"{ids}. Length {length:.1f} mm, depth {depth:.1f} mm."
            require(m.findtext("{*}title", "") == title, f"Check SVG title for {key}")
        expected = Counter(("Pooled" if pooled_only else g, u, v) for g, u, v in raw)
        data = pts[i * len(raw) : (i + 1) * len(raw)]
        flat = {center(d["rect"]) for d in data if not render.visible(pdf.Rect(d["rect"]))}
        if flat:
            issues.append(
                f"Inspect {len(flat)} featureless point locations in plot {i + 1}, including {sorted(flat)[:5]}."
            )
        for mark in data:
            expected_shape = (
                "cccccccc"
                if pooled_only or group(mark["fill"]) == "Adelie"
                else ("lll" if group(mark["fill"]) == "Chinstrap" else "re")
            )
            require(
                "".join(item[0] for item in mark["items"]) == expected_shape,
                f"Check the marker shape at {center(mark['rect'])}",
            )
        observed = Counter((group(d["fill"]), *center(d["rect"])) for d in data)
        require(
            observed == expected,
            f"Incorrect coordinates, multiplicities or species in plot {i + 1}",
        )
        if science:
            require(min(pdf.Rect(d["rect"]).width for d in data) >= 5.99, "Small Science marker")
        tied = Counter((u, v) for (_, u, v), count in expected.items() if count == 2)
        require(
            Counter(map(center, rings[1 + 4 * i : 5 + 4 * i])) == tied,
            "Misplaced or missing overlap rings",
        )
        for line in fits:
            label = group(line["color"])
            if double and pooled_only != (label == "Pooled"):
                continue
            dashed = not line["dashes"].replace(" ", "").startswith("[]")
            require(dashed == (label == "Pooled"), f"Check line style for {label}.")
            xs, ys = zip(*[(u, v) for g, u, v in raw if label in (g, "Pooled")], strict=True)
            slope, intercept = statistics.linear_regression(xs, ys)
            _, a, b = line["items"][0]
            for point, value in [(a, min(xs)), (b, max(xs))]:
                require(
                    abs(x(point[0]) - value) < 0.001
                    and abs(y(point[1]) - slope * value - intercept) < 0.001,
                    f"Incorrect fit endpoint for {label}",
                )

    # Recompute all 16 estimates from the CSV. Read the graphic and numbers
    # independently at each row and column rather than trusting stream order.
    values = {}
    for heading, season in SEASONS.items():
        for name, (species, _, _) in KEY.items():
            subset = [
                pair[1:]
                for pair, row in zip(raw, rows, strict=True)
                if species in (None, pair[0]) and season in (None, row["season"])
            ]
            values[name, heading] = (
                statistics.correlation(*zip(*subset, strict=True)),
                len(subset),
            )
    check_keys_and_estimates(drawings, labels, values, issues, compact, render)
    claim, alt = check_text(path, values, len(source), len(tied), not double, issues)
    if (
        normalize(tree.findtext("{*}title", "")) != claim
        or normalize(tree.findtext(".//{*}description", "")) != alt
    ):
        issues.append("Check the SVG title and description against the caption and alt text.")
    require(not issues, "\n".join(issues))
    print(
        f"{path.name}   {len(pts)} points, {len(rings) - 1} shared positions, "
        "4 fits, 16 correlation graphics and counts, species keys and companion claims verified"
    )


def verify_detail(path):
    with SOURCE.open(encoding="utf-8") as fp:
        rows = [r for r in csv.DictReader(fp) if r["length_mm"] != "NA" and r["depth_mm"] != "NA"]
    truth = defaultdict(list)
    for r in rows:
        x, y = float(r["length_mm"]), float(r["depth_mm"])
        if 44.35 <= x <= 45.95 and 14.1 <= y <= 14.9:
            truth[x, y].append(r["sample"])
    with pdf.open(path) as doc:
        require(len(doc) == 1, "Expected a one-page detail.")
        p = doc[0]
        render = Render(p)
        require(
            normalize(printed_text(p, render)) == normalize(p.get_text()),
            "Inspect obscured detail text.",
        )
        drawing = p.get_cdrawings()
        text = p.get_text("dict", flags=pdf.TEXTFLAGS_TEXT)
    labels = [
        (s["text"], pdf.Rect(s["bbox"]))
        for b in text["blocks"]
        for line in b.get("lines", [])
        for s in line["spans"]
    ]

    def axis(lo, hi, k):
        pairs = [
            ((r[k] + r[k + 2]) / 2, float(t))
            for t, r in labels
            if "." in t and t.replace(".", "", 1).isdigit() and lo < float(t) < hi
        ]
        m, b = statistics.linear_regression(*zip(*pairs, strict=True))
        return lambda v: round(m * v + b, 2)

    require(
        all(any(t == f"Bill {trait} (mm)" for t, b in labels) for trait in ("length", "depth")),
        "Check detail axis labels and units.",
    )
    fx, fy = axis(44, 46, 0), axis(14, 15, 1)
    squares, shared = {}, []
    for mark in drawing:
        box = pdf.Rect(mark["rect"])
        x, y = (box.tl + box.br) / 2
        key = (fx(x), fy(y))
        if mark["type"] == "fs" and abs(box.width - 4.9) < 0.01:
            require(render.visible(box), f"Inspect empty detail marker {key}")
            near = [t for t, r in labels if 0 < x - r.x1 < 10 and abs((r.y0 + r.y1) / 2 - y) < 1]
            if len(near) != 1 or key in squares:
                raise ValueError((key, near))
            squares[key] = near[0].split(", ")
        if mark["type"] == "s" and abs(box.width - 9.8) < 0.01:
            shared.append(key)
    if squares != truth or sorted(shared) != sorted(k for k, v in truth.items() if len(v) > 1):
        raise ValueError((squares, truth, shared))
    with path.with_suffix(".csv").open(encoding="utf-8") as stream:
        exported = [
            (r["species"], r["sample"], float(r["length_mm"]), float(r["depth_mm"]))
            for r in csv.DictReader(stream)
        ]
    expected = [("Gentoo", sample, x, y) for (x, y), ids in truth.items() for sample in ids]
    require(
        Counter(exported) == Counter(expected), "Check the IDs and measurements in the detail CSV."
    )
    alt = normalize(path.with_suffix(".alt.txt").read_text(encoding="utf-8"))
    svg = ET.parse(path.with_suffix(".svg"))
    require(
        normalize(svg.findtext(".//{*}description", "")) == alt, "Check the detail SVG description."
    )
    caption = normalize(path.with_suffix(".caption.txt").read_text(encoding="utf-8"))
    require("44.35–45.95 mm and depth 14.1–14.9 mm" in caption, "Check the detail caption window.")
    ((length, depth),) = shared
    (other,) = [v for u, v in truth if u == length and v != depth]
    for fact in [
        f"{len(expected)} Gentoo records occupy {len(truth)} positions.",
        f"Samples {' and '.join(truth[length, depth])} both measure {length:g} by {depth:g} mm.",
        f"Sample {truth[length, other][0]} has the same length and a depth of {other:g} mm.",
    ]:
        require(fact in alt, f"Check the detail description for {fact}")
    print(
        f"{sum(map(len, squares.values()))} record labels and {len(squares)} positions verified. Shared position {shared}."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "proofs",
        type=Path,
        nargs="+",
        help="Generated Palmer PDFs with their SVG and text companions",
    )
    parser.add_argument("--detail", type=Path, help="Optional labeled detail PDF")
    args = parser.parse_args()
    try:
        for proof in args.proofs:
            verify(proof)
        if args.detail:
            verify_detail(args.detail)
    except (ValueError, RuntimeError, OSError, ET.ParseError) as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
