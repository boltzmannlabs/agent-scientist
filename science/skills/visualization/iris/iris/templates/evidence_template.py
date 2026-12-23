#!/usr/bin/env python3
"""Two views of simulated paired RNA counts. Run in the desired output directory.

Cite Steenwyk & Rokas (2021), doi:10.1128/MRA.00871-21, and Hunter (2007).
"""

from importlib.metadata import version

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, Rectangle
from pypubfigs import friendly_pal, theme_simple

# Keep both tissues on one keyed record. Columns after ID give included
# and skipped full-length reads, first for root, then for leaf.
reads = [
    ("P1", 8, 32, 32, 8),
    ("P2", 12, 28, 33, 17),
    ("P3", 16, 64, 48, 12),
    ("P4", 21, 29, 35, 15),
    ("P5", 9, 21, 21, 9),
    ("P6", 24, 16, 18, 22),
]
ids = [row[0] for row in reads]
counts = np.array([row[1:] for row in reads]).reshape(len(ids), 2, 2).transpose(1, 0, 2)
if len(set(ids)) != len(ids) or not ids or not all(ids):
    raise ValueError("Use one complete record per plant with a unique ID")
if not np.issubdtype(counts.dtype, np.integer) or (counts < 0).any() or (counts.sum(axis=2) <= 0).any():
    raise ValueError("Use nonnegative integer counts with informative reads for each tissue")
pooled = counts.sum(axis=1)
inclusion = 100 * counts[:, :, 0] / counts.sum(axis=2)
higher = (inclusion[1] > inclusion[0]).sum()
# Separate near ties only in the vertical direction. Reserve room for both symbols.
near = np.abs(inclusion[1] - inclusion[0]) < 6
rows = np.arange(len(ids))
shift = 0.22 * near
root_y, leaf_y = rows + shift, rows - shift

theme_simple(base_size=8)
plt.rcParams.update(
    {"savefig.bbox": None, "pdf.fonttype": 42, "svg.fonttype": "none", "axes.linewidth": 0.65}
)
included, skipped, cassette = ("#041840", "#993052", "#bd820e")  # deep_three
# Expand the panel for longer lists. Split into pages if the journal requires it.
panel_height = max(35, len(ids) * 35 / 6)
width, height = 178, 107.4 + panel_height  # millimeters
fig = plt.figure(figsize=(width / 25.4, height / 25.4), facecolor="white")
# Illustration in physical coordinates measured from the top left. Plots below
# have independent numeric axes. Resizing the plate requires reflowing the art.
art = fig.add_axes([0, 0, 1, 1])
art.set(xlim=(0, width), ylim=(height, 0))
art.axis("off")


def label(x, y, text, size=8, align="center", **kw):
    art.text(x, y, text, ha=align, va="center", fontsize=size, **kw)


def heading(x, y, letter, text):
    label(x, y, letter, 11, "left", weight="bold")
    label(x + 6, y, text, 9.4, "left")


def transcript(x, y, keep, scale=1):
    """The same exon glyph doubles as a compact key above the bars."""
    color = included if keep else skipped
    exons = [1, 2, 3] if keep else [1, 3]
    w, h = 10 * scale, 6 * scale
    for index, exon in enumerate(exons):
        cx = x + (index - (len(exons) - 1) / 2) * w
        art.add_patch(
            Rectangle(
                (cx - w / 2, y - h / 2),
                w,
                h,
                edgecolor="white",
                linewidth=0.65,
                facecolor=cassette if exon == 2 else color,
            )
        )
        if scale >= 0.8:
            label(cx, y, str(exon), color="black" if exon == 2 else "white", weight="bold")


def protein(y, keep):
    # Illustrative segments only. No protein measurements are available.
    color = included if keep else skipped
    art.annotate(
        "", (137, y), (127, y), arrowprops={"arrowstyle": "-|>", "lw": 0.9, "ls": "--", "color": color}
    )
    for dx in [-10, 0, 10] if keep else [-5, 5]:
        ink = cassette if dx == 0 else color
        art.add_patch(
            FancyBboxPatch(
                (155 + dx - 4.7, y - 3),
                9.4,
                6,
                boxstyle="round,pad=0,rounding_size=3",
                edgecolor=ink,
                facecolor=matplotlib.colors.to_rgba(ink, 0.12),
                lw=1,
                ls="--",
            )
        )


# Unscaled plant. Construct leaf margins and veins around the same midrib.
def plant():
    green = friendly_pal("muted_nine")[1]
    t = np.linspace(0, 1, 61)

    def stem(xs, ys, width, color=green):
        art.plot(xs, ys, lw=width, color=color, solid_capstyle="round", zorder=3 if color == "white" else 1)

    def leaf(node, a, b, width, bend):
        stem([node[0], a[0]], [node[1], a[1]], 1)
        start = np.array(a)
        delta = np.subtract(b, a)
        normal = np.array([-delta[1], delta[0]]) / np.linalg.norm(delta)

        def point(u, side):
            v = 4 * bend * u * (1 - u) + side * width * np.sin(np.pi * u) ** 0.78
            return start + np.outer(u, delta) + np.outer(v, normal)

        contour = np.vstack([point(t, 1), point(t[::-1], -1)])
        art.fill(*contour.T, fc=green, ec=green, lw=0.45, zorder=2)
        for i in (0.18, 0.36, 0.54, 0.72):
            for side in (-1, 1):
                stem(*point(i + 0.16 * t, side * 0.82 * t**0.78).T, 0.4, "white")
        stem(*point(t, 0).T, 0.7, "white")
        return point(0.58, 0.28)[0]

    # Nodes, petioles and leaves. Each petiole ends at its blade base.
    stem([21, 20, 22, 21], [40, 33, 24, 20], 1.5)
    leaf((21, 20), (21, 18), (17, 11), 1.8, 1)
    leaf((22, 24), (25, 21), (30, 12), 2.6, 0.3)
    leaf((22, 24), (18, 22), (6, 17), 3.4, 1.3)
    blade = leaf((20, 33), (25, 30), (38, 25), 3.8, -1.6)
    leaf((20, 33), (16, 32), (4, 28), 3.2, 0.8)

    # A tapered primary root and branching lateral roots.
    def root(u):
        return 21 - 3 * u + 0.6 * np.sin(9 * u), 40 + 22 * u

    for j in range(3):
        stem(*root(t / 3 + j / 3), 1.5 - j * 0.55)

    def lateral_root(u, sign):
        x, y = root(u)
        length = 13 * (1 - u)

        def branch(z):
            return (x + sign * length * (z + 0.06 * np.sin(8 * z)), y + length * (0.42 * z + 0.6 * z * z))

        stem(*branch(t), 0.9 - u * 0.6)
        for f in [0.38, 0.68]:
            sx, sy = branch(f)
            stem(sx + sign * length * 0.24 * t, sy + length * (0.24 * t + 0.16 * t * t), 0.47)

        return branch(0.52)

    starts = [0.03, 0.12, 0.21, 0.32, 0.42, 0.55, 0.67]
    roots = [lateral_root(u, (-1) ** i) for i, u in enumerate(starts)]
    lateral = roots[2]
    for (x, y), target, name, marker in [(blade, 19, "Leaf", "s"), (lateral, 48, "Root", "o")]:
        art.plot([x, 36, 40], [y, target, target], lw=0.6, color="0.22", zorder=3)
        art.plot(
            x,
            y,
            marker,
            ms=5.6,
            mec="black" if marker == "o" else "white",
            mfc="white" if marker == "o" else "black",
            markeredgewidth=1,
            zorder=4,
        )
        label(41, target, name, 8.5, "left")


heading(4, 6, "a", "Matched tissues")
plant()
label(28, 66, f"{len(ids)} plants · {2 * len(ids)} samples", 8.5)
art.plot([55, 55], [3, 68], color="0.76", lw=0.55)

heading(59, 6, "b", "Skipping exon 2 could shorten the protein")
for x, name in [(77, "Splice junctions"), (114, "RNA forms"), (155, "Proposed proteins")]:
    label(x, 16, name, 8.5, weight="bold")
for y, keep, color in [(30, True, included), (53, False, skipped)]:
    art.plot([59, 95], [y, y], color="black", lw=0.7)
    for i, x in enumerate([62, 77, 92], 1):
        fill = cassette if i == 2 else "white"
        art.add_patch(Rectangle((x - 3, y - 2.6), 6, 5.2, fc=fill, ec="black", lw=0.65, zorder=3))
        label(x, y, str(i), zorder=4)
    for left, right in [(65, 74), (80, 89)] if keep else [(65, 89)]:
        t = np.linspace(0, 1, 65)
        art.plot(left + t * (right - left), y - 2.6 - 5 * np.sin(np.pi * t), color=color, lw=1.2)
    art.annotate("", (101, y), (95, y), arrowprops={"arrowstyle": "-|>", "color": color, "lw": 1})
    transcript(114, y, keep, 0.8)
    label(114, y + 6, "Included" if keep else "Skipped", 8)
    protein(y, keep)
label(116, 66, "Dashed outlines indicate hypothetical products", 8, style="italic")
art.plot([4, 174], [71, 71], color="0.76", lw=0.55)

heading(4, 77, "c", "Pooled reads by tissue")
heading(84, 77, "d", f"Higher inclusion in leaves for {higher} of {len(ids)} plants")
for x, keep, name in [(12, True, "Included"), (48, False, "Skipped")]:
    transcript(x, 86, keep, 0.44)
    label(x + 8, 86, name, align="left")
for x, marker, name in [(145, "o", "Root"), (162, "s", "Leaf")]:
    art.plot(x, 86, marker, ms=5, mec="black", mfc="white" if marker == "o" else "black")
    label(x + 3, 86, name, align="left")
label(87, 86, "Plant")
label(117, 86, "Inclusion (%)")
label(4, height - 5.4, "Simulated data", 8, "left", style="italic")
label(158, height - 5.4, "Included / total reads")


panel_width = 46  # both percentages occupy the same physical distance


def percent_axis(left, title):
    ax = fig.add_axes([left / width, 16 / height, panel_width / width, panel_height / height])
    ax.set(xlim=(0, 100), xticks=[0, 25, 50, 75, 100])
    ax.set_xlabel(title, fontsize=8.5)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=5)
    ax.tick_params(axis="x", length=2, width=0.65)
    return ax


bars = percent_axis(23, "Share of informative reads (%)")
bars.set(
    ylim=(1.5, -0.5),
    yticks=[0, 1],
    yticklabels=[f"{t}\nn = {n}" for t, n in zip(["Root", "Leaf"], pooled.sum(axis=1), strict=True)],
)
for y, row in enumerate(pooled):
    start = 0
    # Put the two counts under a bar when a segment cannot hold its label.
    below = np.any(row / row.sum() < 0.06 * np.array([len(str(n)) + 1 for n in row]))
    if below:
        bars.text(50, y + 0.38, f"{row[0]} included, {row[1]} skipped", ha="center", va="center")
    for count, color in zip(row, [included, skipped], strict=True):
        share = 100 * count / row.sum()
        bars.barh(y, share, height=0.44 if below else 0.57, left=start, color=color)
        if not below:
            bars.text(
                start + share / 2, y, str(count), color="white", ha="center", va="center", weight="bold"
            )
        start += share

pairs = percent_axis(94, "Reads including exon 2 (%)")
pairs.set(ylim=(len(ids) - 0.5, -0.5), yticks=rows, yticklabels=ids)
pairs.set_axisbelow(True)
pairs.grid(True, axis="x", color=".89", lw=0.5)
pairs.plot(inclusion, [root_y, leaf_y], color=included, alpha=0.6, lw=1.2)
pairs.scatter(inclusion[0], root_y, clip_on=False, s=23, facecolors="white", edgecolors="black", zorder=3)
pairs.scatter(inclusion[1], leaf_y, clip_on=False, s=20, marker="s", color="black", zorder=3)
for i in rows:
    for tissue, center in enumerate([150, 167]):
        x = (center - 94) / panel_width
        row = counts[tissue, i]
        pairs.text(
            x, i, f"{row[0]}/{row.sum()}", transform=pairs.get_yaxis_transform(), ha="center", va="center"
        )

fig.savefig("evidence.pdf")
fig.savefig("evidence.png", dpi=300)
plt.close(fig)
print(f"matplotlib {matplotlib.__version__}, pypubfigs {version('pypubfigs')}, numpy {np.__version__}")
