"""Two explicit sets of predictions, one collection of observed records, three compositions."""

import statistics

from art import receptor
from canvas import (
    INK,
    MID,
    RULE,
    Canvas,
    finite,
    label,
    lanes,
    num,
    require,
    scale,
    tick_labels,
    ticks,
    unique,
)

FIELDS = ("state", "id", "value", "prediction_a", "prediction_b")
OPTIONS = ("states", "models", "control", "label", "unit", "measure", "limits", "interpretation")


def prepare(s, rows, opt, assets):
    unique(rows, "state", "id")
    states = opt.get("states")
    require(
        isinstance(states, dict)
        and 2 <= len(states) <= 5
        and set(states) == {r["state"] for r in rows},
        "Supply states in display order, mapping each of 2–5 state names to a drawing.",
    )
    require(
        set(states.values()) <= {"empty", "docked", "free", "blocked", "proposal"},
        "Drawings must be empty, free, docked, blocked or proposal.",
    )
    models = opt.get("models")
    require(
        isinstance(models, list) and len(models) == 2 and len(set(models)) == 2,
        "Name the two models in column order.",
    )
    control = opt.get("control")
    require(control is None or control in states, "Check the control state.")
    data = []
    summary = []
    for k, drawing in states.items():
        records = sorted((r for r in rows if r["state"] == k), key=lambda r: r["id"])
        predicted = {
            (finite(r["prediction_a"], "prediction_a"), finite(r["prediction_b"], "prediction_b"))
            for r in records
        }
        require(
            len(predicted) == 1,
            f"Conflicting predictions within {k}. Use one prediction per model per state.",
        )
        a, b = predicted.pop()
        values = [
            (r["id"], finite(r["value"], r["id"])) for r in records if r["value"] not in ("", "NA")
        ]
        n = len(values)
        total = len(records)
        avg = statistics.mean(x for _, x in values) if n else None
        data.append(
            {
                "key": k,
                "label": s.term(k),
                "control": control == k,
                "drawing": drawing,
                "values": values,
                "n": f"{n}/{total}",
                "pred": (a, b),
                "avg": avg,
            }
        )
        summary.append(
            {
                "state": k,
                "n": n,
                "total": total,
                "mean": avg,
                "prediction_a": a,
                "prediction_b": b,
                "error_a": None if avg is None else avg - a,
                "error_b": None if avg is None else avg - b,
            }
        )
    require(len({r["label"] for r in data}) == len(states), "Give every state a distinct name.")
    xs = [v for r in data for _, v in r["values"]]
    require(xs, "No observed outcomes.")
    extras = [v for r in data for v in r["pred"]]
    title, limits = s.measure(
        opt.get("measure", "response"),
        opt.get("label", "Response"),
        opt.get("unit", "units"),
        xs + extras,
        limits=opt.get("limits"),
    )
    assets["tables"]["predictions"] = summary
    assets["notes"].append(
        "Confirm the drawn states and model predictions against the study. Check how each control distinguishes alternatives."
    )
    return data, title, limits, [s.term(label(m)) for m in models]


def legend(p, x, y, names):
    s = p.s
    for i, name in enumerate(["Observed"] + names):
        if i == 1:
            p.text(x + 1, y, "Predicted", s.small, "left", c=MID)
            x += s.extent("Predicted", s.small) + 4
        glyph(p, x + 1.3, y, i)
        p.text(x + 3.8, y, name, s.small, "left")
        x += 7 + s.extent(name, s.small)
    return x


def glyph(p, x, y, i, gid=None):
    s = p.s
    color = s.role(("first", "second", "third")[i])[0]
    p.dot(
        x,
        y,
        s.min_dot if i == 0 else max(s.min_dot, 2.5),
        color,
        ("circle", "diamond", "square")[i],
        i > 0,
        gid,
    )


def draw_state(p, r, x, y, w):
    colors = [p.s.role(k)[0] for k in ("first", "second", "third")]
    return receptor(p, x, y, w, r["drawing"], *colors)


def stack(data, pos, step):
    for r in data:
        values = r["values"]
        indices, n = lanes([pos(v) for _, v in values], step, [i for i, v in values])
        r.update(indices=indices, depth=max(1, n))
    return max(r["depth"] for r in data)


def observations(p, r, pos, offset, step, vertical=False):
    n = r["depth"]
    for (k, v), lane in zip(r["values"], r["indices"]):
        along = offset + (lane - (n - 1) / 2) * step
        x, y = (along, pos(v)) if vertical else (pos(v), along)
        glyph(p, x, y, 0, p.record(k, x, y, v, state=r["key"]))
    if not r["values"]:
        p.text(
            *((offset, pos(r["pred"][0])) if vertical else (pos(r["pred"][0]), offset)),
            "NA",
            p.s.small,
        )


def prediction(p, r, i, x, y):
    gid = p.record(r["key"], x, y, r["pred"][i], "prediction", model="ab"[i])
    glyph(p, x, y, i + 1, gid)


def state_text(r):
    return r["label"] + (" *" if r["control"] else "")


def footer(p, y, data):
    s = p.s
    p.text(1.3, y, "n = observed / total", s.small, "left", c=MID)
    if any(r["control"] for r in data):
        p.text(p.w - 1.3, y, "* Control", s.small, "right", c=MID)


def horizontal(s, data, title, limits, models, integrated):
    w = s.width
    step = s.min_dot + 0.76
    label_width = max(s.extent(state_text(r), s.small, True) for r in data)
    count_width = max(s.extent(r["n"], s.small) for r in data)
    art_width = 22 if s.compact else 30
    left = 4 + max(label_width, art_width if integrated else 13)
    if integrated:
        left = max(left, 9 + s.extent("Proposed states", s.body, True))
    table = not s.compact and not integrated
    end = w - count_width - 5 - (54 if table else 0)
    require(end - left > 31, "Use shorter state labels or a wider placement.")
    x = scale(*limits, left, end)
    stack(data, x, step)
    top = 17
    heights = [
        max(art_width * 0.84 + 9 if integrated else 0, 14.5 + step * r["depth"]) for r in data
    ]
    bottom = top + sum(heights)
    size = min((w - 3) / len(data) - 4, 19 if s.compact else 24)
    height = bottom + 14.4 + (size * 0.83 + 21 if not integrated else 0)
    p = Canvas(s, height)
    legend(p, 1.4, 4, models)
    if integrated:
        p.heading(1.2, 11.1, "Proposed states", left)
        p.heading(left, 11.1, title, end)
    else:
        p.heading(1.3, 11.1, title, end)
    count_x = end + 3 + count_width / 2
    if table:
        p.heading(w - 49, 5, "Mean − prediction", w - 1)
        for i, m in enumerate(models):
            p.text(w - 37 + 24 * i, 11.1, m, s.small, bold=True, span=22)
    p.text(count_x, 11.1, "n", s.small, bold=True)
    for v in ticks(limits, 5):
        p.rule(x(v), top, x(v), bottom, "#d7dcdd", 0.5)
    y = top
    for r, h in zip(data, heights):
        cy = y + h / 2
        if y != top:
            p.rule(1.2, y, w - 1, y, RULE, 0.52)
        p.text(count_x, cy, r["n"], s.small)
        if table:
            for i, v in enumerate(r["pred"]):
                residual = "NA" if r["avg"] is None else num(r["avg"] - v, 2, True)
                p.text(w - 37 + 24 * i, cy, residual, s.small, span=22)
        if integrated:
            p.text(left / 2, y + 3.3, state_text(r), s.small, bold=True)
            draw_state(p, r, left / 2, cy + 4.3, art_width)
        else:
            p.text(1.3, cy, state_text(r), s.small, "left", True)
        observations(p, r, x, cy - 4.05, step)
        loc = cy + 0.5 * r["depth"] * step + 0.05
        for i, v in enumerate(r["pred"]):
            prediction(p, r, i, x(v), loc + 4 * i)
        y += h
    p.axis(left, end, bottom, limits)
    footer(p, bottom + 10, data)
    if not integrated:
        p.heading(1.2, bottom + 17.9, "Proposed states", w - 1)
        for i, r in enumerate(data):
            u = (i + 0.5) * w / len(data)
            draw_state(p, r, u, bottom + 23 + 0.48 * size, size)
            p.text(u, height - 4, state_text(r), s.small, bold=True, span=w / len(data) - 1.8)
    return p


def vertical(s, data, title, limits, models):
    w = s.width
    h = 52 if s.compact else 62
    positions = ticks(limits, 5)
    words = tick_labels(positions)
    left = 4.2 + max(s.extent(word, s.small) for word in words)
    column = (w - left - 1) / len(data)
    size = min(column - 3, 40 if not s.compact else 30)
    require(size > 12, "Try a wider placement for these states.")
    head = 10.6 + 0.82 * size
    top = head + 22.6
    bottom = top + h
    y = scale(*limits, bottom, top)
    step = s.min_dot + 0.7
    depth = stack(data, y, step)
    need = depth * step + 10
    require(need < column, "Use the integrated or wider layout for these tied observations.")
    p = Canvas(s, bottom + 15.5)
    p.heading(1.3, 4.2, "Proposed states", w - 1)
    p.heading(1.3, head + 10, title, w - 1)
    legend(p, 1.3, head + 16.3, models)
    p.rule(left, top, left, bottom, INK)
    for v, t in zip(positions, words):
        p.rule(left, y(v), w - 1, y(v), "#d7dcdd", 0.5)
        p.text(left - 1.7, y(v), t, s.small, "right")
    for i, r in enumerate(data):
        u = left + (i + 0.5) * column
        draw_state(p, r, u, 9 + 0.47 * size, size)
        p.text(u, head + 1, state_text(r), s.small, bold=True, span=column - 1.6)
        if i:
            p.rule(u - column * 0.5, top, u - column * 0.5, bottom, RULE, 0.52, True)
        observations(p, r, y, u, step, True)
        for j, v in enumerate(r["pred"]):
            du = min(0.36 * column, 2.8 + depth * step * 0.57)
            prediction(p, r, j, u + (1 if j else -1) * du, y(v))
        p.text(u, bottom + 5, f"n = {r['n']}", s.small, span=column - 1.2)
    footer(p, bottom + 11.3, data)
    return p


def render(s, rows, opt, assets):
    data, title, limits, models = prepare(s, rows, opt, assets)
    require(len(set(models)) == 2, "Choose distinct names for the models.")
    s.identity("observed response", s.role("first")[0], "circle")
    for k, role, shape in zip(opt["models"], ("second", "third"), ("diamond", "square")):
        s.identity(k, s.role(role)[0], shape)
    mode = opt["_design"]
    p = (
        vertical(s, data, title, limits, models)
        if mode == "mechanism"
        else horizontal(s, data, title, limits, models, mode == "integrated")
    )
    text = opt.get("interpretation")
    summary = " ".join(
        f"{r['label']} ({r['n']}) has mean {num(r['avg']) if r['avg'] is not None else 'NA'} with predictions {num(r['pred'][0])} and {num(r['pred'][1])}."
        for r in data
    )
    control = next((r["label"] for r in data if r["control"]), None)
    guide = (
        " A dashed outline indicates a proposed state."
        if any(r["drawing"] == "proposal" for r in data)
        else ""
    ) + (
        " A dark bar denotes a capped site." if any(r["drawing"] == "blocked" for r in data) else ""
    )
    caption = (
        f"{title} under proposed receptor states. Circles are observed outcomes. Open diamonds and squares give the predictions of {models[0]} and {models[1]}, respectively. "
        + (label(text) + " " if text else "")
        + ("The asterisk marks the control, " + control + ". " if control else "")
        + "Counts exclude missing outcomes from the numerator. The membrane, receptor and ligand show hypothetical arrangements. Occupancy was not inferred from the response."
        + guide
        + " Model agreement alone does not identify a mechanism."
    )
    return (
        p,
        caption,
        f"{title}. Predicted values are given in order for {models[0]} and {models[1]}. {summary} The receptor sketches are hypothetical.",
    )
