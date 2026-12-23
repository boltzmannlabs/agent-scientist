#!/usr/bin/env python3
"""Simulated observations with aligned coating sketches. Dimensions are illustrative.
Cite Steenwyk & Rokas (2021), doi:10.1128/MRA.00871-21, and Hunter (2007).
"""
from importlib.metadata import version

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from pypubfigs import friendly_pal, theme_simple

# Each row gives worn specimens, all specimens and coated spans in the sketch.
rows = {"Continuous": (2, 18, [(0, 1)]), "Broken": (7, 12, [(0, .39), (.61, 1)])}
ink_pine_teal = [friendly_pal("glasbey_twelve")[i] for i in (3, 5, 11)]
colors = dict(zip(rows, (ink_pine_teal[0], ink_pine_teal[2])))
theme_simple(base_size=8)
plt.rcParams.update({"pdf.fonttype": 42, "svg.fonttype": "none", "savefig.bbox": None})
fig = plt.figure(figsize=(89/25.4, 34/25.4), facecolor="white")
ax = fig.add_axes([.42, .23, .53, .56])
ax.set(xlim=(0, 100), ylim=(-.5, len(rows)-.5), yticks=[])
ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
ax.tick_params(length=2, width=.6, pad=3)
for spine in ax.spines.values():
    spine.set_linewidth(.6)
fig.text(.02, .86, "Coating (sketch)", fontsize=8.3, weight="bold")
fig.text(.42, .86, "Specimens with visible wear", fontsize=8.3, weight="bold")

# x in axes units outside the plot, y anchored to the data row.
gutter = dict(transform=ax.get_yaxis_transform(), clip_on=False)
for y, name in enumerate(reversed(rows)):
    worn, total, spans = rows[name]
    assert 0 <= worn <= total and total > 0
    ax.text(-.755, y, name, va="center", **gutter)
    ax.add_patch(Rectangle((-.31, y-.19), .25, .24, facecolor="white",
                           edgecolor="black", linewidth=.6, **gutter))
    for start, end in spans:
        ax.add_patch(Rectangle((-.31 + .25*start, y+.05), .25*(end-start), .16,
                               facecolor=colors[name], edgecolor="none", **gutter))
    pct = 100 * worn / total
    ax.barh(y, pct, height=.46, color=colors[name], linewidth=0)
    inside = pct > 60
    ax.annotate(f"{worn}/{total} ({pct:.0f}%)", (pct, y), xytext=(-4 if inside else 4, 0),
                textcoords="offset points", ha="right" if inside else "left", va="center",
                color="white" if inside else "black")

fig.savefig("rows.pdf")
fig.savefig("rows.png", dpi=300)
plt.close(fig)
print(f"matplotlib {matplotlib.__version__}, pypubfigs {version('pypubfigs')}")
