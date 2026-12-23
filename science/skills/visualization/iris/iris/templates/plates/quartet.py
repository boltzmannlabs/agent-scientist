"""A quartet glyph above each column or beside each row. Each tree enters once."""

import math
from collections import Counter, defaultdict

from art import topology
from canvas import INK, MID, Canvas, label, require, shade, tint, unique, whole

FIELDS = ("id", "sites", "split")
OPTIONS = ("taxa", "methods", "id_prefix", "bin_width")


def parse_split(key, letters):
    a, sep, b = key.partition("|")
    require(
        sep and len(a) == len(b) == 2 and sorted(a + b) == sorted(letters),
        f"Use all four taxon codes once in {key!r}.",
    )
    halves = sorted((a, b), key=lambda t: letters[0] not in t)
    return "|".join("".join(sorted(t, key=letters.index)) for t in halves)


def render(s, rows, opt, assets):
    unique(rows, "id")
    letters = label(opt.get("taxa", "ABCD"))
    require(
        len(letters) == len(set(letters)) == 4
        and letters.isascii()
        and letters.isalpha()
        and letters.isupper(),
        "Supply four distinct uppercase letters in taxa.",
    )
    a, b, c, d = letters
    keys = [a + b + "|" + c + d, a + c + "|" + b + d, a + d + "|" + b + c]
    methods = opt.get("methods", {})
    require(
        isinstance(methods, dict) and set(methods) <= set(keys),
        "Key each method by the split in taxa order.",
    )
    prefix = opt.get("id_prefix", "")
    require(isinstance(prefix, str), "id_prefix must be text.")
    bin_size = whole(opt.get("bin_width", 1), "bin_width")
    require(bin_size >= 1, "bin_width must be positive.")
    cells = defaultdict(list)
    totals = Counter()
    items = []
    for r in sorted(rows, key=lambda q: q["id"]):
        n = whole(r["sites"], "alignment length")
        require(n >= 1, "Alignment lengths must be positive.")
        key = parse_split(r["split"], letters)
        bucket = n // bin_size * bin_size
        cells[key, bucket].append(r["id"])
        totals[bucket] += 1
        items.append({"id": r["id"], "sites": n, "split": key, "bin_start": bucket})
    sites = sorted(totals)
    require(len(sites) <= 10, "More than ten lengths. Set bin_width in sites or split the figure.")
    n = len(rows)
    digits = max(2, len(str(n)))
    names = [i["id"].removeprefix(prefix) for i in items]
    raw = len(set(names)) == len(names) and all(t and s.extent(t, s.small) <= 2.8 for t in names)
    for i, r in enumerate(items):
        r["display_id"] = names[i] if raw else str(i + 1).zfill(digits)
    mapping = {r["id"]: r["display_id"] for r in items}
    assets["tables"]["identities"] = items
    counts = [sum(len(cells[k, L]) for L in sites) for k in keys]
    legend = [s.term(k, methods.get(k, k.replace("|", " | "))) for k in keys]
    require(len(set(legend)) == 3, "Use distinct display names for each split.")
    roles = [
        s.role(k if k in s.roles else role)[0]
        for k, role in zip(keys, ("first", "second", "third"))
    ]
    for k, c, shape in zip(keys, roles, ("circle", "square", "rounded square")):
        s.identity("split " + k, c, shape)
    max_group = max(len(v) for v in cells.values())
    width = s.width
    wide = not s.compact
    gutter = 29 if wide else 25
    side = (width - gutter - 1) / (3 if wide else len(sites))
    size = max(3.82, max(s.extent(t, s.small) for t in mapping.values()) + 1.25)
    size = max(size, 4.8 if wide else 3.85)
    pitch = size + (0.93 if wide else 0.65)
    per_line = int((side - 2) // pitch)
    require(per_line >= 1, "Choose a larger bin_width or a wider page.")
    if wide:
        heights = [
            max(9.2, 3 + pitch * math.ceil(max(len(cells[k, L]) for k in keys) / per_line))
            for L in sites
        ]
        total = 26 + sum(heights) + 8
    else:
        per_line = max(1, min(per_line, math.ceil(max_group / 8)))
        heights = [
            max(24, 5 + pitch * math.ceil(max(len(cells[k, L]) for L in sites) / per_line))
            for k in keys
        ]
        total = 13 + sum(heights) + 13
    require(
        total <= s.max_height,
        "Too many IDs for this page. Increase the width or split into labeled panels by length.",
    )
    p = Canvas(s, total)

    def tag(x, y, key, k, L):
        color = roles[k]
        gid = p.record(key, x, y, mapping[key], "gene", split=keys[k], sites_bin=L)
        ec = shade(color, 0.74) if k == 2 else color
        fc = tint(color, (0.12, 0.13, 0.2)[k])
        if k == 0:
            p.oval(x, y, size, size, fc, ec, 0.65, gid)
        else:
            p.box(
                x - size / 2,
                y - size / 2,
                size,
                size,
                fc,
                ec,
                0.65,
                0.28 if k == 1 else size * 0.26,
                gid,
            )
        p.text(x, y + 0.04, mapping[key], s.small)

    def desc(k):
        return f"{counts[k]} of {n}  ({counts[k] / n:.0%})"

    if wide:
        p.text(1, 5.9, "Quartet splits", bold=True, align="left")
        p.text(1, 11.9, f"{n} gene trees", s.small, "left", c=MID)
        p.rule(1, 18, width - 1, 18, INK, 0.75)
        p.text(2, 22.5, "Sites" if bin_size == 1 else "Start", bold=True, align="left")
        p.text(21, 22.5, "Genes", bold=True)
        for k in range(3):
            x = gutter + k * side
            topology(p, x + 11, 9, min(18.6, side * 0.38), keys[k].split("|"), roles[k])
            p.text(
                x + 23.7, 6, s.wrap(legend[k], side - 24, s.small, True, 2), s.small, "left", True
            )
            p.text(x + 23.7, 13, desc(k), s.small, "left", span=side - 24)
            p.text(x + 4, 22.5, "Gene ID" if raw else "ID key", bold=True, align="left")
        top = 26
        for L, h in zip(sites, heights):
            y = top + h / 2
            p.rule(1, top, width - 1, top)
            p.text(5.8, y, L, span=10)
            p.text(21, y, totals[L], span=10)
            for k, key in enumerate(keys):
                group = cells[key, L]
                for j, name in enumerate(group):
                    row = j // per_line - (math.ceil(len(group) / per_line) - 1) / 2
                    tag(
                        gutter + k * side + 3.7 + (j % per_line) * pitch,
                        y + row * pitch,
                        name,
                        k,
                        L,
                    )
            top += h
        p.rule(1, top, width - 1, top, INK, 0.75)
    else:
        xs = [gutter + (j + 0.5) * side for j in range(len(sites))]
        p.text(
            1,
            3.6,
            "Alignment sites" if bin_size == 1 else "First site count",
            bold=True,
            align="left",
        )
        p.text(1, 9.3, "Gene count", s.small, "left", c=MID)
        for x, L in zip(xs, sites):
            p.text(x, 3.6, L, s.small, bold=True, span=side - 1)
            p.text(x, 9.3, totals[L], s.small, c=MID, span=side - 1)
        p.rule(1, 13, width - 1, 13, INK, 0.8)
        top = 13
        for k, key in enumerate(keys):
            h = heights[k]
            mid = top + h / 2
            topology(p, 12, mid - 5.6, 16, key.split("|"), roles[k])
            p.text(12, mid + 3.1, legend[k], s.small, bold=True, span=23)
            p.text(12, mid + 7.5, desc(k), s.small, span=23)
            for x, L in zip(xs, sites):
                for j, name in enumerate(cells[key, L]):
                    tag(
                        x + (j % per_line - (per_line - 1) / 2) * pitch,
                        top + h - 4.5 - (j // per_line) * pitch,
                        name,
                        k,
                        L,
                    )
            top += h
            p.rule(1, top, width - 1, top, INK if k == 2 else "#bbc2c5", 0.65)
    note = (
        "Sites give alignment length."
        if bin_size == 1
        else f"Length bins span {bin_size} sites from each start."
    )
    bottom = "One mark per gene tree. " + ("Labels identify genes." if raw else "See the ID table.")
    p.text(
        1, top + 4, note + ("  " + bottom if wide else ""), s.small, "left", c=MID, span=width - 2
    )
    if not wide:
        p.text(1, top + 8.5, bottom, s.small, "left", c=MID, span=width - 2)
    summary = ", ".join(f"{k} in {q}" for k, q in zip(keys, counts))
    interpretation = " ".join(
        f"{key} is labeled {word}."
        for key, word in zip(keys, legend)
        if key in methods or key in s.terms
    )
    caption = (
        f"Three unrooted splits in {n} gene trees. Each diagram shows the two pairs separated by the middle edge. Branch lengths are schematic. {summary}. "
        f"{note} Marks are ordered by identifier within each group. Each tree contributes once irrespective of length or support. {interpretation} "
        "These are descriptive counts of the supplied resolved trees."
    )
    return (
        p,
        caption,
        f"Each labeled mark is one tree. Of {n} trees, {summary}. "
        + (
            "Tree counts by alignment length in sites are "
            if bin_size == 1
            else f"Tree counts by the first site count in each {bin_size}-site bin are "
        )
        + ", ".join(f"{totals[L]} at {L}" for L in sites)
        + ". "
        + interpretation,
    )
