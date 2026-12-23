#!/usr/bin/env python3
"""A small worked example. Run with one new output directory as the argument."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import art
import figures
from canvas import Canvas, Style


def draw(folder):
    style = Style("nature", 89, {"roles": figures.example_roles("time")})
    page = Canvas(style, 48)
    green = style.role("plant")[0]
    blade = art.leaf(page, 7, 23, 54, green)
    art.dimension(page, blade["base"], blade["tip"], -15.7, "Blade length")
    art.leader(page, blade["petiole"], (6, 37), 12, "Petiole")
    art.leader(page, blade["midrib"], (46, 37), 64, "Midrib")
    page.text(1.4, 43.5, "Schematic landmarks. Petiole excluded from length.", style.small, "left")
    try:
        page.check()
        page.fig.savefig(folder / "blade.pdf", metadata={"CreationDate": None})
        page.fig.savefig(folder / "blade.svg")
        figures.group_art(
            folder / "blade.svg",
            page.art,
            "The measured chord extends from the base of the blade to the tip.",
        )
        figures.as_json(folder / "landmarks.json", page.art)
    finally:
        figures.plt.close(page.fig)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    args = cli.parse_args()
    figures.transaction(args.destination, draw)
