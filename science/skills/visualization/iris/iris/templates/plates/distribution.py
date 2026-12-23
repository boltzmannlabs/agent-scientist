"""Place observations next to box plots at their measured y values."""

import math
from collections import defaultdict

import numpy as np
from canvas import (
    INK,
    PT,
    Canvas,
    finite,
    label,
    lanes,
    num,
    palette,
    require,
    scale,
    tick_labels,
    ticks,
    tint,
    unique,
)

FIELDS = ("group", "id", "value")
OPTIONS = ("measure", "label", "unit", "groups", "palette")


def demo(n=20, seed=1):
    rng = np.random.default_rng(seed)
    return [
        {"group": group, "id": f"{k + 1}-{i + 1:03d}", "value": f"{v:.16g}"}
        for k, (group, m) in enumerate(zip(["Control", "Drug A", "Drug B"], [10, 13, 8]))
        for i, v in enumerate(rng.normal(m, 2, n))
    ]


def stagger(sorted_items, delta, limit):
    # Project each preceding disk in the active y band onto the new row.
    # The first x outside every forbidden interval is the leftmost valid one.
    from collections import deque

    active = deque()
    positions = []
    for _, v in sorted_items:
        while active and v - active[0][1] >= delta:
            active.popleft()
        intervals = []
        for x, y in active:
            dx = math.sqrt(max(0.0, 1 - ((v - y) / delta) ** 2))
            intervals.append((x - dx, x + dx))
        u = 0.0
        for start, end in sorted(intervals):
            if start > u + 1e-10:
                break
            u = max(u, end)
        if u > limit:
            return None
        positions.append(u)
        active.append((u, v))
    return positions


def pack(groups, limits, available, dot, font_widths, maximum=145):
    """Try all observations at each height before collapsing any exact ties."""
    lo, hi = limits
    pitch = dot + 0.6 / PT
    require(
        hi > lo and math.isfinite(hi - lo) and dot > 0, "Check the axis limits and symbol size."
    )
    spans = hi - lo
    groups = [sorted(values, key=lambda item: (item[1], item[0])) for values in groups]
    has_ties = any(len({v for k, v in values}) < len(values) for values in groups)
    for combine in [False, True] if has_ties else [False]:
        bundles = []
        for values in groups:
            seen = defaultdict(list)
            for k, v in values:
                seen[(v, None if combine else k)].append(k)
            bundles.append([(ids, key[0]) for key, ids in seen.items()])
        heights = sorted({x for x in (50, 65, 80, 100, 125, 145, maximum) if 42 <= x <= maximum})
        for h in heights:
            plans = []
            for items, text in zip(bundles, font_widths, strict=True):
                step = max(3.5, pitch) if any(len(ids) > 1 for ids, v in items) else pitch
                slots, n = lanes([v for ids, v in items], step * spans / h)
                counts = max(len(ids) for ids, v in items)
                cell = max(7.0, len(str(counts)) * 2.0 + 3.0) if counts > 1 else pitch
                # Box, gutter and point centers. Keep the group label within its column.
                width = max(text + 1.75, 8.7 + cell * n)
                plans.append((width, cell, slots, items))
            if sum(p[0] for p in plans) <= available:
                return h, plans, combine
            if not combine:
                for j in sorted(range(len(plans)), key=lambda i: -plans[i][0]):
                    width, cell, slots, items = plans[j]
                    alt = stagger(items, pitch * spans / h, available / pitch)
                    if alt and max(alt) < max(slots):
                        plans[j] = (
                            max(font_widths[j] + 1.75, 8.7 + cell * (1 + max(alt))),
                            cell,
                            alt,
                            items,
                        )
                    if sum(plan[0] for plan in plans) <= available:
                        return h, plans, False
    raise ValueError(
        "Even after stacking and counting exact ties, these groups cannot fit at this size. Use a wider placement or separate groups on common axes. No observations were discarded."
    )


def render(style, rows, opt, assets):
    unique(rows, "group", "id")
    values = defaultdict(list)
    absent = 0
    for row in rows:
        key = row["group"]
        if row["value"] in ("", "NA"):
            values[key]
            absent += 1
            continue
        values[key].append((row["id"], finite(row["value"], row["id"])))
    groups = opt.get("groups", sorted(values))
    require(
        isinstance(groups, list)
        and all(isinstance(g, str) for g in groups)
        and set(groups) == set(values)
        and len(set(groups)) == len(groups),
        "List each group exactly once in groups.",
    )
    require(all(values[g] for g in groups), "A group has no observations. Report it separately.")
    named = [style.term(g) for g in groups]
    require(len(set(named)) == len(named), "Give each group a distinct display name.")
    xs = [v for g in groups for _, v in values[g]]
    title, (a, b) = style.measure(
        opt.get("measure", "value"), opt.get("label", "Value"), opt.get("unit", "units"), xs
    )
    ticks_y = ticks((a, b), 5)
    words = tick_labels(ticks_y)
    x0 = 8.9 + max(style.extent(t, style.small) for t in words)
    available = style.width - x0 - 1.1
    d = max(math.sqrt(13), float(style.profile["min_marker_pt"] or 0) + 0.1) / PT
    labels = [style.wrap(t, available / len(groups) - 2, style.body, lines=3) for t in named]
    widths = [
        max(style.extent(t), style.extent(f"n = {len(values[g])}", style.small))
        for g, t in zip(groups, labels)
    ]
    top = 4
    foot = 7 + max(len(t.splitlines()) for t in labels) * 3.85
    h, plans, combined = pack(
        [values[g] for g in groups],
        (a, b),
        available,
        d,
        widths,
        min(145, style.max_height - top - foot - 3),
    )
    y = scale(a, b, top + h, top)
    p = Canvas(style, top + h + foot - 0.6)
    p.rule(x0, top, x0, top + h, INK)
    p.rule(x0, top + h, style.width - 1, top + h, INK)
    p.text(3.1, top + h / 2, title, rotation=90, span=h)
    for v, t in zip(ticks_y, words):
        p.text(x0 - 1.65, y(v), t, style.small, "right")
        p.rule(x0 - 1, y(v), x0, y(v), INK)
    colors = palette(label(opt.get("palette", "ito_seven")))
    require(len(groups) <= len(colors), "Choose a palette with at least one color per group.")
    extra = (available - sum(item[0] for item in plans)) / len(groups)
    left = x0
    summaries = []
    for i, (g, t, layout) in enumerate(zip(groups, labels, plans, strict=True)):
        width, cell, slots, items = layout
        col, shape = style.role(g) if g in style.roles else (colors[i], "circle")
        style.identity(g, col, shape)
        if g not in style.roles:
            style.used["roles"][g] = {
                "symbol": shape,
                "color": col,
                "index": i + 1,
                "palette": opt.get("palette", "ito_seven"),
            }
        width += extra
        box = 4.5
        occupied = box + 1.65 + cell * (1 + max(slots))
        u = left + (width - occupied) / 2
        center = u + box / 2
        vector = [v for _, v in values[g]]
        q1, median, q3 = np.quantile(vector, [0.25, 0.5, 0.75])
        inner = [v for v in vector if q1 - 1.5 * (q3 - q1) <= v <= q3 + 1.5 * (q3 - q1)]
        p.rule(center, y(min(inner)), center, y(max(inner)), INK)
        for v in (min(inner), max(inner)):
            p.rule(center - 1.2, y(v), center + 1.2, y(v), INK)
        if q1 != q3:
            p.box(u, y(q3), box, y(q1) - y(q3), tint(col, 0.46), INK, 0.6)
        p.rule(u, y(median), u + box, y(median), INK, 1)
        for slot, (ids, v) in zip(slots, items, strict=True):
            x = u + box + 1.65 + cell * (slot + 0.5)
            gid = p.record(g, x, y(v), v, "observations", members=ids)
            if len(ids) == 1:
                if shape == "circle":
                    p.oval(x, y(v), d, d, col, gid=gid)
                else:
                    p.dot(x, y(v), d, col, shape, gid=gid)
            else:
                p.box(
                    x - cell / 2 + 0.35,
                    y(v) - 1.42,
                    cell - 0.7,
                    2.84,
                    tint(col, 0.18),
                    col,
                    0.55,
                    0.65,
                    gid,
                )
                p.text(x, y(v), f"×{len(ids)}", style.small)
        p.text(left + width / 2, top + h + 2.5 + 1.72 * (len(t.splitlines()) - 1), t)
        p.text(left + width / 2, top + h + foot - 3.7, f"n = {len(vector)}", style.small)
        left += width
        summaries.append(f"{named[i]} has a median of {num(median, 4)} (n = {len(vector)})")
    caption = (
        f"{title} by group. The boxes span the first and third quartiles with medians marked. Whiskers reach the most extreme values within 1.5 interquartile ranges. Horizontal offsets separate observations. "
        + ("Multipliers give counts at exactly equal values. " if combined else "")
        + f"The plot includes {len(xs)} of {len(rows)} observations after excluding missing values."
    )
    return (
        p,
        caption,
        f"{title}. "
        + ". ".join(summaries)
        + "."
        + (f" Missing values excluded, {absent}." if absent else ""),
    )
