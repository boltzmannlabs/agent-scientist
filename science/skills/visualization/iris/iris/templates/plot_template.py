#!/usr/bin/env python3
"""Render a distribution in the working directory. Keep templates/plates and scripts together.

Use --data readings.csv with group,id,value and --settings settings.json for a new study.
For a full proof with editable SVG and source keys use scripts/figures.py distribution.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from figures import PROFILES, build, json_file, plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", choices=PROFILES, default="general")
    parser.add_argument("--width-mm", type=float)
    parser.add_argument("--data", type=Path)
    parser.add_argument("--settings", type=Path)
    args = parser.parse_args()
    widths = {"nature": 89, "science": 121, "science-art": 90, "cell": 85, "general": 89}
    try:
        result = build(
            "distribution",
            json_file(args.settings),
            data=args.data,
            width=args.width_mm if args.width_mm is not None else widths[args.journal],
            journal=args.journal,
        )
        p = result[0]
        p.fig.savefig("figure.pdf", metadata={"CreationDate": None})
        p.fig.savefig("figure.png", dpi=300)
        plt.close(p.fig)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print("Colors and theme from pypubfigs, Steenwyk and Rokas (2021).")
    if args.journal == "cell":
        print("Cell sizing is provisional.")


if __name__ == "__main__":
    main()
