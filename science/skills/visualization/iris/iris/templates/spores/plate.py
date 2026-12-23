#!/usr/bin/env python3
"""Illustrate simulated spore measurements. Run this file from an output directory.

Cite Steenwyk & Rokas (2021), doi:10.1128/MRA.00871-21, and Hunter (2007).
Keep mushrooms.py and simulated.csv next to this file.
"""

from importlib.metadata import version
from pathlib import Path
from xml.dom import minidom

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Circle, Ellipse, Rectangle
from mushrooms import mushroom, tint
from pypubfigs import theme_simple

SAMPLE = ("G3", 2)
SCALE = 3.1  # drawing units per µm in panel c
BODIES = [f"{prefix}{i}" for prefix in "GP" for i in range(1, 5)]
BLUE, ROSE, GOLD = ("#041840", "#993052", "#bd820e")  # deep_three
COLORS = {"gills": BLUE, "pores": ROSE}
INK = "0.12"
RULE = "0.8"


def records(file):
    """One row per spore. Require explicit placeholders for incomplete observations."""
    df = pd.read_csv(file).set_index(["body", "spore"])
    keys = pd.MultiIndex.from_product([BODIES, range(1, 6)], names=df.index.names)
    if not df.index.is_unique or len(df) != len(keys) or not keys.isin(df.index).all():
        raise ValueError("This layout needs 8 fruiting bodies with spore IDs 1–5")
    df = df.reindex(keys)
    if df.surface.tolist() != ["gills"] * 20 + ["pores"] * 20:
        raise ValueError("Check the surface labels and body IDs")
    dims = df[["length_um", "width_um"]]
    if (dims <= 0).any().any() or np.isinf(dims).any().any() or (df.length_um < df.width_um).any():
        raise ValueError("Use positive, finite dimensions with length >= width")
    df["ratio"] = df.length_um / df.width_um
    if pd.isna(df.loc[SAMPLE, "ratio"]) or df.groupby(level=0).ratio.count().min() == 0:
        raise ValueError("Select a complete example and at least one measured spore per body")
    if df.ratio.max() > 3 or df.length_um.max() > 15 or df.width_um.max() > 9:
        raise ValueError("Expand the ratio axis or rescale the drawings before plotting")
    return df


def x_ratio(q):
    return 394 + 158 * (q - 1)


def position(body, row):
    """Stack neighbors along y only. Return the row height with the actual marks."""
    ratios = row.ratio.dropna().sort_values(kind="stable", key=lambda s: s.round(12))
    xs = x_ratio(ratios.to_numpy())
    # Within each cluster, reuse a lane only after a full symbol width.
    # Reserve extra space for the double ring around the worked example.
    offsets = np.zeros(len(xs))
    for group in np.split(np.arange(len(xs)), np.flatnonzero(np.diff(xs) >= 22) + 1):
        highlighted = body == SAMPLE[0] and SAMPLE[1] in ratios.index[group]
        gap = 22 if highlighted else 18.5
        xs_group = xs[group]
        lanes = max(np.count_nonzero((xs_group >= x) & (xs_group < x + gap)) for x in xs_group)
        offsets[group] = (np.arange(len(group)) % lanes - (lanes - 1) / 2) * gap
    off_center = body == SAMPLE[0] and offsets[ratios.index.get_loc(SAMPLE[1])] != 0
    height = max(39, np.ptp(offsets) + (26 if off_center else 20))
    return list(zip(ratios.index, xs, offsets, strict=True)), height


def plate(data):
    # Fixed physical aspect keeps 1 µm identical in both directions.
    theme_simple(base_size=9)
    plt.rcParams.update(
        {"pdf.fonttype": 42, "svg.fonttype": "none", "svg.hashsalt": "spores", "savefig.bbox": None}
    )
    rows = {body: position(body, data.loc[body]) for body in BODIES}
    bottom = 286 + sum(h for _, h in rows.values()) + 8
    height = bottom + 58
    fig = plt.figure(figsize=(178 / 25.4, 178 / 25.4 * height / 800), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 800), ylim=(height, 0), aspect="equal")
    ax.axis("off")
    ax.set_gid("plate")

    def text(x, y, label, size=9, align="center", color=INK, **kw):
        ax.text(x, y, label, ha=align, va="center", fontsize=size, color=color, **kw)

    def line(xs, ys, ink=RULE, lw=0.55):
        ax.plot(xs, ys, color=ink, linewidth=lw, zorder=0.1, solid_capstyle="butt")

    def heading(x, y, tag, label):
        text(x, y, tag, 12, "left", weight="bold")
        text(x + 21, y, label, 11, "left")

    def spore(x, y, record, scale, gid, example=False):
        """Scale both axes together. The ellipse encodes two dimensions only."""
        w, h = record.length_um * scale, record.width_um * scale
        if example:
            ax.add_patch(Ellipse((x, y), w + 7, h + 7, ec=GOLD, fc="none", lw=1.6))
        ink = COLORS[record.surface]
        ax.add_patch(Ellipse((x, y), w, h, fc=tint(ink, 0.20), ec=ink, lw=0.8, gid=gid))

    heading(13, 18, "a", "Cap undersides (schematic)")
    mushroom(ax, 13, 26, BLUE, "gills")
    mushroom(ax, 230, 26, ROSE, "pores")
    text(93, 218, "Gills   G1–G4", 10, color=BLUE, weight="bold")
    text(310, 218, "Pores   P1–P4", 10, color=ROSE, weight="bold")
    line([446, 446], [10, 228])

    heading(462, 18, "b", "Spore length relative to width")
    example = data.loc[SAMPLE]
    cx, cy = 586, 128
    scale = min(164 / example.length_um, 86 / example.width_um)
    w, h = example.length_um * scale, example.width_um * scale
    spore(cx, cy, example, scale, "enlargement", True)
    text(cx, cy, f"{SAMPLE[0]} · spore {SAMPLE[1]}", 9, weight="bold")
    x0, x1 = cx - w / 2, cx + w / 2
    y0, y1 = cy - h / 2, cy + h / 2
    line([x0, x0, x1, x1], [y0 - 6, y0 - 13, y0 - 13, y0 - 6], INK)
    line([x1 + 6, x1 + 13, x1 + 13, x1 + 6], [y0, y0, y1, y1], INK)
    text(cx, y0 - 26, f"Length  {example.length_um:g} µm")
    text(729, cy, f"Width\n{example.width_um:g} µm")
    text(618, 210, f"{example.length_um:g} / {example.width_um:g} = {example.ratio:.2f}", 11)
    line([14, 786], [234, 234])

    heading(13, 252, "c", "Five spores per fruiting body")
    bounds = data.groupby("surface").ratio.agg(["min", "max"])
    overlap = bounds["min"].max() <= bounds["max"].min()
    heading(377, 252, "d", "Spore ratio ranges overlap" if overlap else "Spore length / width by group")
    text(39, 277, "Body", 8.5)
    text(755, 277, "Median", 8.5)
    text(552, 277, "Line = range · Numbers = spore IDs in c", 8.5)
    centers = np.arange(5) * 58 + 95
    for i, x in enumerate(centers):
        text(x, 277, str(i + 1), 8.5, weight="bold")

    for q in np.arange(1, 3.1, 0.5):
        x = x_ratio(q)
        line([x, x], [286, bottom], "0.88")
        line([x, x], [bottom, bottom + 5], INK)
        text(x, bottom + 17, f"{q:.1f}", 8.5)
    line([394, 710], [bottom, bottom], INK)
    top = 286
    for i, (body, (marks, h)) in enumerate(rows.items()):
        if i == 4:
            line([14, 786], [top + 4, top + 4])
            top += 8
        y = top + h / 2
        if i % 2 == 0:
            ax.add_patch(Rectangle((14, top), 772, h, fc="0.967", ec="none", zorder=0))
        top += h
        row = data.loc[body]
        ink = COLORS[row.iloc[0].surface]
        text(39, y, body, 9, color=ink, weight="bold")
        for number, record in row.iterrows():
            x = centers[number - 1]
            if pd.isna(record.ratio):
                dims = [record.length_um, record.width_um]
                partial = " × ".join("NA" if pd.isna(v) else f"{v:g}" for v in dims)
                text(x, y, partial, 8, gid=f"missing-{body}-{number}")
            else:
                spore(x, y, record, SCALE, f"shape-{body}-{number}", (body, number) == SAMPLE)

        line([marks[0][1], marks[-1][1]], [y, y], tint(ink, 0.45), 0.85)
        for number, x, dy in marks:
            if (body, number) == SAMPLE:
                ax.add_patch(Circle((x, y + dy), 11.4, fc="white", ec=GOLD, lw=1.5))
            ax.add_patch(Circle((x, y + dy), 8.2, fc=ink, ec="none", gid=f"ratio-{body}-{number}"))
            text(x, y + dy, str(number), 8, color="white", weight="bold", gid=f"label-{body}-{number}")
        text(755, y, f"{row.ratio.median():.2f}")

    # Same scale as the ellipses in c. The cap and the enlarged example are separate.
    line([22, 22 + 5 * SCALE], [bottom + 17] * 2, INK, 2)
    text(45, bottom + 17, "5 µm", 8.5, "left")
    text(127, bottom + 17, "Length × width in µm · NA = missing", 8.5, "left")
    text(
        14,
        bottom + 41,
        "Simulated data · Ellipses encode length and width",
        8.5,
        "left",
        style="italic",
        gid="footer",
    )
    text(552, bottom + 41, "Length / width", 9.5)
    return fig


def save_svg(fig, data):
    """Give each spore one keyboard stop, a native tooltip and a linked outline.

    The marks share a single coordinate system. Moving their groups together
    preserves the print layout. The PDF and PNG need no interactive features.
    """
    filename = "spores.svg"
    fig.savefig(filename, metadata={"Date": None, "Title": "Simulated spore dimensions and ratios"})
    svg = minidom.parse(filename)
    groups = {g.getAttribute("id"): g for g in svg.getElementsByTagName("g")}
    style = svg.getElementsByTagName("style")[0]
    style.appendChild(
        svg.createTextNode("""
        @media screen {
          .record { cursor: help }
          .record:focus { outline: none }
          .record:is(:focus, :hover) path { stroke: #171717 !important; stroke-width: 1.5 !important }
          .record:is(:focus, :hover) .missing text { text-decoration: underline; font-weight: bold !important }
          #plate:has(.record:is(:focus, :hover)) #footer { visibility: hidden }
          #plate:has(.record:hover) .record:hover .reading,
          #plate:not(:has(.record:hover)) .record:focus .reading { display: inline }
        }
    """)
    )

    def dimension(value):
        return "missing" if pd.isna(value) else f"{value:g} µm"

    for (body, number), row in data.iterrows():
        key = f"{body}-{number}"
        group = svg.createElement("g")
        group.setAttribute("class", "record")
        group.setAttribute("id", f"record-{key}")
        group.setAttribute("tabindex", "0")
        group.setAttribute("role", "img")
        ratio = "unavailable" if pd.isna(row.ratio) else f"{row.ratio:.2f}"
        note = (
            f"{body} spore {number}. Length {dimension(row.length_um)}, "
            f"width {dimension(row.width_um)}, ratio {ratio}."
        )
        group.setAttribute("aria-label", note)
        title = svg.createElement("title")
        title.appendChild(svg.createTextNode(note))
        group.appendChild(title)
        if pd.isna(row.ratio):
            groups[f"missing-{key}"].setAttribute("class", "missing")
            parts = ["missing"]
        else:
            parts = ["shape", "ratio", "label"]
        for part in parts:
            group.appendChild(groups[f"{part}-{key}"])
        # Use the footer for exact values on screen. Keep the static figure intact.
        reading = groups["footer"].getElementsByTagName("text")[0].cloneNode(False)
        reading.setAttribute("class", "reading")
        reading.setAttribute("display", "none")
        reading.setAttribute("pointer-events", "none")
        if pd.isna(row.ratio):
            detail = f"Length {dimension(row.length_um)}, width {dimension(row.width_um)}"
        else:
            detail = f"{row.length_um:g} × {row.width_um:g} µm · Ratio {ratio}"
        reading.appendChild(svg.createTextNode(f"Simulated · {body} spore {number} · {detail}"))
        group.appendChild(reading)
        groups["plate"].appendChild(svg.createTextNode("\n   "))
        groups["plate"].appendChild(group)
    output = "\n".join(line for line in svg.toxml().splitlines() if line.strip())
    Path(filename).write_text(output + "\n", encoding="utf-8")


if __name__ == "__main__":
    data = records(Path(__file__).with_name("simulated.csv"))
    fig = plate(data)
    fig.savefig("spores.pdf")
    fig.savefig("spores.png", dpi=300)
    save_svg(fig, data)
    plt.close(fig)
    print(f"matplotlib {matplotlib.__version__}, pypubfigs {version('pypubfigs')}, pandas {pd.__version__}")
