"""A teaching detail for records that merge at print size. Run figure.py --detail."""

from collections import defaultdict

from matplotlib import pyplot as plt


def draw_detail(frame, folder, gold, ink):
    # A local window, chosen to explain overlap, with a common axis scale in mm.
    x_bounds = (44.35, 45.95)
    y_bounds = (14.1, 14.9)
    inset = frame[frame.length_mm.between(*x_bounds) & frame.depth_mm.between(*y_bounds)]
    if set(inset.species) != {"Gentoo"} or len(inset) != 10:
        raise ValueError("Reconsider the detail window and its labels for these data.")
    inset.to_csv(folder / "detail.csv", index=False)
    points = defaultdict(list)
    for row in inset.itertuples():
        points[row.length_mm, row.depth_mm].append(row.sample)

    fig = plt.figure(figsize=(89 / 25.4, 54 / 25.4), facecolor="white")
    ax = fig.add_axes([13 / 89, 10 / 54, 71 / 89, 35.5 / 54])
    ax.set(
        xlim=x_bounds,
        ylim=y_bounds,
        xlabel="Bill length (mm)",
        ylabel="Bill depth (mm)",
        xticks=[k / 10 for k in range(444, 459, 2)],
        yticks=[14.2, 14.4, 14.6, 14.8],
    )
    ax.set_aspect("equal", adjustable="box")
    ax.tick_params(length=2.2, width=0.6, pad=2, left=True, bottom=True, direction="out")
    ax.grid(False)
    fig.text(
        13 / 89,
        0.937,
        f"Gentoo sample IDs   ·   {len(inset)} records at {len(points)} positions",
        ha="left",
        va="center",
        weight="bold",
        fontsize=7,
        color=ink,
    )
    for (length, depth), ids in points.items():
        label = ", ".join(map(str, ids))
        anchor = f"gentoo-{'-'.join(map(str, ids))}"
        ax.plot(
            length,
            depth,
            marker="s",
            ms=4.9,
            mfc=gold,
            mec=ink,
            mew=0.58,
            ls="",
            gid=anchor,
        )
        if len(ids) > 1:
            ax.plot(length, depth, marker="o", ms=9.8, mfc="none", mec=ink, mew=0.72, ls="")
        ax.annotate(
            label,
            (length, depth),
            xytext=(-8 if len(ids) > 1 else -5, 0),
            textcoords="offset points",
            ha="right",
            va="center",
            color=ink,
            fontsize=7,
        )
    ((length, depth),) = [xy for xy, ids in points.items() if len(ids) > 1]
    first, second = points[length, depth]
    (nearby,) = [r for r in inset.itertuples() if r.length_mm == length and r.depth_mm != depth]
    alt = (
        f"{len(inset)} Gentoo records occupy {len(points)} positions. "
        f"Samples {first} and {second} both measure {length:g} by {depth:g} mm. "
        f"Sample {nearby.sample} has the same length and a depth of {nearby.depth_mm:g} mm."
    )
    title = "Gentoo bill measurements near an exact tie"
    fig.savefig(folder / "detail.pdf", metadata={"Title": title, "CreationDate": None})
    fig.savefig(folder / "detail.svg", metadata={"Title": title, "Description": alt, "Date": None})
    fig.savefig(folder / "detail.png", dpi=300)
    svg = folder / "detail.svg"
    lines = svg.read_text(encoding="utf-8").splitlines()
    svg.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8")
    plt.close(fig)
    caption = (
        f"{title}. The window includes all records with length "
        f"{x_bounds[0]}–{x_bounds[1]} mm and depth {y_bounds[0]}–{y_bounds[1]} mm. "
        "Labels are public sample numbers. Each gold square marks a distinct position. "
        "The ring marks the two records at the same coordinates. This post hoc detail "
        "illustrates overlap. Estimates in the main figure use all eligible records. "
        "Palmer Station LTER data via Horst, Hill and Gorman (2020)."
    )
    (folder / "detail.caption.txt").write_text(caption + "\n", encoding="utf-8")
    (folder / "detail.alt.txt").write_text(alt + "\n", encoding="utf-8")
