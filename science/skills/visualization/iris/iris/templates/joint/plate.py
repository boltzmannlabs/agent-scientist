"""Draw two joint plots with count margins and a reversible record index."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
sys.path.insert(0, str(HERE.parent / "plates"))
import figures as fg
import reader
from canvas import Canvas, Style, palette, require
from color_metrics import measure
from keys import anatomy
from pairs import group, load, select
from plot import chart, legend, table


def build(out, args):
    require(
        (args.data is None) == (args.settings is None),
        "Use both --data and --settings, or neither.",
    )
    cfg = fg.json_file(args.settings or HERE / "iris.json")
    example = cfg.get("illustration") == "iris"
    source = args.data or HERE / "iris.csv"
    axes, rows, omitted = load(source, cfg, example)
    chosen, ties, unresolved = select(rows, args.id)
    focus = [r.key for r in chosen]
    # Fixed plot style. Only the unlocked teaching example has a palette switcher.
    family = args.palette or "deep_three"
    names = [family]
    if args.data is None and args.palette is None:
        names = ["contrast_three", family, "ink_pine_teal", "muted_nine", "ito_seven"]
    checks = {name: measure(name, "#ffffff", 1) for name in names}
    proof = {
        "use": "point",
        "size_pt": 2.2,
        "background": "#ffffff",
        "alpha": 1,
        "minimum": 3,
        "locked": args.palette,
        "choice": family,
        "review": any(
            min(view["ratios"][:len(cfg["groups"])]) < 3
            for view in checks[family]["views"].values()
        ),
        "candidates": checks,
    }
    colors = palette(family)
    labels = cfg["groups"]
    inks = {k: (i, colors[i]) for i, k in enumerate(labels)}
    peak = max(len(rs) for dim in range(4) for rs in group(rows, [dim]).values())
    cap = peak if peak < 10 else ((peak + 4) // 5) * 5
    info = {
        "panels": cfg["panels"],
        "axes": cfg["axes"],
        "groups": labels,
        "credit": cfg["credit"],
        "source_sha256": fg.sha(source),
        "excluded": omitted,
        "rows": [{"id": r.key, "group": r.group, "values": list(map(str, r.values))} for r in rows],
        "inks": inks,
        "palette": family,
        "needs_contrast_review": proof["review"],
        "muted": args.focus,
        "count_limit": cap,
        "selected": focus,
        "ties": ties,
        "unresolved": unresolved,
    }
    fg.as_json(out / "colors.json", proof)
    for width in sorted(set(args.width or [183, 89])):
        wide = width == 183
        offset = 0 if wide or not example else 38
        top = 44 + offset
        page = Canvas(
            Style("general", width, {"font": "DejaVu Sans"}),
            top + (67 if wide else 136),
        )
        meta = dict(info, width=width, height=page.h, sites={}, bars={}, rectangles=[])
        if example:
            anatomy(page)
        table(
            page,
            94 if example and wide else (47 if wide else 0),
            offset,
            axes,
            chosen,
            labels,
            inks,
            example,
        )
        legend(page, top - 4, labels, inks, example, len(rows))
        for v in range(2):
            at = (94 * v if wide else 0, top if wide else top + 69 * v)
            chart(page, at, v, axes, rows, focus, inks, meta, args.focus, example)
        page.check()
        sizes = [len(group(rows, indices)) for indices in ((0, 1), (2, 3))]
        names = [a.label.lower() if example else a.label for a in axes]
        pairs = [f"{a} and {b}" for a, b in (names[:2], names[2:])]
        notes = (
            f"Two scatterplots show {len(rows)} complete records ({len(omitted)} excluded). "
            f"The first shows {pairs[0]} at {sizes[0]} positions. "
            f"The second shows {pairs[1]} at {sizes[1]} positions. "
        )
        if ties:
            notes += (
                f"The second plot fully separates {ties - unresolved} of the {ties} "
                "sets of records that coincide in the first."
            )
        else:
            notes += "Every record has a distinct position in the first plot."
        second = group(chosen, (2, 3))
        if len(chosen) == 1:
            detail = f"The rings identify record {focus[0]} in both plots."
        elif len(chosen) <= 3:
            ids = ", ".join(focus[:-1]) + (" and " if len(focus) == 2 else ", and ") + focus[-1]
            detail = f"Records {ids} share one position in the first plot. "
            same = next((members for members in second.values() if len(members) > 1), None)
            if same:
                detail += " and ".join(r.key for r in same) + " match on all four measurements."
            else:
                detail += "Each has a distinct position in the second."
        else:
            detail = (
                f"The {len(chosen)} records at the highlighted first position occupy "
                f"{len(second)} positions in the second plot. The table shows three of them."
            )
        anatomy_note = (
            "A schematic iris identifies the petal and sepal. Brackets on the axes show where each dimension is measured. "
            if example
            else ""
        )
        alt = anatomy_note + notes + " " + detail
        caption = (
            alt + " Dashed guides connect selected measurements to their marginal counts. "
            "Each symbol shows one position. Its pieces identify the groups present. "
            "Each bar counts all records at one value. Darker bars include a selected record. "
            + ("Gray marks provide context for the selection. " if args.focus else "")
            + cfg["credit"]
        )
        base = out / str(width)
        base.mkdir()
        for ext in ("pdf", "svg"):
            page.fig.savefig(
                base / f"figure.{ext}",
                metadata={
                    "Title": "Paired measurements and marginal counts",
                    "Creator": "Iris",
                    ("Subject" if ext == "pdf" else "Description"): alt + " " + cfg["credit"],
                    ("CreationDate" if ext == "pdf" else "Date"): None,
                },
            )
        fg.group_art(base / "figure.svg", page.art, alt)
        for suffix, message in (("alt", alt), ("caption", caption)):
            (base / f"figure.{suffix}.txt").write_text(message + "\n", encoding="utf8")
        meta["art"] = page.art
        fg.as_json(base / "marks.json", meta)
        fg.plt.close(page.fig)
    reader.write(out, meta, example, proof)
    print(notes, detail)
    if proof["review"]:
        print("Preserved the requested palette. Review contrast in colors.json.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path)
    cli.add_argument("--settings", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--width", nargs="+", choices=[89, 183], type=int)
    cli.add_argument("--id", help="Select the first-view position containing this stable ID.")
    cli.add_argument("--palette", help="Use this named palette for the print and interactive views.")
    cli.add_argument(
        "--focus",
        action="store_true",
        help="Use gray context around the selected group.",
    )
    args = cli.parse_args()
    try:
        fg.transaction(args.out, lambda dest: build(dest, args))
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
