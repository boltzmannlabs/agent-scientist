"""Elapsed time, schematic stages and a common scale for all individual trajectories."""

import itertools
import math
import statistics

from art import shoot
from canvas import (
    INK,
    MID,
    RULE,
    Canvas,
    allowed,
    finite,
    label,
    num,
    require,
    scale,
    tick_labels,
    ticks,
)

FIELDS = ("id", "time", "value")
OPTIONS = (
    "measure",
    "label",
    "unit",
    "time_unit",
    "time_label",
    "time_measure",
    "individuals",
    "stages",
    "schedule",
    "max_gap",
    "order",
)


def prepare(s, rows, opt, assets):
    series = {}
    times = set()
    for r in rows:
        key = label(r["id"], "id")
        t = finite(r["time"], "time")
        track = series.setdefault(key, {})
        require(
            t not in track,
            f"Repeated time {t} for {key}. Summarize technical replicates explicitly.",
        )
        track[t] = None if r["value"] in ("", "NA") else finite(r["value"], key)
        times.add(t)
    ids = opt.get("order", sorted(series))
    require(
        isinstance(ids, list) and len(ids) == len(series) and set(ids) == set(series),
        "order must name each individual once.",
    )
    schedule = opt.get("schedule", sorted(times))
    require(isinstance(schedule, list), "Supply schedule as a list of planned times.")
    schedule = [finite(t, "schedule") for t in schedule]
    require(
        times <= set(schedule) and sorted(set(schedule)) == schedule and len(schedule) >= 2,
        "List all distinct times in increasing order, including any planned visits without records.",
    )
    gap = finite(opt["max_gap"], "max_gap") if "max_gap" in opt else schedule[-1] - schedule[0]
    require(gap > 0, "Use a positive maximum gap.")
    summary = []
    for t in schedule:
        values = [v[t] for v in series.values() if v.get(t) is not None]
        summary.append(
            {"time": t, "n": len(values), "median": statistics.median(values) if values else None}
        )
    assets["tables"]["times"] = summary
    missing = []
    for key in ids:
        for t in schedule:
            if series[key].get(t) is None:
                missing.append(
                    {
                        "id": key,
                        "time": t,
                        "status": "missing value" if t in series[key] else "no record",
                    }
                )
    if missing:
        assets["tables"]["gaps"] = missing
    assets["notes"].append(
        "Check that schedule, gap limit and eligible individuals match the design. Changing membership can move the median."
    )
    return ids, series, schedule, gap, summary, missing


def stages(s, opt, clock, limits, w):
    items = opt.get("stages", [])
    require(
        isinstance(items, list), "Supply a list of stages with time, label and optional drawing."
    )
    size = min(22 if s.compact else 26, (w - 6) / max(1, len(items)) - 3)
    plan = []
    for stage in items:
        allowed(stage, ("time", "label", "drawing"), "stage")
        name = s.term(label(stage.get("label"), "stage label"))
        t = finite(stage.get("time"), "stage time")
        require(limits[0] <= t <= limits[1], "Stage outside the time window.")
        drawing = stage.get("drawing")
        require(
            drawing is None or drawing in ("bud", "opening", "expanded"),
            "Draw a bud, opening or expanded shoot, or omit drawing for a text event.",
        )
        plan.append((clock(t), name, drawing))
    if not plan:
        return 0, [], 0
    plan.sort()
    has_art = any(d for x, l, d in plan)
    for side in [size, size * 0.82, size * 0.67, 12.0]:
        locations = []
        prev = -1
        for dest, name, drawing in plan:
            radius = max(side * 0.5 if drawing else 0, s.extent(name, s.small, True) * 0.5)
            u = max(radius + 1.4, min(dest, w - 1.4 - radius))
            if u - prev < radius + 1.5 or (locations and dest - locations[-1][1] < 1):
                break
            locations.append((u, dest, name, drawing))
            prev = u + radius
        else:
            return (side * 0.72 if has_art else 0) + 11.5, locations, side
    raise ValueError(
        "These event labels need more space. Keep major landmarks or choose a wider placement."
    )


def exceptions(series, names, summary, missing, gap):
    """Name traceable exceptions without interpolating gaps or assuming a cohort trend."""
    details = []
    if 0 < len(missing) <= 4:
        absent = ", ".join(f"{names[r['id']]} at {num(r['time'], 4)}" for r in missing)
        details.append(f"Missing observations include {absent}.")
    # Only compare adjacent observations shown as linked in the plot. Do not compare
    # to a median carried forward across a visit without measurements.
    counter = []
    for a, b in itertools.pairwise(summary):
        left, right = a["time"], b["time"]
        if right - left > gap or a["median"] is None or b["median"] is None:
            continue
        for key in names:
            start, end = series[key].get(left), series[key].get(right)
            if start is None or end is None:
                continue
            if (end - start) * (b["median"] - a["median"]) < 0:
                counter.append((abs(end - start), names[key], left, right, start, end))
    if counter:
        _, name, a, b, start, end = max(counter, key=lambda entry: entry[0])
        # A small difference should never read as an increase from x to x.
        if num(start, 4) != num(end, 4) and num(a, 4) != num(b, 4):
            verb, other = ("rises", "falls") if start < end else ("falls", "rises")
            details.append(
                f"From {num(a, 4)} to {num(b, 4)}, {name} {verb} from "
                f"{num(start, 4)} to {num(end, 4)} as the median {other}."
            )
    return " ".join(details)


def render(s, rows, opt, assets):
    ids, series, schedule, gap, summary, missing = prepare(s, rows, opt, assets)
    w = s.width
    names = {k: s.term(k) for k in ids}
    require(len(set(names.values())) == len(ids), "Each individual needs a distinct label.")
    values = [v for track in series.values() for v in track.values() if v is not None]
    require(values, "No observed values.")
    step = 10 ** math.floor(math.log10(max(values) - min(values) or 1)) / 5
    bounds = [
        step * (math.ceil(min(values) / step) - 1),
        step * (math.floor(max(values) / step) + 1),
    ]
    title, vertical = s.measure(
        opt.get("measure", "measurement"),
        opt.get("label", "Value"),
        opt.get("unit", "units"),
        values,
        limits=bounds,
    )
    axis, horizontal = s.measure(
        opt.get("time_measure", "time"),
        opt.get("time_label", "Time"),
        opt.get("time_unit", "units"),
        schedule,
    )
    labels = ticks(vertical, 4)
    words = tick_labels(labels)
    ends = tick_labels(vertical)
    left = max(
        max(s.extent(t, s.small) for t in words + [str(len(series))]) + 4,
        max(s.extent(name, s.small, True) for name in names.values())
        + max(s.extent(t, s.small) for t in ends)
        + 5.6,
    )
    across = not s.compact and len(ids) >= 3
    col = (w - 4.4) / 2 if across else w
    end = col - 4.8
    require(end - left > 35, "Shorten individual names or use a wider placement.")
    x = scale(*horizontal, left, end)
    sp = min(x(v) - x(u) for u, v in itertools.pairwise(schedule))
    require(
        sp >= max(s.min_dot + 0.55, s.extent(str(len(series)), s.small) + 0.8),
        "Scheduled times are too close at this width. Widen or split the time window without changing elapsed times.",
    )
    art_h, plan, size = stages(s, opt, x, horizontal, col)
    top = 11 + art_h
    bottom = top + (29 if s.compact else 35)
    lower = 11 if across else bottom + 18
    h = min(21 if across else 17, (s.max_height - lower - 15) / len(series))
    if across:
        h = max(h, (bottom + 9 - lower) / len(series))
        bottom = lower + h * len(series) - 8.5
    require(h >= 11, "Separate more individuals into small multiples on the same scales.")
    foot = lower + len(series) * h
    p = Canvas(s, foot + 14.5)
    p.heading(1.2, 4.2, f"Median {title[0].lower() + title[1:]}", col - 1)
    if plan:
        color = s.role("plant")[0] if any(r[-1] for r in plan) else None
        for u, dest, name, drawing in plan:
            p.text(u, 10.7, name, s.small, bold=True)
            if drawing:
                shoot(p, u, 14.2 + size * 0.34, size, drawing, color)
            p.line([(u, top - 6.4), (dest, top - 2.4), (dest, top - 0.2)], MID, 0.58)

    def guides(y0, y1):
        for t in schedule:
            p.rule(x(t), y0, x(t), y1, "#dce0e2", 0.52)
        p.rule(left, y0, left, y1, INK, 0.62)

    guides(top, bottom)
    y = scale(*vertical, bottom, top)
    for v, word in zip(labels, words):
        p.text(left - 1.7, y(v), word, s.small, "right")
        p.rule(left - 1, y(v), left, y(v), INK)
    p.rule(left, bottom, end, bottom, INK)
    p.text(left - 1.75, bottom + 4.15, "n", s.small, "right", True)
    for row in summary:
        p.text(x(row["time"]), bottom + 4.15, row["n"], s.small)

    def trace(key, track, y, mid, role, kind):
        coords = [(t, track.get(t)) for t in schedule]
        color, shape = s.identity(kind, *s.role(role))
        for (t, a), (u, b) in itertools.pairwise(coords):
            if a is not None and b is not None and u - t <= gap:
                p.rule(x(t), y(a), x(u), y(b), color, 0.85)
        for t, v in coords:
            ypos = y(v) if v is not None else mid
            gid = p.record(key, x(t), ypos, v, kind, time=t)
            p.dot(
                x(t),
                ypos,
                s.min_dot,
                color if v is not None else MID,
                shape if v is not None else "cross",
                gid=gid,
            )

    trace(
        "median",
        {r["time"]: r["median"] for r in summary},
        y,
        (top + bottom) / 2,
        "second",
        "median",
    )
    offset = col + 4.4 if across else 0
    if across:
        p.axis(left, end, foot + 1.3, horizontal, axis, schedule)
        left += offset
        end += offset
        x = scale(*horizontal, left, end)
    heading = label(opt.get("individuals", "Individuals"))
    p.heading(offset + 1.2, lower - 6.8, f"{heading}   ·   {title}", w - 26 if missing else w - 1)
    if missing:
        p.dot(w - 20, lower - 6.8, s.min_dot, MID, "cross")
        p.text(w - 17.6, lower - 6.8, "No value", s.small, "left", span=16.5)
    for j, k in enumerate(ids):
        mid = lower + h * (j + 0.5)
        y0 = mid - h / 2 + 2.2
        y1 = mid + h / 2 - 2.2
        guides(y0, y1)
        p.text(1.35 + offset, mid, names[k], s.small, "left", True)
        for loc, t in zip((y1, y0), ends):
            p.text(left - 1.9, loc, t, s.small, "right", c=MID)
            p.rule(left - 0.9, loc, left, loc, INK, 0.6)
        trace(k, series[k], scale(*vertical, y1, y0), mid, "first", "individual")
        if j:
            p.rule(offset + 1.2, lower + h * j, w - 1.3, lower + h * j, RULE, 0.5)
    p.axis(left, end, foot + 1.3, horizontal, axis, schedule)
    extra = (
        f" Connections also stop across intervals longer than {num(gap, 4)} {s.used['measures'][opt.get('time_measure', 'time')]['unit']}."
        if "max_gap" in opt
        else ""
    )
    info = f"{len(ids)} individuals at {len(schedule)} scheduled times. {len(values)} of {len(ids) * len(schedule)} scheduled values were observed."
    description = " ".join(
        f"At {num(r['time'], 4)}, "
        + (
            f"the median is {num(r['median'], 4)} (n = {r['n']})."
            if r["median"] is not None
            else "no observations are available."
        )
        for r in summary
    )
    detail = exceptions(series, names, summary, missing, gap)
    caption = (
        f"{title} over time. {info} Counts and medians use available observations at each visit. Lines join adjacent observed visits only."
        + extra
        + (" Crosses denote missing observations." if missing else "")
        + " Individual rows use common limits."
        + (" Stages provide schematic context at the indicated times." if plan else "")
    )
    stage_info = (
        (" Schematic stages in order are " + ", ".join(item[2] for item in plan) + ".")
        if plan
        else ""
    )
    return (
        p,
        caption,
        " ".join(f"{title} by {axis}. {info} {detail} {description}{stage_info}".split()),
    )
