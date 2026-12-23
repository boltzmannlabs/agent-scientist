"""Keep a verifiable link from each plotted coordinate back to Palmer LTER.

See the example notes for the upstream citation and license. Normal rendering
reads the local extract only. To check its provenance, pass the original CSV
as the sole argument to this script. Nothing is downloaded or overwritten.
"""

import csv
import hashlib
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "measurements.csv"
RAW_SHA256 = "144f623143c9360fd77322a4f86acb06dc198814dbd2669724c63e6457b907bd"
SPECIES = ("Adelie", "Chinstrap", "Gentoo")
GROUPS = ("Pooled", *SPECIES)
SEASONS = ("PAL0708", "PAL0809", "PAL0910")
DIMS = ["length_mm", "depth_mm"]
KEY = ["season", "species", "individual"]
FIELDS = [*KEY, "sample", *DIMS]


def extract(raw):
    """Select and rename fields, retaining the original sample and individual IDs."""
    if hashlib.sha256(raw.read_bytes()).hexdigest() != RAW_SHA256:
        raise ValueError("Expected the pinned palmerpenguins raw file. See the gallery citation.")
    with raw.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            yield [
                row["studyName"],
                row["Species"].split()[0],
                row["Individual ID"],
                row["Sample Number"],
                row["Culmen Length (mm)"],
                row["Culmen Depth (mm)"],
            ]


def load_data(file=SOURCE):
    """Use the joint complete cases for both correlations and regressions."""
    df = pd.read_csv(file, usecols=FIELDS)[FIELDS]
    if (
        df[KEY + ["sample"]].isna().any().any()
        or df.duplicated(KEY).any()
        or df.duplicated(["species", "sample"]).any()
    ):
        raise ValueError("Missing or repeated identifiers")
    if set(df.species) != set(SPECIES) or set(df.season) != set(SEASONS):
        raise ValueError("Check the groups and seasons for this example")
    for name in DIMS:
        df[name] = pd.to_numeric(df[name], errors="raise")
        known = df[name].dropna()
        if not np.isfinite(known).all() or (known <= 0).any():
            raise ValueError(f"Invalid {name}")
    df = df.sort_values(["species", "sample"], ignore_index=True)
    df["included"] = df[DIMS].notna().all(axis=1)
    df["at_coordinate"] = df.groupby(DIMS)["sample"].transform("size").astype("Int64")
    return df


def estimates(df):
    """One row per displayed effect. All slopes are descriptive OLS with intercept."""
    result = []
    for group in GROUPS:
        subset = df if group == "Pooled" else df[df.species == group]
        for season in ("All", *SEASONS):
            frame = subset if season == "All" else subset[subset.season == season]
            ok = frame[frame.included]
            x, y = (ok[k].to_numpy(dtype=float) for k in DIMS)
            if len(x) < 3 or not np.ptp(x) or not np.ptp(y):
                raise ValueError(f"Cannot estimate a correlation for {group}, {season}")
            slope, intercept = np.polyfit(x, y, 1)
            r = np.corrcoef(x, y)[0, 1]
            if not math.isfinite(r):
                raise ValueError("Non-finite correlation")
            result.append(
                {
                    "group": group,
                    "season": season,
                    "n": len(ok),
                    "excluded": len(frame) - len(ok),
                    "r": r,
                    "slope": slope,
                    "intercept": intercept,
                    "x_min": x.min(),
                    "x_max": x.max(),
                }
            )
    return pd.DataFrame(result).set_index(["group", "season"])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python measurements.py /path/to/penguins_raw.csv")
    with SOURCE.open(encoding="utf-8", newline="") as fh:
        if list(csv.reader(fh)) != [FIELDS, *extract(Path(sys.argv[1]))]:
            raise SystemExit("Source extract differs")
    print("All retained input columns, rows and missing values match the pinned raw file.")
