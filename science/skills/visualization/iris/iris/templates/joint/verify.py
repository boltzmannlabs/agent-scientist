"""Read exported ticks, symbols, margins and ID sets without the drawing code."""

import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
PT = 72 / 25.4


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify(base, source, settings):
    info = json.loads((base / "marks.json").read_text(encoding="utf-8"))
    cfg = json.loads(settings.read_text(encoding="utf-8"))
    check(
        info["source_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest(), "Source changed."
    )
    rows = {}
    identities = {}
    check(cfg["axes"] == info["axes"] and cfg["groups"] == info["groups"], "Settings changed.")
    missing = {}
    with source.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row[cfg["id"]].strip()
            check(key and key not in rows and key not in missing, "Missing or duplicate ID.")
            absent = [a["column"] for a in cfg["axes"] if not row[a["column"]].strip()]
            if absent:
                missing[key] = absent
            else:
                identities[key] = row[cfg["group"]].strip()
                rows[key] = tuple(Decimal(row[a["column"]]) for a in cfg["axes"])
    check(missing == info["excluded"], "Exclusions changed.")
    check(
        {r["id"]: tuple(map(Decimal, r["values"])) for r in info["rows"]} == rows,
        "Indexed values changed.",
    )
    check(
        len(info["rows"]) == len(rows)
        and {r["id"]: r["group"] for r in info["rows"]} == identities,
        "Indexed identities changed.",
    )
    root = ET.parse(base / "figure.svg")
    nodes = [node for node in root.iter() if node.get("id")]
    by = {n.get("id"): n for n in nodes}
    check(len(by) == len(nodes), "Duplicate SVG ID.")

    def text(name):
        return by[name].find("{*}text").text

    def path(name):
        d = by[name].find("{*}path").get("d")
        vals = [float(n) / PT for n in re.findall(r"[-+0-9.e]+", d)]
        return vals[::2], vals[1::2]

    def same(a, b, name):
        check(abs(a - b) < 0.0002, f"Position or count changed at {name}.")

    def scale(i):
        ticks = []
        for name in by:
            if name.startswith(f"tick-{i}-"):
                ticks.append((float(text(name.replace("tick-", "number-"))), path(name)[i % 2][0]))
        (a, b), (u, v) = min(ticks), max(ticks)

        def locate(x):
            return b + (float(x) - a) * (v - b) / (u - a)

        for value, position in ticks:
            same(position, locate(value), f"axis {i}")
        return locate

    def partition(indices):
        groups = defaultdict(list)
        for key in sorted(rows):
            groups[tuple(rows[key][k] for k in indices)].append(key)
        return groups

    # Read the actual SVG lines. A gap between scales must preserve the spine.
    origins = []
    for view in (0, 1):
        xs, ys = path(f"x-axis-{view}")
        vx, vy = path(f"y-axis-{view}")
        for axis, fixed, main, span, edge in (("y", 0, vx, xs, "top"), ("x", 1, ys, vy, "right")):
            name = f"count-{axis}-{view}"
            count = path(name)
            base = path(f"base-{edge}-{view}")
            for pos in [*main, *count[fixed]]:
                same(pos, main[0], name)
            for pos, ref in zip(base[fixed], span, strict=True):
                same(pos, ref, name)
            origin, end = count[1 - fixed]
            for pos in base[1 - fixed]:
                same(pos, origin, name)
            same(end - origin, -8.4 if axis == "y" else 8.4, name)
            origins.append(origin)

    scales = [scale(i) for i in range(4)]
    first = partition([0, 1])
    ties = [g for g in first.values() if len(g) > 1]
    shared = sum(len({rows[k][2:] for k in g}) < len(g) for g in ties)
    check((len(ties), shared) == (info["ties"], info["unresolved"]), "Wrong tie summary.")
    check(info["selected"] in first.values(), "Selection lost members.")
    for j, key in enumerate(info["selected"][:3]):
        check(text(f"row-{j}") == key, "Table ID changed.")
        for i, v in enumerate(rows[key]):
            check(Decimal(text(f"value-{j}-{i}")) == v, "Table value changed.")
    pieces = set()
    for view in (0, 1):
        i = view * 2
        expected = partition([i, i + 1])
        for tag, site in info["sites"].items():
            if site["view"] != view:
                continue
            coords = tuple(map(Decimal, site["values"]))
            check(expected.pop(coords, None) == site["ids"], f"Membership changed at {tag}.")
            check(
                ("ring-" + tag in by) == bool(set(site["ids"]) & set(info["selected"])),
                "Selection ring changed.",
            )
            present = {identities[k] for k in site["ids"]}
            expected_pieces = [
                f"{tag}-{idx}" for idx, label in enumerate(cfg["groups"]) if label in present
            ]
            check(expected_pieces == site["pieces"], f"Symbol identities changed at {tag}.")
            pieces.update(site["pieces"])
            polygons = [path(key) for key in site["pieces"]]
            for d, value in enumerate(coords):
                pos = scales[i + d](value)
                same(site["center"][d], pos, tag)
                # Mixed shapes have unequal extents. The shared cut is at the exact center.
                if d == 0 and len(polygons) > 1:
                    same((max(polygons[0][0]) + min(polygons[-1][0])) / 2, pos, tag)
                else:
                    verts = [v for poly in polygons for v in poly[d]]
                    same((min(verts) + max(verts)) / 2, pos, tag)
        check(not expected, "Missing sites.")
    check(pieces == {k for k in by if k.startswith("site-")}, "Unexpected symbols.")
    for i in range(4):
        expected = partition([i])
        for tag, bar in info["bars"].items():
            if bar["axis"] != i:
                continue
            value = Decimal(bar["value"])
            check(expected.pop((value,), None) == bar["ids"], f"Membership changed at {tag}.")
            xy = path(tag)
            pos = xy[i % 2]
            span = xy[1 - i % 2]
            same((min(pos) + max(pos)) / 2, scales[i](value), tag)
            same(max(span) if i % 2 == 0 else min(span), origins[i], tag)
            same((max(span) - min(span)) * info["count_limit"] / 8.4, len(bar["ids"]), tag)
        check(not expected, "Missing counts.")
    check(set(info["bars"]) == {k for k in by if k.startswith("bar-")}, "Unexpected bars.")
    if cfg.get("illustration") == "iris":
        blades = [a for a in info["art"] if a["component"] == "blade"]
        check(len(blades) == 6 and all(a["svg_id"] in by for a in blades), "Missing iris drawing.")
        for i, part in enumerate(blades[2:]):
            marks = part["landmarks_mm"]
            axis = (0, 1, 1, 0)[i]
            for name, target in zip(
                ("start", "end"), ("base", "tip") if i < 2 else ("near", "far")
            ):
                same(
                    marks[name][axis],
                    marks[target][axis],
                    part["svg_id"],
                )
    return len(rows), len(info["sites"]), len(info["bars"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--data", type=Path, default=HERE / "iris.csv")
    cli.add_argument("--settings", type=Path, default=HERE / "iris.json")
    a = cli.parse_args()
    records, sites, bars = verify(a.folder, a.data, a.settings)
    print(f"Verified {records} records, {sites} positions and {bars} marginal bars.")
