"""Nested observations, one paired change per unit and an optional interval."""

import statistics
from collections import defaultdict

import numpy as np
from canvas import (
    INK,
    MID,
    Canvas,
    finite,
    label,
    lanes,
    num,
    require,
    scale,
    unique,
    whole,
)

FIELDS = ("unit", "condition", "id", "value")
OPTIONS = (
    "conditions",
    "unit_name",
    "measure",
    "label",
    "unit",
    "interval",
    "independent_units",
    "seed",
    "roles",
)


def calculate(rows, conditions, opt):
    unique(rows, "unit", "condition", "id")
    require(
        isinstance(conditions, list)
        and len(conditions) == 2
        and set(conditions) == {r["condition"] for r in rows},
        "Set conditions to [reference, comparison] in the intended order.",
    )
    groups = defaultdict(list)
    for r in rows:
        if r["value"] not in ("NA", ""):
            groups[r["unit"], r["condition"]].append((r["id"], finite(r["value"], r["unit"])))
    results = []
    for unit in sorted({r["unit"] for r in rows}):
        cells = [sorted(groups[unit, condition]) for condition in conditions]
        means = [statistics.mean(v for _, v in cell) if cell else None for cell in cells]
        diff = means[1] - means[0] if None not in means else None
        results.append(
            {
                "unit": unit,
                "n_first": len(cells[0]),
                "n_second": len(cells[1]),
                "first": means[0],
                "second": means[1],
                "change": diff,
            }
        )
    ds = [r["change"] for r in results if r["change"] is not None]
    require(ds, "No complete units. Do not make a paired estimate.")
    estimate = statistics.mean(ds)
    method = opt.get("interval", "none")
    require(method in ("none", "bootstrap"), "Choose none or bootstrap for interval.")
    ci = None
    if method == "bootstrap":
        require(
            opt.get("independent_units") is True,
            "A paired bootstrap requires independent units. Set independent_units only when justified, or use interval none.",
        )
        require(
            len(ds) >= 2 and len(set(ds)) > 1,
            "Insufficient variation to estimate a bootstrap interval. Use interval none.",
        )
        seed = whole(opt.get("seed", 21), "seed")
        rng = np.random.default_rng(seed)
        means = np.concatenate(
            [rng.choice(ds, (200, len(ds)), replace=True).mean(axis=1) for i in range(50)]
        )
        ci = np.quantile(means, [0.025, 0.975]).tolist()
    return groups, results, estimate, ci


def render(s, rows, opt, assets):
    conditions = opt.get("conditions")
    groups, results, estimate, ci = calculate(rows, conditions, opt)
    assets["tables"]["units"] = results
    names = [s.term(c) for c in conditions]
    roles = opt.get(
        "roles", [k if k in s.roles else role for k, role in zip(conditions, ("first", "second"))]
    )
    require(isinstance(roles, list) and len(roles) == 2, "Specify a role for each condition.")
    style = [s.identity(k, *s.role(c)) for k, c in zip(conditions, roles)]
    require(
        style[0] != style[1] and names[0] != names[1],
        "Separate the two condition labels and encodings.",
    )
    unit = label(opt.get("unit_name", "Unit"))
    key = opt.get("measure", "measurement")
    title, limits = s.measure(
        key,
        opt.get("label", "Value"),
        opt.get("unit", "units"),
        [v for items in groups.values() for _, v in items],
    )
    vals = [item["change"] for item in results if item["change"] is not None]
    delta, window = s.measure(
        key + "_change",
        "Change",
        s.used["measures"][key]["unit"],
        vals + [estimate] + (ci or []),
        True,
    )
    require(
        s.used["measures"][key + "_change"]["unit"] == s.used["measures"][key]["unit"],
        "Paired values and differences must have the same units.",
    )
    w = s.width
    left = 4 + max(
        s.extent(unit, s.small, True), max(s.extent(r["unit"], s.small) for r in results)
    )
    cntwidth = max(s.extent(f"{r['n_first']}/{r['n_second']}", s.small) for r in results) + 4
    decimals = 2

    def signed(v):
        return num(v, decimals, True) if v is not None else "NA"

    reported = vals + [estimate] + (ci or [])
    while any(v != 0 and round(v, decimals) == 0 for v in reported) and decimals < 6:
        decimals += 1
    require(
        not any(v != 0 and round(v, decimals) == 0 for v in reported),
        "Rescale small differences before plotting.",
    )
    last = w - 2 - max(s.extent(signed(v), s.small, True) for v in vals + [estimate, None]) - 1.6
    room = last - left - cntwidth - 4
    require(room > 43, "Shorten unit IDs or increase the width.")
    end = left + room * 0.58
    x = scale(*limits, left, end)
    start = end + cntwidth + 4
    dx = scale(*window, start, last)
    pitch = s.min_dot + 0.68
    levels = []
    for item in results:
        stack = []
        for name in conditions:
            cell = sorted(groups[item["unit"], name])
            indices, n = lanes([x(v) for _, v in cell], pitch, [k for k, _ in cell])
            stack.append((cell, indices, max(n, 1)))
        levels.append(stack)
    heights = [5.8 + pitch * sum(c[2] for c in cells) for cells in levels]
    top = 23.6
    foot = top + sum(heights)
    height = foot + 23.8
    p = Canvas(s, height)
    x2 = p.key(1.5, 4.3, roles[0], names[0], open=True)
    x3 = p.key(x2 + 4, 4.3, roles[1], names[1])
    p.rule(x3 + 5, 3.43, x3 + 5, 5.17, INK, 1.2)
    p.text(x3 + 7, 4.3, "Mean", s.small, "left", span=w - x3 - 8)
    p.text(
        1.6,
        10.3,
        f"Change = {names[1]} − {names[0]}. Counts follow the key order.",
        s.small,
        "left",
        c=MID,
        span=w - 3,
    )
    p.heading(left - 1, 17.1, title, end + 2)
    p.heading(start - 2, 17.1, delta, w - 1)
    p.text(1.2, 17.1, unit, s.small, "left", True)
    cnt = (end + start) / 2
    p.text(cnt, 17.1, "n", s.small, bold=True)
    for j, h in enumerate(heights):
        if j % 2 == 0:
            p.box(0.8, top + sum(heights[:j]), w - 1.6, h, "#f3f5f6")
    p.rule(dx(0), top, dx(0), foot + 8, MID, 0.58, True)
    y = top
    for j, (item, cells, h) in enumerate(zip(results, levels, heights)):
        u = item["unit"]
        cy = y + h / 2
        p.text(1.35, cy, u, s.small, "left")
        p.text(cnt, cy, f"{item['n_first']}/{item['n_second']}", s.small)
        v = y + 1.0
        for i, (cell, indices, depth) in enumerate(cells):
            if i:
                v += 2.75
            color, shape = style[i]
            for (id, value), lane in zip(cell, indices):
                yp = v + pitch * (0.5 + lane)
                gid = p.record(id, x(value), yp, value, unit=u, condition=conditions[i])
                p.dot(x(value), yp, s.min_dot, color, shape, i == 0, gid)
            if not cell:
                p.text((left + end) / 2, v + pitch * 0.5, "NA", s.small)
            else:
                xm = x(statistics.mean(z for _, z in cell))
                p.rule(
                    xm,
                    v + pitch * depth + 0.18,
                    xm,
                    v + pitch * depth + 1.6,
                    INK,
                    1.2,
                    gid=p.record(
                        u,
                        xm,
                        v + pitch * depth + 0.89,
                        statistics.mean(z for _, z in cell),
                        "cell mean",
                        condition=conditions[i],
                    ),
                )
            v += pitch * depth
        diff = item["change"]
        if diff is not None:
            p.rule(dx(0), cy, dx(diff), cy, INK, 0.82)
            p.dot(
                dx(diff),
                cy,
                max(s.min_dot, 2.3),
                *s.identity("paired change", s.role("third")[0], "square"),
                gid=p.record(u, dx(diff), cy, diff, "paired change"),
            )
        p.text(w - 1.3, cy, signed(diff), s.small, "right")
        y += h
    p.rule(1, foot, w - 1, foot, INK, 0.65)
    count = len(vals)
    p.text(1.4, foot + 5, f"Mean of {count} paired changes", s.small, "left", True, span=start - 4)
    if ci:
        p.rule(dx(ci[0]), foot + 5, dx(ci[1]), foot + 5, INK, 1.05)
        for val in ci:
            p.rule(dx(val), foot + 3.9, dx(val), foot + 6.1, INK, 0.75)
    p.dot(
        dx(estimate),
        foot + 5,
        2.65,
        INK,
        "diamond",
        gid=p.record("mean", dx(estimate), foot + 5, estimate, "estimate", interval=ci),
    )
    p.text(w - 1.3, foot + 5, signed(estimate), s.small, "right", True)
    p.axis(left, end, foot + 9, limits)
    p.axis(start, last, foot + 9, window)
    final = f"95% bootstrap CI  {signed(ci[0])} to {signed(ci[1])}" if ci else "Descriptive mean"
    p.text(1.3, foot + 19, final, s.small, "left", c=MID, span=w - 32)
    if len(vals) != len(results):
        p.text(w - 1.3, foot + 19, "NA = incomplete", s.small, "right", c=MID)
    missing = len(rows) - sum(len(g) for g in groups.values())
    summary = f"Both conditions were observed in {count} of {len(results)} units. The mean change from {names[0]} to {names[1]} is {signed(estimate)} {s.used['measures'][key]['unit']}."

    # Name uncommon outcomes when this can be done concisely without selecting by effect.
    def group(predicate):
        members = [r["unit"] for r in results if predicate(r["change"])]
        return str(len(members)) + (f" ({', '.join(members)})" if 0 < len(members) <= 3 else "")

    changes = [
        (term, group(test))
        for term, test in (
            ("increased", lambda d: d is not None and d > 0),
            ("unchanged", lambda d: d == 0),
            ("decreased", lambda d: d is not None and d < 0),
            ("incomplete", lambda d: d is None),
        )
    ]
    directions = ", ".join(f"{n} {term}" for term, n in changes)
    info = (
        f" The interval is a 95% percentile bootstrap of the mean change, resampling {count} independent units with replacement 10,000 times using seed {opt.get('seed', 21)}."
        if ci
        else ""
    )
    if ci:
        assets["notes"].append(
            "Confirm independence at the unit level and whether the percentile interval is suitable for this sample size and design."
        )
    return (
        p,
        (
            f"{title} by paired unit. {summary} Observations are stacked within unit and condition. Ticks below each set mark within-unit means. Counts give observed values in key order. The counts exclude missing observations ({missing} of {len(rows)}). Squares show paired differences of means. The diamond weights complete units equally."
            + info
        ),
        (f"{title}. {summary} By unit, {directions}. {final}."),
    )
