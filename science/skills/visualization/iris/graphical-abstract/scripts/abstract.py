"""A descriptive, grouping-sensitive graphical abstract for the Palmer bill example."""

import argparse
import csv
import itertools
import statistics
from collections import Counter
from pathlib import Path
from xml.dom import minidom

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb
from portraits import portrait
from pypubfigs import theme_simple

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parents[1] / "iris/templates/bills/measurements.csv"
SPECIES = ("Adelie", "Chinstrap", "Gentoo")
NAMES = ("Adélie", "Chinstrap", "Gentoo")
SYMBOLS = ("o", "s", "^")
BLUE, ROSE, GOLD = PALETTE = ("#041840", "#993052", "#bd820e")  # deep_three
INK, GRAY, RULE = "#192d40", "#425869", "#c5cfd5"


def load(file):
    with file.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    keys = set()
    samples = set()
    by_species = {s: [] for s in SPECIES}
    for r in rows:
        sp = r["species"]
        key = r["season"], sp, r["individual"]
        short = sp, r["sample"]
        if sp not in by_species or not all(key + short) or key in keys or short in samples:
            raise ValueError(f"Check the specimen key {key}")
        keys.add(key)
        samples.add(short)
        if "NA" in (r["length_mm"], r["depth_mm"]):
            continue
        length, d = float(r["length_mm"]), float(r["depth_mm"])
        if not (31 <= length <= 61 and 12.5 <= d <= 22.5):
            raise ValueError("Review the plotted domain before adapting these data.")
        by_species[sp].append((length, d, f"{sp}-{r['sample']}"))
    if len(rows) != 344 or any(len(group) < 3 for group in by_species.values()):
        raise ValueError("This drawing expects all 344 Palmer study rows.")
    for records in by_species.values():
        records.sort()
    pooled = sorted(itertools.chain.from_iterable(by_species.values()))
    return {"All": pooled, **by_species}, len(rows)


def summarize(groups):
    estimates = []
    for label, rows in groups.items():
        x, y, _ = zip(*rows, strict=True)
        r = statistics.correlation(x, y)
        slope, intercept = statistics.linear_regression(x, y)
        estimates.append(
            {
                "group": label,
                "n": len(rows),
                "r": r,
                "slope": slope,
                "intercept": intercept,
                "low": min(x),
                "high": max(x),
            }
        )
    if estimates[0]["r"] >= 0 or not all(row["r"] > 0 for row in estimates[1:]):
        raise ValueError("Result changed. Review the headline, comparisons and caption.")
    return estimates


def identify(path, groups, compact):
    # Match every vector symbol with a public sample key. Include all coincident records.
    svg = minidom.parse(str(path))
    nodes = {g.getAttribute("id"): g for g in svg.getElementsByTagName("g")}
    names = {}
    for x, y, key in groups["All"]:
        names.setdefault((x, y), []).append(key)
    for group, rows in groups.items():
        if compact and group != "All":
            continue
        container = nodes[f"observations-{group}"]
        for (x, y, key), mark in zip(rows, container.getElementsByTagName("use"), strict=True):
            mark.setAttribute("id", f"{group}-{key}")
            title = svg.createElement("title")
            label = ", ".join(names[(x, y)])
            title.appendChild(
                svg.createTextNode(f"{label}. Length {x:.1f} mm, depth {y:.1f} mm.")
            )
            mark.appendChild(title)
    path.write_text(
        "\n".join(line.rstrip() for line in svg.toxml().splitlines()) + "\n", encoding="utf-8"
    )


def figures(groups, stats, total, out, view):
    compact = view == "pooled"
    art = view == "figure"
    w, h = (103, 104) if compact else (218, 104)
    theme_simple(base_size=8)
    matplotlib.rcParams.update(
        {
            "svg.fonttype": "none",
            "svg.hashsalt": "palmer-abstract",
            "pdf.fonttype": 42,
            "font.family": "DejaVu Sans",
            "axes.unicode_minus": True,
            "savefig.bbox": None,
        }
    )
    fig = plt.figure(figsize=(w / 25.4, h / 25.4), facecolor="white")
    page = fig.add_axes((0, 0, 1, 1), xlim=(0, w), ylim=(h, 0))
    page.set_axis_off()

    def text(
        x, y, s, pt=8, weight="normal", color=INK, align="left", family="DejaVu Sans", **kwargs
    ):
        return page.text(
            x,
            y,
            s,
            fontsize=pt,
            ha=align,
            va="center",
            fontweight=weight,
            color=color,
            family=family,
            **kwargs,
        )

    def line(x, y, u, v, shade=INK, width=0.55, **options):
        page.plot([x, u], [y, v], color=shade, lw=width, solid_capstyle="butt", **options)

    main = stats[0]
    r0 = main["r"]
    rows = groups["All"]
    ties = {pt: n for pt, n in Counter((x, y) for x, y, _ in rows).items() if n > 1}
    repeated = len(ties)
    if not ties or any(n != 2 for n in ties.values()):
        raise ValueError("Update the key to reflect multiplicity.")
    title = (
        "Penguin bill measurements"
        if compact
        else "Penguin bill trends reverse within each species"
    )
    text(4.5, 8, title, 14.5 if compact else 17, "bold", family="STIXGeneral")
    if not compact:
        text(w - 4, 7.8, "PALMER ARCHIPELAGO", 7.5, "bold", BLUE, "right")
    line(4.5, 14, w - 4, 14, RULE, 0.68)
    text(4.5, 20.2, "All species together", 9.2, "bold")
    text(
        90 if compact else 80, 20.2, f"r = {r0:.2f}".replace("-", "−"), 9, "bold", align="right"
    )

    def axis(left, right, pooled):
        top, bottom = 27, 78
        X = lambda value: left + (value - 31) / 30 * (right - left)
        Y = lambda value: bottom - (value - 12.5) / 10 * (bottom - top)
        line(left, top, left, bottom)
        line(left, bottom, right, bottom)
        for n in range(35, 61, 5):
            u = X(n)
            line(u, bottom, u, bottom + 1)
            text(u, bottom + 3.8, str(n), 7.2, align="center")
        for n in range(14, 23, 2):
            v = Y(n)
            line(left - 1, v, left, v)
            if pooled:
                text(left - 2, v, str(n), 7.2, align="right")
            if n in (16, 20):
                line(left + 0.1, v, right, v, "#e2e8ea", 0.4, zorder=1)
        if pooled:
            text(
                left - 10, (top + bottom) / 2, "Bill depth (mm)", 8, align="center", rotation=90
            )
        text((left + right) / 2, 87.6, "Bill length (mm)", 8, align="center")
        chosen = stats[:1] if pooled else stats[1:]
        colors = (GRAY,) if pooled else PALETTE
        for j, (term, c) in enumerate(zip(chosen, colors, strict=True)):
            label = term["group"]
            xx, yy, _ = zip(*groups[label], strict=True)
            ink = INK if pooled else tuple(0.77 * n for n in to_rgb(c))
            page.scatter(
                list(map(X, xx)),
                list(map(Y, yy)),
                s=(9, 8.2, 12.5)[j],
                marker=SYMBOLS[j],
                facecolor=("#8ca2b2" if pooled else c),
                edgecolor=("white" if pooled else ink),
                linewidths=0.29,
                alpha=0.81 if pooled else 1.0,
                zorder=3,
                gid=f"observations-{label}",
            )
            a, b = term["low"], term["high"]
            args = (
                X(a),
                Y(term["slope"] * a + term["intercept"]),
                X(b),
                Y(term["slope"] * b + term["intercept"]),
            )
            line(*args, "white", 2.35, zorder=2, alpha=0.85)
            line(*args, ink, 1.35, zorder=2.5, gid=f"fit-{label}")
        name = "pooled" if pooled else "grouped"
        page.scatter(
            [X(x) for x, _ in ties],
            [Y(y) for _, y in ties],
            s=48,
            facecolor="none",
            edgecolor=INK,
            lw=0.68,
            zorder=4,
            gid=f"pairs-{name}",
        )
        return X, Y

    axis(17, 90 if compact else 80, True)
    if not compact:
        text(88, 20.2, "Within each species", 9.2, "bold")
        axis(88, 151, False)
        for j, term in enumerate(stats[1:]):
            cy = 32.5 + 21.8 * j
            if art:
                portrait(page, term["group"], 155, cy - 8.75, 22, PALETTE)
            start = 181 if art else 165
            page.scatter(
                [start],
                [cy - 5.1],
                s=21,
                marker=SYMBOLS[j],
                facecolor=PALETTE[j],
                edgecolor=INK,
                lw=0.25,
            )
            text(start + 2.8, cy - 5.1, NAMES[j], 8.7, "bold")
            text(start + 2.8, cy, f"r = {term['r']:+.2f}", 8.25, "bold")
            text(start + 2.8, cy + 4.95, f"n = {term['n']}", 7.6, color=GRAY)
            if j != 2:
                line(157, cy + 10.8, 213.5, cy + 10.8, RULE, 0.4)
    line(4.5, 92.5, w - 4, 92.5, RULE, 0.6)
    if compact:
        text(
            4.5,
            98.2,
            f"{len(rows)} records   ·   Ring = 2 records   ·   Pearson r",
            7.4,
            color=GRAY,
        )
    else:
        text(
            4.5,
            98.2,
            f"{len(rows)} of {total} records   ·   Ring = 2 records at one position   ·   Pearson r and linear fits",
            7.5,
            color=GRAY,
        )
        text(
            w - 4, 98.2, "Gorman et al. 2014   /   Palmer LTER", 7.4, color=GRAY, align="right"
        )
    alt = (
        f"The pooled association between bill length and depth is negative (r = {r0:.2f})."
        + (
            ""
            if compact
            else " Within each species it is positive. "
            + " ".join(
                f"{n}, r = {term['r']:+.2f} for {term['n']} records."
                for n, term in zip(NAMES, stats[1:], strict=True)
            )
        )
        + f" {len(rows)} complete observations from {total} records. Rings show {repeated} shared positions."
    )
    caption = (
        f"{title}. Each point represents one record with both bill measurements. "
        f"{total - len(rows)} incomplete records are omitted. Each of {repeated} rings marks two coincident observations. "
        "Lines show ordinary least squares fits with intercept over the observed lengths. "
        "Pearson correlations describe the sample. "
        + (
            "The two plots use the same records and axes. "
            if not compact
            else "This first view does not resolve species. "
        )
        + ("Portraits are schematic identification keys. " if art else "")
        + "Data from Gorman and Palmer Station LTER, distributed with palmerpenguins (CC0)."
    )
    for kind in ("caption", "alt"):
        (out / f"{view}.{kind}.txt").write_text(
            (caption if kind == "caption" else alt) + "\n", encoding="utf-8"
        )
    for ext in ("pdf", "svg", "png"):
        meta = {"Creator": "Iris", "Title": title}
        if ext == "pdf":
            meta.update(Subject=alt, CreationDate=None)
        elif ext == "svg":
            meta.update(Description=alt, Date=None)
        fig.savefig(out / f"{view}.{ext}", dpi=240, metadata=meta)
    identify(out / f"{view}.svg", groups, compact)
    plt.close(fig)


def build(data, out):
    groups, total = load(data)
    stats = summarize(groups)
    out.mkdir(parents=True, exist_ok=False)
    with (out / "estimates.csv").open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(stats[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(stats)
    for view in ("figure", "data-only", "pooled"):
        figures(groups, stats, total, out, view)
    print(f"Wrote {out}. Compare the abstract with the full observation figure before reuse.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--data", type=Path, default=DEFAULT, help="Palmer measurement extract (344 rows)"
    )
    cli.add_argument("--out", type=Path, required=True, help="New output directory")
    args = cli.parse_args()
    if not args.data.is_file():
        cli.error("Supply the six-column Palmer extract with --data. See SKILL.md.")
    build(args.data, args.out)
