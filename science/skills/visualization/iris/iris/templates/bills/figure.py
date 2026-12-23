#!/usr/bin/env python3
"""A multi-panel figure from actual Palmer LTER bill measurements.

Run from a scratch directory with python /path/to/figure.py --journal nature
(also science, science-art, cell). See references/journals.md for scope.
Palette and theme from Steenwyk & Rokas (2021), doi:10.1128/MRA.00871-21.
"""

import argparse
import csv
import sys
from importlib.metadata import version
from pathlib import Path
from xml.dom import minidom

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import colors
from measurements import DIMS, GROUPS, HERE, SEASONS, SPECIES, estimates, load_data
from pypubfigs import theme_simple

PROFILE_FILE = HERE.parents[1] / "references" / "journal-profiles.csv"
with PROFILE_FILE.open(encoding="utf-8") as handle:
    PROFILES = {
        item["journal"]: item for item in csv.DictReader(handle) if item["journal"] != "general"
    }

INK = "#1f1f1f"
DEEP_THREE = ("#041840", "#993052", "#bd820e")
PALETTE = dict(zip(GROUPS, [INK, *DEEP_THREE], strict=True))
SHAPES = dict(zip(GROUPS, ["D", "o", "^", "s"], strict=True))
NAMES = dict(zip(GROUPS, ["Pooled", "Adélie", "Chinstrap", "Gentoo"], strict=True))
SEASON_LABELS = ["All seasons", "2007–08", "2008–09", "2009–10"]


def signed(r):
    return f"{r:+.2f}".replace("-", "−")


def fit_segment(ax, row, name):
    """A straight line only between observed endpoints. Never extrapolate."""
    x = np.array([row.x_min, row.x_max])
    y = row.intercept + x * row.slope
    style = (0, (4, 2.5)) if name == "Pooled" else "-"
    # A thin backing keeps the line identifiable where fitted lines meet.
    layers = [("white", 2.3)]
    if name == "Gentoo":
        layers.append((INK, 1.55))
    for k, (c, lw) in enumerate([*layers, (PALETTE[name], 1.05)]):
        ax.plot(
            x, y, lw=lw, color=c, ls=style, solid_capstyle="butt", zorder=2.5, gid=f"fit-{name}-{k}"
        )


def scatter(ax, df, stats, point_pt, split, pooled):
    """One true coordinate for every observation. Mark exact repeats with a ring."""
    ax.set_gid("by-species" if split else "pooled")
    opacity = 0.65 if point_pt > 5 else 0.86
    for name in SPECIES if split else ["Pooled"]:
        part = df[df.species == name] if split else df
        col = PALETTE[name]
        ec = INK if name == "Gentoo" else col
        ax.scatter(
            part.length_mm,
            part.depth_mm,
            gid=f"points-{name}",
            zorder=4,
            marker=SHAPES[name] if split else "o",
            s=point_pt**2,
            edgecolors=colors.to_rgba(ec, opacity if split else 0.52),
            facecolors=colors.to_rgba(col, 0.30 if split and point_pt < 5 else 0.16),
            linewidths=0.55,
        )
        fit_segment(ax, stats.loc[(name, "All")], name)
    if split and pooled:
        fit_segment(ax, stats.loc[("Pooled", "All")], "Pooled")
    repeat = df[df.at_coordinate > 1].drop_duplicates(DIMS)
    # Knock out the fit beneath each shared position. Both the white backing
    # and its halo go *behind* the data, including nearby but distinct records.
    for edge, fill, stroke, z in [("white", "white", 1.7, 3), (INK, "none", 0.76, 5)]:
        ax.scatter(
            repeat.length_mm,
            repeat.depth_mm,
            s=(point_pt + 3.8) ** 2,
            fc=fill,
            ec=edge,
            lw=stroke,
            zorder=z,
        )
    ax.set(
        xlim=(31, 61),
        ylim=(12.6, 22.05),
        xticks=range(35, 61, 5),
        yticks=[14, 16, 18, 20, 22],
        xlabel="Bill length (mm)",
        ylabel="Bill depth (mm)",
    )
    for key, limits in zip(DIMS, [ax.get_xlim(), ax.get_ylim()], strict=True):
        if not df[key].between(*limits, inclusive="neither").all():
            raise ValueError(f"Adjust axis limits to retain every {key} coordinate")
    ax.tick_params(length=2.3, width=0.6, pad=1.65, bottom=True, left=True, direction="out")
    ax.grid(False)


def build(frame, stats, profile, data_only, compact=False):
    widths = [float(w) for w in profile["widths_mm"].split("|")]
    # At Science's narrowest 57 mm the two scatterplots lose individual marks.
    width = min(w for w in widths if w >= 85) if compact else max(widths)
    extra = 8 if data_only else 0
    height = (169 if data_only else 156) if compact else 117 + extra
    point = float(profile["min_marker_pt"] or 3.6)
    panel = float(profile["panel_pt"])
    label = 7
    theme_simple(base_size=label)
    plt.rcParams.update(
        {
            "pdf.fonttype": 42,
            "svg.fonttype": "none",
            "svg.hashsalt": "bills",
            "font.sans-serif": ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"],
            "savefig.bbox": None,
            "font.size": label,
            "axes.linewidth": 0.6,
            "axes.labelsize": label,
            "axes.labelpad": 3,
            "xtick.labelsize": label,
            "ytick.labelsize": label,
            "text.color": INK,
            "axes.edgecolor": INK,
            "axes.labelcolor": INK,
            "axes.grid": False,
        }
    )
    fig = plt.figure(figsize=(width / 25.4, height / 25.4), facecolor="white")

    def layer(name):
        ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(height, 0), gid=name)
        ax.axis("off")
        return ax

    art = layer("labels-and-key")
    letters = "abc" if profile["panel_case"] == "lower" else "ABC"

    def text(x, y, value, align="center", bold=False, size=label, **kwargs):
        art.text(
            x,
            y,
            value,
            ha=align,
            va="center",
            fontsize=size,
            weight="bold" if bold else "normal",
            **kwargs,
        )

    def tag(i, x, y):
        text(x, y, letters[i], "left", True, panel)

    def axes(x, y, w, h):
        return fig.add_axes([x / width, 1 - (y + h) / height, w / width, h / height])

    def mark(x, y, group):
        art.plot(
            x,
            y,
            marker=SHAPES[group],
            color=PALETTE[group],
            mec=INK if group == "Gentoo" else PALETTE[group],
            mew=0.55,
            ms=max(point, 4.7),
            ls="",
        )

    def key(x, y, groups, spacing):
        for k, group in enumerate(groups):
            mark(x + spacing * k, y, group)
            text(x + spacing * k + 2.3, y, NAMES[group], "left")

    def line_key(x, y, pooled):
        art.plot([x, x + 8], [y, y], color=INK, lw=1.0, ls=(0, (4, 2.5)) if pooled else "-")
        text(x + 10, y, "Pooled fit" if pooled else "Species fits", "left")

    def tie_key(x, y, wrap=False):
        art.plot(x, y, marker="o", ms=point + 3.8, mfc="none", mec=INK, mew=0.76, ls="")
        text(
            x + 3,
            y,
            "Two records\nat one coordinate" if wrap else "Two records at one coordinate",
            "left",
        )

    data = frame[frame.included]
    if data.at_coordinate.max() != 2 or data.groupby(DIMS).species.nunique().max() != 1:
        raise ValueError("Update the overlap key for this dataset")
    tag(0, 2.1, 3.8)
    if compact and data_only:
        left, right = 12, width - 4
        a, b = axes(left, 9, right - left, 47), axes(left, 69, right - left, 47)
        scatter(a, data, stats, point, False, True)
        scatter(b, data, stats, point, True, False)
        a.set_xlabel("")
        line_key(left, 4, True)
        tie_key(39 + (width - 85) / 3, 4)
        tag(1, 2.1, 64)
        line_key(left, 64, False)
        # Make room for the longer middle name at 85 mm, even with wider fonts.
        for i, (x, name) in enumerate(zip((39, 52, 69.5), SPECIES, strict=True)):
            key(x + (width - 85) * (i + 1) / 4, 64, [name], 0)
    elif compact:
        from anatomy import penguin

        penguin(axes(1, 0, 50, 39), PALETTE["Adelie"], label)
        for j, group in enumerate(SPECIES):
            key(56, 5 + j * 5, [group], 0)
        line_key(55, 21, True)
        line_key(55, 26, False)
        tie_key(56, 33, wrap=True)
        tag(1, 2.1, 43)
        scatter(axes(12, 43, width - 16, 56), data, stats, point, True, True)
    elif data_only:
        # The same measurements twice. Only grouping and fitted lines change.
        w = (width - 28) / 2
        a, b = axes(12, 10, w, 52 + extra), axes(width / 2 + 9, 10, w, 52 + extra)
        scatter(a, data, stats, point, False, True)
        scatter(b, data, stats, point, True, False)
        b.set_ylabel("")
        a.set_xlabel("")
        b.set_xlabel("")
        text(width / 2, 69 + extra, "Bill length (mm)")
        tag(1, width / 2, 3.8)
        line_key(12, 4, True)
        tie_key(43, 4)
        line_key(width / 2 + 9, 4, False)
        key(width / 2 + 38, 4, SPECIES, 17.8)
    else:
        from anatomy import penguin

        penguin(axes(1, 0, 62, 49), PALETTE["Adelie"], label)
        key(5, 51, SPECIES, 19.5)
        line_key(4, 57, True)
        line_key(30, 57, False)
        tie_key(5, 63)
        tag(1, 65, 3.8)
        scatter(axes(77, 5, width - 81, 57), data, stats, point, True, True)

    # A shared scale for the pooled and stratified estimates. Keep all counts
    # alongside their coefficients, including the different seasonal totals.
    art = layer("correlations")
    top = (127 if data_only else 114) if compact else 78 + extra
    tag(2, 2.1, top)
    text(7, top, "r (n)" if compact else "Pearson r", "left", True)
    keys = ["All", *SEASONS]
    row_y = top + np.arange(4) * (8.0 if compact else 6.6) + (6 if compact else 8)
    start = 19 if compact else 24
    col_width = (width - start - 1) / 4
    for name, y in zip(GROUPS, row_y, strict=True):
        mark(3.6, y, name)
        text(6.4, y, NAMES[name], "left")
    for k, (season, title) in enumerate(zip(keys, SEASON_LABELS, strict=True)):
        left = start + k * col_width + (1.8 if compact else 0)
        length = col_width - (3.6 if compact else 16.6)

        def xpos(r, origin=left, span=length):
            return origin + (r + 1) * span / 2

        text(left + length / 2, top, title, bold=True)
        if compact:
            # Put the value and denominator UNDER the miniature. A continuous
            # vertical axis here would cut through four lines of type.
            for name, y in zip(GROUPS, row_y, strict=True):
                result = stats.loc[(name, season)]
                art.plot([left, left + length], [y, y], lw=0.55, color=".78")
                art.plot([xpos(0)] * 2, [y - 1.2, y + 1.2], lw=0.55, color=".39")
                art.plot([xpos(0), xpos(result.r)], [y, y], lw=1, color=PALETTE[name])
                mark(xpos(result.r), y, name)
                text(xpos(0), y + 3.25, f"{signed(result.r)} ({int(result.n)})", size=6.3)
            art.plot([left, left + length], [top + 36] * 2, color=INK, lw=0.55)
            for t in [-1, 0, 1]:
                art.plot([xpos(t)] * 2, [top + 36, top + 36.9], color=INK, lw=0.55)
                text(xpos(t), top + 38.8, f"{t:g}".replace("-", "−"), size=6.4)
            continue
        nx, rx = left + length + 6, left + col_width - 1.9
        text(nx - 1.2, top, "n", style="italic")
        text(rx - 2.5, top, "r", style="italic")
        art.plot([xpos(0), xpos(0)], [top + 4.8, top + 31], lw=0.55, color=".49")
        for name, y in zip(GROUPS, row_y, strict=True):
            result = stats.loc[(name, season)]
            art.plot([xpos(0), xpos(result.r)], [y, y], lw=1.0, color=PALETTE[name])
            mark(xpos(result.r), y, name)
            text(nx, y, str(int(result.n)), "right", size=6.5)
            text(rx, y, signed(result.r), "right", size=6.5)
        art.plot([left, left + length], [top + 31, top + 31], color=INK, lw=0.55)
        for tick in [-1, 0, 1]:
            x = xpos(tick)
            art.plot([x, x], [top + 31, top + 32.2], lw=0.55, color=INK)
            text(x, top + 34.7, f"{tick:g}".replace("-", "−"), size=6.4)
    return fig


def legend(frame, stats, illustrated, labels):
    """Build the caption from the estimates used by the drawing."""
    full = stats.xs("All", level="season")
    within = ", ".join(f"{NAMES[name]} {signed(full.loc[name, 'r'])}" for name in SPECIES)
    pooled = signed(full.loc["Pooled", "r"])
    a, b, c = labels
    if illustrated:
        start = (
            f"({a}) Schematic Adélie head showing bill measurements. "
            "OpenAI Codex (GPT-6) scripted the schematic in Python from published landmarks. "
            f"({b}) The dashed line fits pooled observations. Solid lines fit individual species."
        )
    else:
        start = (
            f"({a}) Pooled measurements with a dashed fitted line. "
            f"({b}) The same observations grouped by species with separate solid fitted lines."
        )
    ties = frame[frame.at_coordinate > 1].drop_duplicates(DIMS)
    all_r = stats.r.unstack("season")
    reversed_signs = (all_r.loc["Pooled"] < 0).all() and (all_r.loc[list(SPECIES)] > 0).all().all()
    title = (
        "Bill length and depth correlate positively within each species and negatively when pooled."
        if reversed_signs
        else "Bill dimensions across three penguin species."
    )
    caption = (
        f"{title}\n{start} Each point represents an adult record. Rings mark the {len(ties)} positions "
        "shared by two records each. Lines are descriptive least-squares fits over the observed length ranges. "
        f"({c}) Pearson correlations (r) and complete record counts (n) for all seasons and each breeding "
        f"season in the Palmer Archipelago. Of {len(frame)} records, {full.loc['Pooled', 'n']:.0f} have both "
        f"measurements. The pooled correlation is {pooled} ({within}). Sampling included both members of "
        "breeding pairs. The seasonal comparisons describe subsets of the same data. No independence, "
        "causality or population-level inference is assumed. Data from Palmer Station LTER and Gorman "
        "et al. (2014), via Horst et al. (palmerpenguins)."
    )
    lead = (
        "A schematic shows bill length from base to tip and depth near the base. "
        if illustrated
        else "Two scatterplots show the same records before and after grouping by species. "
    )
    alt = (
        f"{lead}{title} For {full.loc['Pooled', 'n']:.0f} complete records pooled r is {pooled}. Within species, correlations are "
        f"{within}. "
        + (
            "The direction of each correlation persists across all three seasons."
            if reversed_signs
            else ""
        )
    )
    return caption, alt


def save_svg(fig, filename, data, caption, alt):
    """Keep these public sample keys searchable. Omit private IDs in other studies."""
    fig.savefig(
        filename,
        metadata={
            "Title": caption.splitlines()[0],
            "Description": alt,
            "Source": "https://doi.org/10.5281/zenodo.3960218",
            "Date": None,
        },
    )
    svg = minidom.parse(str(filename))
    groups = {g.getAttribute("id"): g for g in svg.getElementsByTagName("g")}
    notes = {}
    for row in data.itertuples():
        notes.setdefault((row.length_mm, row.depth_mm), []).append(
            f"{NAMES[row.species]} {row.sample} ({row.season}, {row.individual})"
        )
    for name in GROUPS:
        parent = groups.get(f"points-{name}")
        if parent is None and name == "Pooled":
            continue
        part = data if name == "Pooled" else data[data.species == name]
        prefix = "pooled" if name == "Pooled" else "split"
        for row, mark in zip(part.itertuples(), parent.getElementsByTagName("use"), strict=True):
            mark.setAttribute("id", f"{prefix}-{row.species}-{row.sample}")
            label = ", ".join(notes[row.length_mm, row.depth_mm])
            title = svg.createElement("title")
            title.appendChild(
                svg.createTextNode(
                    f"{label}. Length {row.length_mm:.1f} mm, depth {row.depth_mm:.1f} mm."
                )
            )
            mark.appendChild(title)
    # Preserve line breaks as SVG path separators.
    filename.write_text(
        "\n".join(line.rstrip() for line in svg.toxml().splitlines()) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", choices=sorted(PROFILES), required=True)
    parser.add_argument("--out", type=Path, default=Path.cwd())
    parser.add_argument(
        "--compact", action="store_true", help="Recompose at the smallest supported width ≥ 85 mm"
    )
    parser.add_argument(
        "--data-only", action="store_true", help="Replace the schematic with a pooled plot"
    )
    parser.add_argument(
        "--detail", action="store_true", help="Also write the 89 mm labeled Gentoo detail"
    )
    args = parser.parse_args()
    profile = PROFILES[args.journal]
    data_only = args.data_only or args.journal.startswith("science")
    df = load_data()
    stats = estimates(df)
    fig = build(df, stats, profile, data_only, args.compact)
    labels = "abc" if profile["panel_case"] == "lower" else "ABC"
    caption, alt = legend(df, stats, not data_only, labels)
    args.out.mkdir(parents=True, exist_ok=True)
    name = (
        "bills_"
        + args.journal
        + ("_data" if args.data_only and not args.journal.startswith("science") else "")
    )
    if args.compact:
        name += "_compact"
    base = args.out / name
    fig.savefig(
        base.with_suffix(".pdf"),
        metadata={"Title": "Bill dimensions in the Palmer Archipelago", "CreationDate": None},
    )
    save_svg(fig, base.with_suffix(".svg"), df[df.included], caption, alt)
    fig.savefig(base.with_suffix(".png"), dpi=300)
    plt.close(fig)
    base.with_suffix(".caption.txt").write_text(caption + "\n", encoding="utf-8")
    base.with_suffix(".alt.txt").write_text(alt + "\n", encoding="utf-8")
    if args.detail:
        from detail import draw_detail

        draw_detail(df, args.out, PALETTE["Gentoo"], INK)
    df.to_csv(args.out / "observations.csv", index=False, na_rep="NA")
    stats.to_csv(args.out / "estimates.csv", float_format="%.12g")
    print(
        f"{base.name} | Python {sys.version.split()[0]} | "
        + ", ".join(f"{pkg} {version(pkg)}" for pkg in ("matplotlib", "pypubfigs", "pandas", "numpy"))
    )
    if profile["provisional"] == "yes":
        print("Provisional sizing. Verify the current Cell instructions before submission.")
    print("Review numerical results, source credits and AI disclosures with the authors.")


if __name__ == "__main__":
    main()
