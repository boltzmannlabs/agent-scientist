#!/usr/bin/env python3
"""Recover the illustrated dimensions and ratios from either version of the spore plate."""

import argparse
import csv
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import pymupdf as pdf

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from figure_checks import Render, normalize, printed_text  # noqa: E402

DATA = Path(__file__).with_name("simulated.csv")
COLORS = {"gills": "#041840", "pores": "#993052"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def one(items, label):
    require(len(items) == 1, f"Expected one {label}, found {len(items)}.")
    return items[0]


def center(r):
    return (r[0] + r[2]) / 2, (r[1] + r[3]) / 2


def read_plate(path, source=DATA):
    # This reader is for the bundled layouts. It deliberately imports neither drawing script.
    groups = defaultdict(dict)
    with source.open(encoding="utf-8") as stream:
        rows = csv.DictReader(stream)
        fields = {"body", "spore", "length_um", "width_um", "surface"}
        require(fields.issubset(rows.fieldnames or []), "Use the columns in simulated.csv.")
        for row in rows:
            body, number = row["body"], row["spore"]
            require(all(row.get(k) is not None for k in fields), "Incomplete CSV row.")
            require(row["surface"] in COLORS, f"Check the surface for {body}.")
            require(number not in groups[body], f"Duplicate record {body} {number}.")
            groups[body][number] = row
    require(set(groups) == {f"{g}{n}" for g in "GP" for n in "1234"}, "Check body IDs.")
    with pdf.open(path) as doc:
        require(doc.is_pdf and not doc.needs_pass and len(doc) == 1, "Expected a one-page PDF.")
        page = doc[0]
        require(not page.rotation, "Use the original page orientation.")
        ink = Render(page)
        text = normalize(printed_text(page, ink))
        require(text == normalize(page.get_text()), "Inspect hidden or obscured text.")
        words = [(t, *center(box)) for *box, t, _, _, _ in page.get_text("words")]
        paths = [(d, pdf.Rect(d["rect"])) for d in page.get_cdrawings()]

    def at(label, left=0, right=float("inf")):
        return one([(x, y) for t, x, y in words if t == label and left < x < right], label)

    def shapes(width):
        return [r for d, r in paths if abs(d.get("width", 0) - width) < 0.01]

    # Find the calibration on the page. Both Cairo and Matplotlib describe a
    # stroked path by its centerline, so don't add the stroke to either diameter.
    column, header = at("Body")
    last, _ = at("Median")
    bar = one([r for r in shapes(2) if r.y0 > header and r.height < 0.01], "scale bar")
    unit = [t for t, x, y in words if bar.x1 < x < bar.x1 + 25 and abs(y - bar.y0) < 2]
    require(unit == ["5", "µm"] and ink.visible(bar + (0, -1.5, 0, 1.5)), "Check the 5 µm scale.")
    scale = bar.width / 5
    require(scale > 0, "Check scale bar length.")
    columns = {t: x for t, x, y in words if t.isdigit() and abs(y - header) < 2}
    require(set(columns) == set("12345"), "Check the five spore IDs.")

    # Use the five physical tick strokes and the numbers printed beside them.
    ticks = sorted(r.x0 for d, r in paths if r.width < 0.01 and 2 < r.height < 4 and r.y0 > header)
    require(len(ticks) == 5 and ticks[-1] > ticks[0], "Check the ratio ticks.")
    for index, x in enumerate(ticks):
        label = f"{1 + index / 2:.1f}"
        at(label, x - 1, x + 1)
        require(abs(x - ticks[0] - index * (ticks[-1] - ticks[0]) / 4) < 0.02, "Uneven ticks.")

    def ratio(x):
        return 1 + 2 * (x - ticks[0]) / (ticks[-1] - ticks[0])

    def check_ring(mark, width):
        ring = one(
            [r for r in shapes(width) if math.dist(center(r), center(mark)) < 0.03],
            "highlight for G3 spore 2",
        )
        require(ring.contains(mark) and ink.visible(ring, "#bd820e"), "Inspect the highlight.")

    ellipses = [r for r in shapes(0.8) if r.y0 > header and r.x1 < ticks[0]]
    dots = [r for d, r in paths if d["type"] == "f" and r.y0 > header and 10 < r.width < 11]
    ranges = [r for r in shapes(0.85) if r.y0 > header]
    count = 0
    for body, rows in groups.items():
        require(rows.keys() == columns.keys(), f"Check source IDs in {body}.")
        _, y = at(body, column - 4, column + 4)
        values = []
        for number, row in rows.items():
            label = f"{body} spore {number}"
            x = columns[number]
            cell = [r for r in ellipses if abs(center(r)[0] - x) < 1 and abs(center(r)[1] - y) < 2]
            ids = [
                (u, v)
                for t, u, v in words
                if t == number and ticks[0] - 2 < u < last and abs(v - y) < 10
            ]
            length = float(row["length_um"])
            require(math.isfinite(length) and length > 0, f"Check source length for {label}.")
            if not row["width_um"]:
                partial = " ".join(t for t, u, v in words if abs(u - x) < 17 and abs(v - y) < 3)
                require(
                    not ids and not cell and partial == f"{length:g} × NA",
                    f"Check missing width for {label}.",
                )
                continue
            width = float(row["width_um"])
            require(0 < width <= length, f"Check source width for {label}.")
            shape = one(cell, f"ellipse for {label}")
            require(
                abs(shape.width / scale - length) < 0.02
                and abs(shape.height / scale - width) < 0.02,
                f"Scaled dimensions disagree for {label}.",
            )
            u, v = one(ids, f"ratio ID for {label}")
            dot = one(
                [r for r in dots if abs(center(r)[0] - u) < 1 and abs(center(r)[1] - v) < 1],
                f"ratio dot for {label}",
            )
            color = COLORS[row["surface"]]
            require(
                ink.visible(shape, color) and ink.visible(dot, color),
                f"Check visible shapes for {label}.",
            )
            value = length / width
            require(abs(ratio(center(dot)[0]) - value) < 0.001, f"Wrong ratio for {label}.")
            if (body, number) == ("G3", "2"):
                check_ring(shape, 1.6)
                check_ring(dot, 1.5)
            values.append(value)
            count += 1

        require(values, f"Missing all widths in {body}.")
        line = one([r for r in ranges if abs(r.y0 - y) < 2], f"range for {body}")
        require(
            abs(ratio(line.x0) - min(values)) < 0.001 and abs(ratio(line.x1) - max(values)) < 0.001,
            f"Check range for {body}.",
        )
        median = [t for t, u, v in words if abs(u - last) < 2 and abs(v - y) < 2]
        require(median == [f"{statistics.median(values):.2f}"], f"Check median for {body}.")
    require(
        len(ellipses) == len(dots) == count and len(ranges) == len(groups),
        "Check unassigned marks.",
    )

    # The enlarged example has its own magnification. Check its aspect ratio
    # and both bracket endpoints, never the 5 µm calibration from panel c.
    example = groups["G3"]["2"]
    require(example["width_um"], "The enlarged record needs a width.")
    length, width = (float(example[k]) for k in ("length_um", "width_um"))
    for phrase in (
        "G3 · spore 2",
        f"Length {length:g} µm",
        f"Width {width:g} µm",
        f"{length:g} / {width:g} = {length / width:.2f}",
    ):
        require(phrase in text, f"Check the enlargement label {phrase}.")
    view = one([r for r in shapes(0.8) if r.y1 < header and r.x0 > ticks[0]], "enlargement")
    check_ring(view, 1.6)
    require(abs(view.width / view.height - length / width) < 0.001, "Distorted enlargement.")
    brackets = [
        r
        for d, r in paths
        if r.y1 < header and r.x0 > ticks[0] and d["type"] == "s" and len(d["items"]) == 3
    ]
    require(len(brackets) == 2, "Check measurement brackets.")
    for k, guide in enumerate(sorted(brackets, key=lambda r: r.y0)):
        require(
            all(abs(view[i] - guide[i]) < 0.02 for i in (k, k + 2)), "Bracket misses the ellipse."
        )
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdfs", nargs="+", type=Path)
    parser.add_argument("--source", type=Path, default=DATA)
    args = parser.parse_args()
    try:
        for path in args.pdfs:
            n = read_plate(path, args.source)
            print(
                f"{path.name}   {n} pairs of dimensions and ratios, row ranges, medians and enlargement verified."
            )
    except (ValueError, RuntimeError, OSError) as error:
        parser.error(str(error))
