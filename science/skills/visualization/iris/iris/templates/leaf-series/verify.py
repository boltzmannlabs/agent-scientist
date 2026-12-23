"""Check the two exported figures against the original masks, independently of the renderer."""

import argparse
import csv
import hashlib
import io
import json
import math
import re
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import median
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pymupdf
from matplotlib.tri import Triangulation
from PIL import Image

MM = 25.4 / 72
HERE = Path(__file__).resolve().parent


def areas(data):
    # Independent of the row scan and polygon construction. Triangulate all
    # extremal corners by column, then sum the individual triangle areas.
    mask = np.asarray(Image.open(io.BytesIO(data)))
    rows, cols = np.nonzero(mask)
    extrema = defaultdict(list)
    for x, y in zip(cols, rows, strict=True):
        extrema[int(x)].append(int(y))
    corners = set()
    for x, ys in extrema.items():
        corners.update((xx, yy) for xx in (x, x + 1) for yy in (min(ys), max(ys) + 1))
    pts = np.array(sorted(corners), dtype=np.int64)
    a, b, c = pts[Triangulation(*pts.T).triangles].transpose(1, 0, 2)
    u, v = b - a, c - a
    return len(rows), Fraction(int(np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]).sum()), 2)


def records(source, folder):
    def table(path):
        with path.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    values = table(folder / "measurements.csv")
    proofs = {r["id"]: r for r in values}
    groups = defaultdict(list)
    masks = {}
    with ZipFile(source / "masks.zip") as archive:
        for r in table(source / "specimens.csv"):
            key = r["group"] + "-" + r["specimen"]
            data = archive.read(key + ".tiff")
            assert hashlib.sha256(data).hexdigest() == r["sha256"]
            n, hull = areas(data)
            mask = 100 * n / hull
            ref = 100 * Fraction(r["solidity"])
            masks[key] = {"mask": mask, "table": ref, "area": n, "hull": hull, "diff": ref - mask}
            out = proofs[key]
            assert out["species"] == r["species"] and int(out["mask_pixels"]) == n
            assert Fraction(out["hull_area_px2"]) == hull
            for field, v in [
                ("mask_pct", mask),
                ("table_pct", ref),
                ("table_minus_mask_pp", ref - mask),
            ]:
                assert abs(float(out[field]) - float(v)) < 1e-10, (key, field)
            groups[r["group"]].append(key)
    assert len(masks) == len(values) == sum(map(len, groups.values()))
    for i, ids in enumerate(groups.values()):
        for kind in ("mask", "table"):
            ordered = sorted(masks[k][kind] for k in ids)
            for k in ids:
                v = masks[k][kind]
                rank = (ordered.index(v) + 1 + len(ids) - ordered[::-1].index(v)) / 2
                assert float(proofs[k][kind + "_rank"]) == rank and proofs[k]["panel"] == chr(
                    97 + i
                )
                masks[k][kind + "_rank"] = rank
    return list(groups.values()), masks


def polygon_area(path, ratio):
    # Read the actual exported vertices, adding signed areas so holes subtract.
    total = 0.0
    for part in path.split("M")[1:]:
        xy = np.fromstring(re.sub("[LzZ]", " ", part), sep=" ").reshape(-1, 2)
        xy = (xy - xy[0]) * MM / ratio
        x, y = xy.T
        total += np.dot(x[:-1], y[1:]) - np.dot(y[:-1], x[1:])
    return abs(total) / 2


def vectors(folder, masks):
    marks = json.loads((folder / "marks.json").read_text())
    root = ET.parse(folder / "figure.svg")
    nodes = {n.get("id"): n for n in root.iter() if n.get("id")}
    bucket = defaultdict(list)
    for m in marks:
        node = nodes[m["svg_id"]]
        key = m["key"]
        if key in masks:
            assert node.find("{*}title").text.startswith(key + " ")
        if m["kind"] == "outline":
            for suffix, field in (("", "area"), ("-hull", "hull")):
                if suffix and m["view"] != "both":
                    continue
                path = nodes[m["svg_id"] + suffix].find("{*}path").get("d")
                area = polygon_area(path, m["mm_per_pixel"])
                assert abs(area - float(masks[key][field])) < 0.5, (key, field, area)
        bucket[m["kind"]].append(m)
    return bucket


def read_cases(folder, groups, masks):
    marks = vectors(folder, masks)
    assert Counter(m["key"] for m in marks["point"]) == Counter(masks.keys())
    with pymupdf.open(folder / "figure.pdf") as doc:
        page = doc[0]
        pix = page.get_pixmap(dpi=450)
        objects = page.get_drawings()
        rects = [tuple(z * MM for z in item["rect"]) for item in objects]
        axes = sorted(
            [
                (round(y, 3), x, u)
                for x, y, u, v in rects
                if abs(v - y) < 0.001
                and u - x > 48
                and 65 < y < 150
                and min(abs(y - t) for t in (66.5, 140.5)) < 0.01
            ]
        )
        assert len(axes) == len(groups)
        words = page.get_text("words")
        text = page.get_text()
        illustrated = []
        for ids, (baseline, left, right) in zip(groups, axes, strict=True):
            labels = sorted(
                (a, float(w))
                for a, b, c, d, w, *_ in words
                if left - 1 < (a + c) * MM / 2 < right + 1
                and baseline + 2 < (b + d) * MM / 2 < baseline + 5
            )
            lo, hi = labels[0][1], labels[-1][1]
            ordered = sorted(ids, key=lambda k: (masks[k]["mask"], k))
            illustrated.extend([ordered[0], ordered[-1]])
            for k in (ordered[0], ordered[-1]):
                assert k in text and f"{float(masks[k]['mask']):.2f}%" in text
            points = [m for m in marks["point"] if m["key"] in ids]
            for m in points:
                k = m["key"]
                x, y = m["x_mm"], m["y_mm"]
                assert (
                    abs(lo + (x - left) * (hi - lo) / (right - left) - float(masks[k]["mask"]))
                    < 0.0001
                ), k
                assert any(
                    abs((a + c) / 2 - x) < 0.001
                    and abs((b + d) / 2 - y) < 0.001
                    and 1.6 < c - a < 2.2
                    for a, b, c, d in rects
                ), k

                # Test actual visible ink, including a filled-in or obscured open diamond.
                def pixel(dx, x=x, y=y):
                    return pix.pixel(int((x + dx) * 450 / 25.4), int(y * 450 / 25.4))

                if k == ordered[0]:
                    assert min(pixel(0)) > 245 and min(pixel(1.05)) < 185, k
                else:
                    assert min(pixel(0)) < 160, k
            assert all(
                math.hypot(a["x_mm"] - b["x_mm"], a["y_mm"] - b["y_mm"]) > 2.30
                for j, a in enumerate(points)
                for b in points[:j]
            )
        assert [m["key"] for m in marks["outline"]] == illustrated


def read_companion(folder, groups, masks):
    marks = vectors(folder, masks)
    focus = max(masks, key=lambda k: abs(masks[k]["diff"]))
    assert [m["key"] for m in marks["outline"][:2]] == [focus, focus]
    for items in (marks["cell"], marks["rank"], marks["outline"][2:]):
        assert Counter(m["key"] for m in items) == Counter(masks.keys())
    with pymupdf.open(folder / "figure.pdf") as doc:
        page = doc[0]
        assert focus in page.get_text()
        words = page.get_text("words")
        segments = [
            (item[1] * MM, item[2] * MM)
            for obj in page.get_drawings()
            for item in obj["items"]
            if item[0] == "l" and item[1].y * MM > 130
        ]
        for i, ids in enumerate(groups):
            summary = marks["median"][i]
            assert abs(summary["value"] - median(float(masks[k]["mask"]) for k in ids)) < 1e-9
            for k in ids:
                col = int(k.split("-")[1])
                x, y = 88 + 6 * (col - 1), 53.35 + i * 9.12
                # Inspect the printed number, not just its sidecar value.
                nearby = [
                    s.replace("−", "-")
                    for a, b, c, d, s, *_ in words
                    if abs((a + c) * MM / 2 - x) < 2 and abs((b + d) * MM / 2 - y) < 1
                ]
                assert nearby == [f"{float(masks[k]['diff']):.2f}"], (k, nearby)
                left, right = (
                    131.5 + 29 * (masks[k][side + "_rank"] - 1) / (len(ids) - 1)
                    for side in ("mask", "table")
                )
                assert any(
                    abs(a.y - left) < 0.001
                    and abs(b.y - right) < 0.001
                    and b.x - a.x > 10
                    and i * 30 < a.x < i * 30 + 13
                    for a, b in segments
                ), k


def check(source, out):
    groups, masks = records(source, out)
    read_cases(out / "cases", groups, masks)
    read_companion(out / "companion", groups, masks)
    print(
        f"Matched {len(masks)} masks, all outline areas, individual points, matrix cells and ranks."
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable the checks.")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--input", type=Path, default=HERE / "input")
    args = cli.parse_args()
    check(args.input, args.output)
