"""Six specimen comparisons and a linked supplement at 183 mm. See illustrated-series.md."""

import argparse
import csv
import math
import statistics
import sys
from pathlib import Path

import measure
import numpy as np
from matplotlib.patches import PathPatch
from matplotlib.path import Path as VectorPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import figures as fg
from art import component
from canvas import (
    INK,
    MID,
    RULE,
    Canvas,
    Style,
    lanes,
    palette,
    require,
    scale,
    shade,
    tint,
)
from series import Box, bracket, end_labels, expansion, tag

BLUE, ROSE, GOLD = palette("deep_three")
LEAF = palette("ink_pine_teal")[2]
EXTRA = tint(GOLD, 0.44)
GRAY = "#72777a"


@component
def silhouette(p, leaf, x, y, width, height, mode="both"):
    """Fit the mask and its envelope with a single rigid scale, preserving the native orientation."""
    corners = np.array(leaf.hull)
    origin = corners.min(axis=0)
    size = corners.max(axis=0) - origin
    ratio = min(width / size[0], height / size[1])

    def transform(points):
        return (np.array(points) - origin - size / 2) * ratio + (x, y)

    gid = p.record(
        leaf.key, x, y, float(leaf.filled), "outline", view=mode, mm_per_pixel=float(ratio)
    )
    if mode == "both":
        p.poly(transform(corners), EXTRA, shade(GOLD, 0.73), 0.42, gid=gid + "-hull")
    paths = []
    for loop in leaf.loops:
        path = VectorPath(transform(loop + [loop[0]]), closed=True)
        paths.append(path)
    # The opposite winding of interior holes preserves background within a mask.
    obj = PathPatch(VectorPath.make_compound_path(*paths))
    if mode == "icon":
        p.patch(obj, MID, "none", 0, gid)
    else:
        p.patch(obj, LEAF, shade(BLUE, 0.72), 0.35, gid)
    return {"center": (x, y), "id": leaf.key}


def endpoints(group):
    # Equal values use specimen ID to choose which example to draw. Ranks keep ties.
    order = sorted(group, key=lambda f: (f.filled, f.key))
    return order[0], order[-1]


def symbol(p, x, y, kind, gid=None):
    if kind == "other":
        p.oval(x, y, 1.68, 1.68, GRAY, MID, 0.28, gid)
    else:
        p.dot(x, y, 2.14, ROSE, "diamond", open=kind == "low", gid=gid)


def enlarged_ticks(low, high):
    """Readable local scale. Keep the full 0–100 ruler above each expanded span."""
    gap = max((high - low) * 0.055, 0.025)
    for power in range(-2, 3):
        for multiple in (1, 2, 2.5, 5):
            step = multiple * 10.0**power
            first = max(0, math.floor((low - gap) / step))
            last = min(round(100 / step), math.ceil((high + gap) / step))
            if 1 <= last - first <= 5:
                return [round(i * step, 6) for i in range(first, last + 1)]
    raise ValueError("Check percentage limits.")


def evidence(p, box, group):
    x, y = box.x, box.y
    tag(p, x, y + 2)
    p.text(x + 5, y + 2, group[0].species, align="left", italic=True, span=box.w - 19)
    p.text(x + box.w - 1, y + 2, f"n = {len(group)}", p.s.small, align="right")
    lo, hi = endpoints(group)
    for cell, f, kind in zip(box.split([1, 1], 1.4), (lo, hi), ("low", "high"), strict=True):
        center = cell.x + cell.w / 2
        silhouette(p, f, center, y + 18.3, cell.w - 3, 23.6)
        symbol(p, center - 10.8, y + 34, kind)
        p.text(center - 5.1, y + 34, f.key, p.s.small, bold=True)
        p.text(center + 5.75, y + 34, f"{float(100 * f.filled):.2f}%")
    xx = x + 3
    end = x + box.w - 3
    ticks = enlarged_ticks(float(100 * lo.filled), float(100 * hi.filled))
    bounds = (ticks[0], ticks[-1])
    rail = scale(0, 100, xx, end)
    window = (rail(bounds[0]), rail(bounds[1]))
    p.rule(xx, y + 40, end, y + 40, RULE, 0.62)
    p.rule(window[0], y + 40, window[1], y + 40, INK, 1.8)
    p.text(xx - 0.7, y + 40, "0", 6.1, "right", c=MID)
    p.text(end + 0.7, y + 40, "100", 6.1, "left", c=MID)
    expansion(p, window, (xx, end), y + 40.25, y + 46.4)

    p.axis(xx, end, y + 56.5, bounds, positions=ticks)
    place = scale(*bounds, xx, end)
    centers = [place(float(100 * f.filled)) for f in group]
    levels, count = lanes(centers, 2.48, [f.key for f in group])
    require(count <= 4, "Too many stacked specimens. Widen the plot or draw a second row.")
    for f, cx, level in zip(group, centers, levels, strict=True):
        kind = "low" if f.key == lo.key else "high" if f.key == hi.key else "other"
        cy = y + 51.5 + 2.42 * (level - (count - 1) / 2)
        gid = p.record(f.key, cx, cy, float(100 * f.filled), "point", role=kind, limits=bounds)
        symbol(p, cx, cy, kind, gid)
    p.text(x + box.w / 2, y + 65.2, "Convex hull filled (%) · local scale", p.s.small)


def cases(p, groups):
    for x, label, c, edge in (
        (2, "Leaf mask", LEAF, BLUE),
        (27, "Rest of convex hull", EXTRA, shade(GOLD, 0.72)),
    ):
        p.box(x, 2, 3.4, 2.2, c, edge, 0.42)
        p.text(x + 5, 3.1, label, p.s.small, "left")
    for x, kind, label in (
        (70, "low", "Lowest"),
        (90, "high", "Highest"),
        (111, "other", "Other leaves"),
    ):
        symbol(p, x, 3.1, kind)
        p.text(x + 2.6, 3.1, label, p.s.small, "left")
    p.text(
        181.5,
        3.6,
        "Leaves resized individually.\nCompare ranges in companion b.",
        6.2,
        "right",
        c=MID,
    )
    rows = Box(1.7, 10, 179.6, 142).split([1, 1], 6, vertical=True)
    cells = [c for r in rows for c in r.split([1, 1, 1], 6.7)]
    for box, group in zip(cells, groups, strict=True):
        evidence(p, box, group)
    p.rule(1.5, 80.8, 181.5, 80.8, RULE, 0.46)
    n = sum(map(len, groups))
    ranges = " ".join(
        f"{g[0].species} {float(100 * endpoints(g)[0].filled):.2f} to {float(100 * endpoints(g)[1].filled):.2f}%."
        for g in groups
    )
    return (
        (
            f"How much of the convex hull does each leaf fill? "
            f"Six groups of {n} specimens in total. Teal is the foreground of the original binary mask. "
            "Gold shows the area added by the convex hull of all foreground pixel corners. "
            "Each silhouette is fitted independently to show shape. Sizes are not comparable. "
            "Open and solid diamonds identify the lowest and highest observed percentages within each "
            "species. If tied, the first and last IDs in value order identify the illustrated examples. "
            "The upper rule is 0 to 100%. The dark segment expands into the local axis below. "
            "Each point represents one leaf. Stacking separates close values without changing their "
            "horizontal positions. The companion figure compares all six species on a common scale."
        ),
        (
            f"Six pairs of leaf silhouettes above individual observations for {n} specimens. "
            f"The lower axes have different scales. Ranges by species. {ranges}"
        ),
    )


def method(p, f):
    """Carry the largest absolute difference from measurement to its matrix cell."""
    tag(p, 1.5, 3.5)
    bracket(p, 8, 69, 3.5, "Specimen " + f.key)
    bracket(p, 77, 181, 3.5, "Largest absolute difference")
    for x, mode, title, value in (
        (21, "mask", "Leaf area", f.pixels),
        (55, "both", "Hull area", f.area),
    ):
        silhouette(p, f, x, 14.7, 23, 16.2, mode)
        p.text(x, 25.8, title, p.s.small)
        number = f"{int(value):,}" if value == int(value) else f"{float(value):,.1f}"
        p.text(x, 30.2, number + " px²", p.s.small, bold=True)
    for x in (37.5, 73):
        p.rule(x - 3, 14.7, x + 2, 14.7, INK)
        p.poly([(x + 1.6, 14), (x + 3.6, 14.7), (x + 1.6, 15.4)], INK, "none", 0)
    p.text(92, 9, "Mask calculation", bold=True)
    p.text(92, 15.5, "100 × leaf area", p.s.small)
    p.rule(82, 17.9, 102, 17.9, INK, 0.45)
    p.text(92, 20.3, "Hull area", p.s.small)
    p.text(92, 27.4, f"{float(100 * f.filled):.2f}%", bold=True)
    p.text(126, 9, "Published table", bold=True)
    p.text(126, 17.9, "100 × solidity", p.s.small)
    p.text(126, 27.4, f"{float(100 * f.reference):.2f}%", bold=True)
    p.text(163, 9, "Table − mask", bold=True)
    p.text(163, 17.9, "Percentage points", p.s.small)
    p.text(163, 27.4, f"{float(f.difference):+.2f}".replace("-", "−"), bold=True)
    p.rule(1.5, 34.5, 181.5, 34.5, RULE, 0.45)


def summary(p, groups, focus):
    p.heading(1.5, 39, "Mask median (range), %", 56)
    p.heading(85, 39, "Table − mask (percentage points)", 145)
    p.text(180.5, 39, "Specimen number", p.s.small, "right")
    x0, x1 = 34, 78
    xx = scale(40, 100, x0, x1)
    require(all(f.filled >= 0.4 for g in groups for f in g), "Broaden the summary scale below 40%.")
    for tick in [40, 60, 80, 100]:
        p.rule(xx(tick), 45, xx(tick), 101, RULE, 0.32)
    p.axis(x0, x1, 101, (40, 100), positions=[40, 60, 80, 100])
    p.text((x0 + x1) / 2, 108.5, "Convex hull filled (%)", p.s.small)
    cell = 6.0
    for j in range(16):
        p.text(88 + j * cell, 44.5, f"{j + 1:02}", 6.0)
    limit = max(0.01, max(abs(float(f.difference)) for g in groups for f in g))
    for row, g in enumerate(groups):
        y = 51.3 + 9.12 * row
        p.text(1.5, y, g[0].group, p.s.small, "left", bold=True)
        p.text(6, y - 1.9, g[0].species, p.s.small, "left", italic=True, span=26.5)
        values = [100 * float(f.filled) for f in g]
        median = statistics.median(values)
        detail = f"{median:.2f} ({min(values):.2f}–{max(values):.2f})"
        p.text(6, y + 1.95, detail, 6.0, "left", c=MID, span=26.5)
        p.rule(xx(min(values)), y, xx(max(values)), y, BLUE, 1.02)
        p.rule(
            xx(median),
            y - 1.7,
            xx(median),
            y - 0.27,
            INK,
            0.85,
            gid=p.record(g[0].group, xx(median), y - 0.985, median, "median", n=len(g)),
        )
        for f in g:
            cx = 88 + (int(f.specimen) - 1) * cell
            silhouette(p, f, cx, y - 1.95, 5, 4.15, "icon")
            delta = float(f.difference)
            fc = tint(ROSE if delta > 0 else BLUE, 0.62 * abs(delta) / limit)
            key = p.record(f.key, cx, y + 2.05, delta, "cell")
            p.box(cx - 2.94, y + 0.36, 5.88, 3.38, fc, "none", 0, gid=key)
            value = f"{delta:.2f}".replace("-", "−")
            size = next(
                (s for s in (6.1, 5.8, 5.5, 5.25, 5.05) if p.s.extent(value, s) <= 5.65), None
            )
            require(size is not None, "The differences need wider cells. Split the matrix.")
            p.text(cx, y + 2.05, value, size, span=5.65)
            if f.key == focus.key:
                p.box(cx - 2.94, y + 0.36, 5.88, 3.38, "none", INK, 0.65)
    p.text(
        85,
        106,
        "Leaves resized individually. Boxed value from a. Blanks have no specimen.",
        p.s.small,
        "left",
    )
    p.rule(1.5, 112, 181.5, 112, RULE, 0.48)


def rank_panels(p, groups):
    for x, label, ink in ((122, "Same rank", RULE), (149, "Changed rank", ROSE)):
        p.rule(x, 116, x + 5, 116, ink, 0.95)
        p.text(x + 6.5, 116, label, p.s.small, "left")
    changes = 0
    for box, g in zip(Box(1.6, 121, 179.8, 44).split([1] * 6, 2.7), groups, strict=True):
        x0, x1 = box.x + 6.8, box.x + box.w - 6.8
        tag(p, box.x, 122)
        p.text(box.x + 4.4, 122, g[0].group, p.s.small, align="left", bold=True)
        p.text(
            box.x + 8.5, 122, g[0].species.split()[0], align="left", italic=True, span=box.w - 8.5
        )
        for x, label in ((x0, "Mask"), (x1, "Table")):
            p.text(x, 127, label, 6.15)
        left, right = measure.ranks(g, "filled"), measure.ranks(g, "reference")
        yy = scale(1, len(g), 131.5, 160.5)
        moved = [f for f in g if left[f.key] != right[f.key]]
        changes += len(moved)
        for changed in (False, True):
            for f in g:
                a, b = left[f.key], right[f.key]
                if (a != b) != changed:
                    continue
                center = (x0 + x1) / 2
                gid = p.record(f.key, center, (yy(a) + yy(b)) / 2, [a, b], "rank")
                color = ROSE if changed else RULE
                p.rule(x0, yy(a), x1, yy(b), color, 0.82 if changed else 0.58, gid=gid)
                for x, y in ((x0, yy(a)), (x1, yy(b))):
                    p.oval(x, y, 0.84, 0.84, color)
        for x, ranks, to_right in ((x0, left, False), (x1, right, True)):
            end_labels(
                p,
                x,
                [(yy(ranks[f.key]), f.specimen) for f in moved],
                131,
                161,
                right=to_right,
                reach=2.15,
            )
        p.text((x0 + x1) / 2, 165.4, f"{len(moved)}/{len(g)} changed", p.s.small)
    bracket(
        p,
        2,
        116,
        116,
        f"Within species, lowest rank at top · {changes} of {sum(map(len, groups))} leaves changed rank",
    )
    return changes


def companion(p, groups):
    sample = [f for g in groups for f in g]
    focus = max(sample, key=lambda f: abs(f.difference))
    method(p, focus)
    summary(p, groups, focus)
    changed = rank_panels(p, groups)
    return (
        (
            "Two readings of leaf solidity. (a) Worked example with the largest absolute difference. "
            "Mask area counts unit squares. Hull area uses their outside corners. The table reports "
            "solidity as a fraction. Values are converted to percentages before subtraction. "
            "(b) Horizontal lines span observed mask values. Vertical ticks mark medians on one common scale. "
            "(c) The row code and column number give each specimen ID. Darker shading marks a larger "
            "absolute difference. Berry is positive and navy negative. Miniatures are normalized for shape. "
            "(d–i) Each line connects one specimen's ranks within its species, using unrounded values and "
            "midranks for ties. Labels identify specimens that changed position. Counts refer to leaves. "
            "The comparison makes no assumption about the algorithm behind the published values."
        ),
        f"The largest absolute difference occurs at {focus.key} ({focus.species}). The table reports "
        f"{float(100 * focus.reference):.2f}% and the mask gives {float(100 * focus.filled):.2f}%. "
        f"The matrix contains {len(sample)} leaves. {changed} change rank between the two measures. "
        "Mask medians by species. "
        + " ".join(
            f"{g[0].species} {float(100 * statistics.median(f.filled for f in g)):.2f}%."
            for g in groups
        ),
    )


def build(out, source):
    groups, credit = measure.load(source)
    measure.export(groups, out / "measurements.csv")
    with (out / "measurements.csv").open(encoding="utf-8") as stream:
        records = list(csv.DictReader(stream))
    style = Style("nature", 183)
    for name, draw, height in (("cases", cases, 153), ("companion", companion, 169)):
        p = Canvas(style, height)
        try:
            caption, alt = draw(p, groups)
            p.check()
            directory = out / name
            directory.mkdir()
            inputs = [
                source / "specimens.csv",
                source / "masks.zip",
                HERE / "plate.py",
                HERE / "measure.py",
            ]
            spec = {
                "family": "series",
                "journal": "nature",
                "width_mm": 183,
                "design": name,
                "simulated": False,
            }
            assets = {
                "inputs": {f.name: fg.sha(f) for f in inputs},
                "tables": {},
                "notes": [credit],
            }
            labels = {
                r["id"]: (
                    f"{r['id']} · {r['species']} · mask {float(r['mask_pct']):.5f}% · "
                    f"table {float(r['table_pct']):.3f}% · ranks {float(r['mask_rank']):g} and {float(r['table_rank']):g}"
                )
                for r in records
            }
            assets["mark_labels"] = {
                m["svg_id"]: labels[m["key"]] for m in p.evidence if m["key"] in labels
            }
            proof = fg.save((p, records, caption + " " + credit, alt, assets, spec), directory)
            require(not proof["fixes"], str(proof["fixes"]))
            print(name, proof["placed_mm"], proof["review"])
        finally:
            fg.plt.close(p.fig)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--input", type=Path, default=HERE / "input", help="Folder with specimens.csv and masks.zip"
    )
    cli.add_argument("--out", type=Path, required=True, help="New output directory")
    args = cli.parse_args()
    fg.transaction(args.out, lambda out: build(out, args.input))
