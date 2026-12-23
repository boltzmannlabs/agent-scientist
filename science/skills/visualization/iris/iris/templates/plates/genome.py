"""Directional intervals, connections, transcript blocks and measurements on a common axis."""

import itertools
from collections import defaultdict

from art import domains, feature
from canvas import (
    INK,
    MID,
    Canvas,
    finite,
    label,
    label_lanes,
    num,
    require,
    scale,
    tick_labels,
    ticks,
    tint,
    unique,
    whole,
)

FIELDS = ("kind", "track", "id", "start", "end", "strand", "role", "value")
OPTIONS = (
    "window",
    "order",
    "link_genes",
    "measure",
    "label",
    "unit",
    "axis",
    "highlight",
    "protein_lengths",
)


def render(s, rows, opt, assets):
    unique(rows, "track", "id")
    tracks = defaultdict(list)
    kinds = {}
    coords = []
    values = []
    missing = 0
    proteins = defaultdict(list)
    for row in rows:
        r = row.copy()
        if r["kind"] == "domain":
            proteins[r["track"]].append(r)
            continue
        key = r["track"]
        kind = r["kind"]
        require(
            kind in ("gene", "segment", "exon", "point") and kinds.get(key, kind) == kind,
            f"Use a single kind of record per track. Check {key}.",
        )
        kinds[key] = kind
        r["a"] = whole(r["start"], "start")
        require(r["a"] >= 0, "Use nonnegative coordinates.")
        coords.append(r["a"])
        r["color"], r["shape"] = s.role(r["role"])
        if kind == "point":
            require(
                not r["end"] and not r["strand"],
                "Leave end and strand empty for point observations.",
            )
            if r["value"] in ("NA", ""):
                r["v"] = None
                missing += 1
            else:
                r["v"] = finite(r["value"], "signal")
                values.append(r["v"])
        else:
            r["b"] = whole(r["end"], "end")
            require(
                r["a"] < r["b"] and not r["value"] and r["strand"] in ("+", "-", "."),
                f"Use increasing half-open intervals and a strand (+, - or .) on {key}.",
            )
            require(
                kind != "exon" or r["strand"] == ".",
                "This exon view is unstranded. Use gene features to indicate direction.",
            )
            coords.append(r["b"])
        tracks[key].append(r)
    require(tracks, "Add a coordinate track or draw a stand-alone protein with art.domains.")
    lengths = opt.get("protein_lengths", {})
    require(
        isinstance(lengths, dict)
        and set(lengths) == set(proteins)
        and set(proteins).isdisjoint(tracks),
        "Give every distinct protein track its length in protein_lengths. Use separate genomic track names.",
    )
    order = opt.get(
        "order", sorted(tracks, key=lambda k: ((kinds[k] == "point", kinds[k] == "exon"), k))
    )
    require(
        isinstance(order, list) and len(order) == len(set(order)) and set(order) == set(tracks),
        "List each track once in order.",
    )
    require(
        len({s.term(k) for k in list(tracks) + list(proteins)}) == len(tracks) + len(proteins),
        "Give every track a distinct display name.",
    )
    bounds = opt.get("window", [min(coords), max(coords)])
    require(isinstance(bounds, list) and len(bounds) == 2, "Choose two window endpoints.")
    a, b = (whole(v, "window endpoint") for v in bounds)
    require(
        a >= 0 and a < b and a <= min(coords) and max(coords) <= b,
        "The window must span the entire input.",
    )
    highlight = opt.get("highlight")
    if highlight is not None:
        require(
            isinstance(highlight, list) and len(highlight) == 2, "Choose two highlight endpoints."
        )
        h0, h1 = (whole(v, "highlight") for v in highlight)
        require(a <= h0 < h1 <= b, "Check highlighted coordinates.")
    link = opt.get("link_genes", False)
    require(type(link) is bool, "Set link_genes to true only for verified matching IDs.")
    signals = [k for k in order if kinds[k] == "point"]
    if signals:
        metric, limits = s.measure(
            opt.get("measure", "signal"),
            opt.get("label", "Signal"),
            opt.get("unit", "units"),
            values,
            include_zero=True,
        )
        ytick = ticks(limits, 4)
        labelspace = max(s.extent(t, s.small) for t in tick_labels(ytick)) + 2.8
    else:
        labelspace = 0
    left = 3.5 + max(s.extent(s.term(k)) for k in order + list(proteins)) + labelspace
    end = s.width - max(4, s.extent(str(b), s.small) / 2 + 1)
    require(end - left >= 39, "Shorten track names or increase the placement width.")
    px = scale(a, b, left, end)
    layout = []
    y = 1
    prior = None
    block_names = {
        "gene": "Gene order",
        "segment": "Block order",
        "exon": "Exon structure",
        "point": "Measurements",
    }
    for key in order:
        records = sorted(tracks[key], key=lambda r: (r["a"], r["id"]))
        kind = kinds[key]
        heading = None
        if kind != prior:
            heading = y + 3
            y += 7.6
        if kind == "point":
            h = 21 if s.compact else 22
            top = y + 1
            py = scale(*limits, top + h, top)
            cloud = []
            for r in records:
                u = px(r["a"])
                v = py(r["v"]) if r["v"] is not None else top + h + 3.8
                require(
                    all((u - x) ** 2 + (v - z) ** 2 >= (s.min_dot + 0.27) ** 2 for x, z in cloud),
                    f"Two values overlap in {key}. Split the track or magnify the window.",
                )
                cloud.append((u, v))
            entry = (key, records, heading, top + h / 2, py)
            y = top + h + (8 if any(r["v"] is None for r in records) else 5)
        else:
            spans = []
            for r in records:
                r["u"], r["v"] = px(r["a"]), px(r["b"])
                center = (r["u"] + r["v"]) / 2
                half = s.extent(r["id"], s.small) / 2
                require(
                    r["v"] - r["u"] >= 0.48,
                    "A feature is too small for this scale. Magnify the interval.",
                )
                spans.append((min(r["u"], center - half), max(r["v"], center + half), r["id"]))
            slots, n = label_lanes(spans, 0.6)
            require(
                n == 1 or kind != "exon",
                "Overlapping exons or labels in the same form. Inspect annotation or use a larger placement.",
            )
            for r in records:
                r["slot"] = slots[r["id"]]
            base = y + 4.6
            entry = (key, records, heading, base, None)
            y = base + (n - 1) * 9 + (12 if link and kind in ("gene", "segment") else 5)
        layout.append(entry)
        prior = kind
    bottom = y + 1
    p = Canvas(s, bottom + 18 + ((9 + 18 * len(proteins)) if proteins else 0))
    if highlight is not None:
        for key, rs, head, mid, py in layout:
            if py:
                p.box(
                    px(h0),
                    py(limits[1]),
                    px(h1) - px(h0),
                    py(limits[0]) - py(limits[1]),
                    tint(s.role("third")[0], 0.16),
                )
            elif kinds[key] == "exon":
                p.box(px(h0), mid - 4.6, px(h1) - px(h0), 8.6, tint(s.role("third")[0], 0.16))
    linked = 0
    if link:
        for (k, rs, _, y, _), (k2, rs2, _, z, _) in itertools.pairwise(layout):
            if kinds[k] not in ("gene", "segment") or kinds[k] != kinds[k2]:
                continue
            for r in rs:
                for t in rs2:
                    if r["id"] == t["id"]:
                        require(
                            r["role"] == t["role"],
                            "Matching intervals need the same role across tracks.",
                        )
                        y1 = y + 9 * r["slot"] + 2.2
                        y2 = z + 9 * t["slot"] - 2.2
                        require(y2 > y1, "Cannot link overlapping rows. Separate tracks.")
                        p.poly(
                            [(r["u"], y1), (r["v"], y1), (t["v"], y2), (t["u"], y2)],
                            tint(r["color"], 0.13),
                            "none",
                        )
                        for edge in ("u", "v"):
                            p.rule(r[edge], y1, t[edge], y2, tint(r["color"], 0.45), 0.5)
                        linked += 1
        require(linked, "No adjacent gene or block tracks share an identifier.")

    peaks = []
    for key, rs, head, y, py in layout:
        kind = kinds[key]
        if head:
            title = metric if py else block_names[kind]
            p.heading(1.2, head, title, s.width - 2)
        p.text(1.3, y, s.term(key), align="left")
        if py:
            p.rule(left, py(0), end, py(0), MID)
            p.rule(left, py(limits[0]), left, py(limits[1]), INK)
            for val, t in zip(ytick, tick_labels(ytick)):
                p.rule(left - 1, py(val), left, py(val), INK)
                p.text(left - 1.8, py(val), t, s.small, "right")
            for r in rs:
                if r["v"] is not None:
                    p.rule(px(r["a"]), py(0), px(r["a"]), py(r["v"]), tint(r["color"], 0.58), 0.8)
            for r in rs:
                x = px(r["a"])
                loc = py(r["v"]) if r["v"] is not None else py(limits[0]) + 3.8
                gid = p.record(r["id"], x, loc, r["v"], "position", track=key, coordinate=r["a"])
                if r["v"] is None:
                    p.text(x, loc, "NA", s.small, gid=gid)
                else:
                    p.dot(x, loc, s.min_dot, r["color"], r["shape"], gid=gid)
            seen = [q for q in rs if q["v"] is not None]
            if seen:
                peak = max(seen, key=lambda q: q["v"])
                peaks.append(f"{s.term(key)} reaches {num(peak['v'], 4)} at {peak['a']}")
        else:
            for slot in sorted({r["slot"] for r in rs}):
                p.rule(left, y + 9 * slot, end, y + 9 * slot, MID)
            for r in rs:
                x = (r["u"] + r["v"]) / 2
                yy = y + 9 * r["slot"]
                gid = p.record(
                    r["id"], x, yy, [r["a"], r["b"]], kind, track=key, strand=r["strand"]
                )
                feature(p, r["u"], r["v"], yy, 4.4, r["color"], r["strand"], True)
                inside = r["v"] - r["u"] >= s.extent(r["id"], s.small) + 3
                p.text(x, yy if inside else yy - 4, r["id"], s.small, gid=gid)
    p.axis(
        left,
        end,
        bottom,
        (a, b),
        label(opt.get("axis", "Position (bp)")),
        positions=[a + (b - a) * j / 4 for j in range(5)] if (b - a) % 4 == 0 else None,
    )
    note = (
        "Arrows show orientation."
        if any(r["strand"] in ("+", "-") for r in rows)
        else "Shared genomic coordinates."
    )
    if missing:
        note += "  NA = unmeasured."
    p.text(1.2, bottom + 13.6, note, s.small, "left", c=MID)
    if proteins:
        p.heading(1.2, bottom + 21, "Protein domains (aa)", s.width - 1)
        maximum = max(whole(length, "protein length") for length in lengths.values())
        for j, (key, size) in enumerate(lengths.items()):
            size = whole(size, "protein length")
            require(size > 0, "Choose positive protein lengths.")
            regions = []
            colors = {}
            prev = 0
            y = bottom + 29 + j * 18
            p.text(1.3, y, s.term(key), align="left")
            for r in sorted(proteins[key], key=lambda r: whole(r["start"], "start")):
                u, v = whole(r["start"], "start"), whole(r["end"], "end")
                require(
                    not r["value"] and r["strand"] == "." and prev <= u < v <= size,
                    f"Check domain {r['id']} in {key}. Use . for strand, blank value, separate rows for overlaps and half-open limits.",
                )
                prev = v
                name = r["id"]
                regions.append((name, u, v))
                colors[name] = s.role(r["role"])[0]
            length = (end - left) * size / maximum
            anchors = domains(p, left, y, length, 5, size, regions, colors)
            for name, u, v in regions:
                x, cy = anchors[name]["middle"]
                gid = p.record(name, x, cy, [u, v], "domain", track=key, unit="aa")
                p.text(x, cy, name, s.small, gid=gid, span=length * (v - u) / size - 1)
            p.axis(
                left,
                left + length,
                y + 4.5,
                (0, size),
                positions=[0, size] if size % 2 else [0, size / 2, size],
            )
    caption = f"Features on a shared coordinate axis from {a} to {b}. Intervals include the start and exclude the end. {note} "
    if linked:
        caption += f"Ribbons connect the {linked} matching block IDs, joining left to left and right to right. "
    if highlight is not None:
        caption += f"Shading on the transcript and signal tracks marks [{h0}, {h1}). "
    if signals:
        caption += f"{metric} has {len(values)} observed and {missing} missing values. "
    if len(p.panels) > 1:
        caption += (
            "Genomic tracks in order show "
            + ", ".join(block_names[kinds[k]].lower() for k, rs, head, y, py in layout if head)
            + "."
        )
    if proteins:
        caption += " Protein lengths share a separate amino-acid scale. Domain boundaries are zero-based and half-open. No genomic correspondence is implied."
    desc = " ".join(
        f"{s.term(k)} reads "
        + ", ".join(r["id"] + (" reverse" if r["strand"] == "-" else "") for r in rs)
        + "."
        for k, rs, head, y, py in layout
        if not py
    )
    for k in lengths:
        desc += (
            f" {s.term(k)} domains in order are "
            + ", ".join(
                r["id"] for r in sorted(proteins[k], key=lambda z: whole(z["start"], "start"))
            )
            + "."
        )
    return (
        p,
        caption.strip(),
        desc
        + " "
        + ". ".join(peaks)
        + ("." if peaks else "")
        + (f" Missing measurements, {missing}." if missing else ""),
    )
