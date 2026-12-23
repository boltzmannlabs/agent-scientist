"""Calculate planar areas from the original square-pixel masks. Never infer a physical scale."""

import csv
import hashlib
import io
import re
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise
from zipfile import ZipFile

import numpy as np
from PIL import Image


def twice_area(points):
    """Signed shoelace sum, including the last edge."""
    return sum(x * v - y * u for (x, y), (u, v) in pairwise([*points, points[0]]))


def cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])


def envelope(mask):
    """Only the first and last occupied cells in a row can contribute hull corners."""
    yy = np.flatnonzero(mask.any(axis=1))
    left = mask.argmax(axis=1)
    right = mask.shape[1] - mask[:, ::-1].argmax(axis=1)
    corners = sorted(
        {(int(x), int(y) + d) for y in yy for x in (left[y], right[y]) for d in (0, 1)}
    )

    def chain(items):
        side = []
        for pt in items:
            while len(side) >= 2 and cross(side[-2], side[-1], pt) <= 0:
                side.pop()
            side.append(pt)
        return side[:-1]

    return chain(corners) + chain(reversed(corners))


def boundaries(mask):
    """Trace exposed pixel edges with the foreground on the right, including holes."""
    a = mask.astype(np.int8)
    edges = defaultdict(list)
    for axis in (0, 1):
        diff = np.diff(a, axis=axis, prepend=0, append=0)
        for y, x in zip(*np.nonzero(diff), strict=True):
            p = (int(x), int(y))
            q = (int(x) + 1 - axis, int(y) + axis)
            if (diff[y, x] > 0) == (axis == 0):
                edges[p].append(q)
            else:
                edges[q].append(p)
    loops = []
    while edges:
        start = pt = next(iter(edges))
        loop = []
        while True:
            loop.append(pt)
            dest = edges[pt].pop()
            if not edges[pt]:
                del edges[pt]
            pt = dest
            if pt == start:
                break
        # Merge only straight runs. The SVG and the area calculation use the same boundary.
        loops.append(
            [v for k, v in enumerate(loop) if cross(loop[k - 1], v, loop[(k + 1) % len(loop)])]
        )
    if sum(map(twice_area, loops)) != 2 * int(mask.sum()):
        raise ValueError("Mask outline and foreground pixel count disagree.")
    return loops


@dataclass
class Leaf:
    group: str
    species: str
    specimen: str
    reference: Fraction
    pixels: int
    hull: list
    loops: list

    @property
    def key(self):
        return f"{self.group}-{self.specimen}"

    @property
    def area(self):
        return Fraction(twice_area(self.hull), 2)

    @property
    def filled(self):
        return self.pixels / self.area

    @property
    def difference(self):
        return 100 * (self.reference - self.filled)


def load(folder):
    groups = defaultdict(list)
    seen = set()
    with (
        (folder / "specimens.csv").open(encoding="utf-8-sig", newline="") as table,
        ZipFile(folder / "masks.zip") as z,
    ):
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate mask member in archive.")
        credit = z.read("CREDIT.txt").decode("utf-8").strip()
        for row in csv.DictReader(table):
            g, s, i = row["group"], row["species"], row["specimen"]
            if not (
                re.fullmatch("[0-9]{2}", g)
                and re.fullmatch("0[1-9]|1[0-6]", i)
                and s.strip()
                and s.isprintable()
            ):
                raise ValueError(
                    "Use two-digit group and specimen IDs (01 to 16) and a species name."
                )
            key = f"{g}-{i}.tiff"
            if key in seen or (groups[g] and groups[g][0].species != s):
                raise ValueError(f"Duplicate ID or inconsistent taxon at {key}.")
            seen.add(key)
            ref = Fraction(row["solidity"])
            if not 0 < ref <= 1:
                raise ValueError(f"Expected a fraction in (0, 1] at {key}.")
            data = z.read(key)
            if hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise ValueError(f"Mask checksum mismatch at {key}. Check the join.")
            with Image.open(io.BytesIO(data)) as im:
                if im.mode != "1" or im.n_frames != 1:
                    raise ValueError(f"Expected one binary mask at {key}.")
                mask = np.asarray(im)
            if not mask.any():
                raise ValueError(f"Empty mask at {key}.")
            groups[g].append(Leaf(g, s, i, ref, int(mask.sum()), envelope(mask), boundaries(mask)))
    if set(names) != seen | {"CREDIT.txt"} or not credit:
        raise ValueError("Match every input mask and supply CREDIT.txt.")
    if len(groups) != 6 or any(len(group) < 2 for group in groups.values()):
        raise ValueError("This worked layout needs six groups with at least two specimens each.")
    return [sorted(group, key=lambda f: f.specimen) for group in groups.values()], credit


def ranks(group, field):
    """Midranks, computed before formatting values for display."""
    values = [getattr(f, field) for f in group]

    def rank(v):
        return sum(x < v for x in values) + (1 + values.count(v)) / 2

    return {f.key: rank(v) for f, v in zip(group, values, strict=True)}


def export(groups, dest):
    with dest.open("w", encoding="utf-8", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(
            [
                "panel",
                "id",
                "species",
                "mask_pixels",
                "hull_area_px2",
                "mask_pct",
                "table_pct",
                "table_minus_mask_pp",
                "mask_rank",
                "table_rank",
            ]
        )
        for k, group in enumerate(groups):
            left, right = ranks(group, "filled"), ranks(group, "reference")
            for f in group:
                w.writerow(
                    [
                        chr(97 + k),
                        f.key,
                        f.species,
                        f.pixels,
                        float(f.area),
                        float(100 * f.filled),
                        float(100 * f.reference),
                        float(f.difference),
                        left[f.key],
                        right[f.key],
                    ]
                )
