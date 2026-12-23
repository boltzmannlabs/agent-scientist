"""Compare three recurring identities at the intended size, opacity and background."""

import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from matplotlib import rc_context
from matplotlib.colors import to_hex
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle

from color_metrics import measure, require

SIZES = {"point": 2.5, "line": 0.65, "fill": 12, "text": 8}
CANDIDATES = (
    "contrast_three",
    "deep_three",
    "ink_pine_teal",
    "muted_nine",
    "ito_seven",
)


def compare(use="point", size=None, background="#ffffff", alpha=1, locked=None):
    require(use in SIZES, "Choose point, line, fill or text.")
    size = SIZES[use] if size is None else size
    require(math.isfinite(size) and size > 0, "Use a positive size in points.")
    require(0 < alpha <= 1, "Choose opacity above zero and at most one.")
    require(
        size <= (12 if use == "text" else 18),
        "This proof fits text up to 12 pt or graphics up to 18 pt.",
    )
    minimum = 4.5 if use == "text" else 3
    names = dict.fromkeys([*CANDIDATES, *([locked] if locked else [])])
    results = {name: measure(name, background, alpha) for name in names}
    # Protect a manuscript choice. For new work keep familiar roles when viable.
    eligible = [k for k, v in results.items() if v["minimum_ratio"] >= minimum]
    fine = (use == "line" and size <= 1.2) or (use in ("point", "fill") and size <= 4)
    preference = "deep_three" if fine else "contrast_three"
    pick = locked or (
        preference
        if preference in eligible
        else max(eligible, key=lambda k: results[k]["minimum_gap"], default=None)
    )
    return {
        "use": use,
        "size_pt": size,
        "background": to_hex(background),
        "alpha": alpha,
        "minimum": minimum,
        "locked": locked,
        "choice": pick,
        "review": pick not in eligible,
        "candidates": results,
    }


def draw(path, report):
    """Place the sample centers in millimeters and keep point sizes physical."""
    mm = 25.4 / 72
    choices = report["candidates"]
    height = 39 + 19 * len(choices)
    fig = Figure(figsize=(183 / 25.4, height / 25.4), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 183), ylim=(height, 0))
    ax.set_axis_off()

    def label(x, y, text, size=7, weight="normal", align="left", color="#18263b"):
        ax.text(x, y, text, fontsize=size, weight=weight, color=color, ha=align, va="center")

    size, use = report["size_pt"], report["use"]
    title = {"point": "Points", "fill": "Fills", "line": "Lines", "text": "Text"}[use]
    label(4, 7, f"{title} at {size:g} pt", 12, "bold")
    label(179, 7, f"Background {report['background']}     Opacity {report['alpha']:.0%}",
          8, align="right")
    centers = [54 + 27.8 * j for j in range(5)]
    label(4, 17, "Palette", weight="bold")
    for x, heading in zip(centers, ("Original", "Gray", "Protan", "Deutan", "Tritan"), strict=True):
        label(x, 17, heading, weight="bold", align="center")
    for i, (name, score) in enumerate(choices.items()):
        y = 29.5 + i * 19
        ax.plot([4, 179], [y - 9.5] * 2, color="#d9dfe4", lw=0.5)
        label(4, y - 2, name, weight="bold" if name == report["choice"] else "normal")
        label(4, y + 2.5, f"Min. {score['minimum_ratio']:.2f} to 1", color="#4c5c6d")
        for x, view in zip(centers, score["views"].values(), strict=True):
            *inks, bg = view["patches"]
            ax.add_patch(Rectangle((x - 13, y - 8), 26, 16, color=bg, lw=0))
            for u, ink in zip((x - 8.1, x, x + 8.1), inks, strict=True):
                d = size * mm
                if use == "text":
                    label(u, y, "Aa", size, align="center", color=ink)
                elif use == "line":
                    ax.plot([u - 3, u + 3], [y + 2, y - 2], color=ink, lw=size,
                            solid_capstyle="butt")
                elif use == "fill":
                    ax.add_patch(Rectangle((u - d / 2, y - d / 2), d, d, color=ink, lw=0))
                else:
                    ax.add_patch(Circle((u, y), d / 2, color=ink, lw=0))
    y = height - 10
    ax.plot([4, 179], [y - 9] * 2, color="#a8b3be", lw=0.6)
    if report["locked"]:
        status = f"Preserved {report['locked']}"
    elif report["choice"]:
        status = f"Test {report['choice']} on the figure"
    else:
        status = "No qualifying trio"
    label(4, y - 2, status, 8, "bold")
    label(179, y - 2, "Review contrast" if report["review"] else "Check at final size",
          8, align="right")
    label(4, y + 3, f"Minimum contrast across three marks and five views. "
          f"Screening threshold {report['minimum']:g} to 1. Simulations approximate vision differences.")
    fig.savefig(path, metadata={"CreationDate": None, "Creator": "Iris"})


def build(out, report):
    require(not out.exists() and not out.is_symlink(), "Use a new output folder.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as work:
        dest = Path(work) / "proof"
        dest.mkdir()
        (dest / "colors.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        with rc_context({"font.family": "DejaVu Sans", "pdf.fonttype": 42, "savefig.bbox": None}):
            draw(dest / "proof.pdf", report)
        dest.rename(out)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--use", choices=SIZES, default="point")
    cli.add_argument("--size-pt", type=float)
    cli.add_argument("--background", default="#ffffff")
    cli.add_argument("--alpha", type=float, default=1)
    cli.add_argument(
        "--keep",
        help="Preserve the first three colors of this named palette, even if flagged.",
    )
    cli.add_argument("--out", type=Path, required=True)
    a = cli.parse_args()
    try:
        r = compare(a.use, a.size_pt, a.background, a.alpha, a.keep)
        build(a.out, r)
        print(
            "Review contrast." if r["review"] else "Suggested for proofing.",
            r["choice"] or "No qualifying trio.",
        )
    except (ValueError, OSError) as e:
        cli.error(str(e))
