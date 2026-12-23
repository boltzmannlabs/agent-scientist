"""Rooted topology and tip-aligned binary characters plus a measured trait."""

from collections import defaultdict

from canvas import INK, MID, Canvas, finite, label, num, require, scale, unique

FIELDS = ("node", "parent", "value", "features")
OPTIONS = ("features", "measure", "label", "unit", "order")


def topology(rows, order):
    unique(rows, "node")
    nodes = {r["node"]: r for r in rows}
    children = defaultdict(list)
    for r in rows:
        parent = r["parent"]
        require(not parent or parent in nodes, f"Missing parent node {parent!r}.")
        children[parent].append(r["node"])
    require(len(children[""]) == 1, "Supply one root with an empty parent.")
    root = children[""][0]
    if order:
        require(
            isinstance(order, list)
            and len(set(order)) == len(order)
            and set(order) == set(nodes) - set(children),
            "List every tip once in order.",
        )
    ranks = {name: i for i, name in enumerate(order)}
    depths = {}
    post = []
    tips = []

    def descend(key, d):
        require(key not in depths and d < 250, "Check cycles or depth in tree.")
        depths[key] = d
        if key not in children:
            tips.append(key)
            return ranks.get(key, 0)
        require(
            len(children[key]) >= 2, f"Collapse unary node {key} or include its missing children."
        )
        rank = {c: descend(c, d + 1) for c in children[key]}
        children[key].sort(key=lambda k: (rank[k], k))
        post.append(key)
        return min(rank.values())

    descend(root, 0)
    require(
        len(depths) == len(nodes) and len(tips) > 1,
        "Tree must be connected with at least two tips. Check for cycles.",
    )

    def visit(key):
        if key not in children:
            return [key]
        return [v for c in children[key] for v in visit(c)]

    tips = visit(root)
    require(not order or tips == order, "Requested order interleaves separate subtrees.")
    return nodes, children, depths, post, tips


def render(s, rows, opt, assets):
    nodes, children, depths, post, tips = topology(rows, opt.get("order", []))
    for u in post:
        require(
            not nodes[u]["features"] and not nodes[u]["value"],
            f"{u} is internal. Specify measurements on tips only.",
        )
    labels = opt.get("features") or [f"F{j + 1}" for j in range(len(nodes[tips[0]]["features"]))]
    require(
        isinstance(labels, list)
        and all(label(t) for t in labels)
        and len(labels) == len(set(labels)) > 0,
        "Provide distinct feature headings.",
    )
    values = {}
    for u in tips:
        f = nodes[u]["features"]
        require(
            len(f) == len(labels) and set(f) <= {"0", "1", "?"},
            f"Use one 0, 1 or ? per feature on {u}.",
        )
        v = nodes[u]["value"]
        if v not in ("", "NA"):
            values[u] = finite(v, u)
    title, limits = s.measure(
        opt.get("measure", "trait"),
        opt.get("label", "Trait"),
        opt.get("unit", "units"),
        values.values(),
    )
    width = s.width
    compact = s.compact
    a = s.role("first")[0]
    b = s.role("second")[0]
    s.identity("binary character", a, "square")
    s.identity("tip measurement", b, "circle")
    depth = max(depths.values())
    tree = max(15 if compact else 28, depth * 2.6)
    require(len({s.term(n) for n in tips}) == len(tips), "Give every tip a distinct display name.")
    names = max(s.extent(s.term(n)) for n in tips) + 3
    pitch = max(4.8 if compact else 7.5, max(s.extent(l, s.small, True) for l in labels) + 1.4)
    matrix = tree + names + 4.5
    left = matrix + pitch * len(labels) + 4
    end = width - 3
    require(
        end - left >= max(19, s.extent(title, s.body, True) - 1),
        "Shorten the tip and character labels, plot fewer tracks together, or use the full width.",
    )
    ypitch = 7.2 if compact else 8.1
    height = 12 + len(tips) * ypitch + 12
    p = Canvas(s, height)
    x = {k: 2 + (depths[k] / depth) * tree if k in children else 2 + tree for k in nodes}
    y = {k: 13 + j * ypitch for j, k in enumerate(tips)}
    p.text(2, 5, "Topology", bold=True, align="left")
    for j, name in enumerate(labels):
        p.text(matrix + (j + 0.5) * pitch, 5, name, s.small, bold=True)
    p.text((left + end) / 2, 5, title, bold=True)
    convert = scale(*limits, left, end)
    for i, tip in enumerate(tips):
        v = y[tip]
        if i % 2 == 0:
            p.box(tree + 2.7, v - ypitch / 2, end - tree - 1, ypitch, "#f4f6f7")
    for k in post:
        pos = [y[t] for t in children[k]]
        y[k] = (min(pos) + max(pos)) / 2
        p.rule(x[k], min(pos), x[k], max(pos), INK, 0.78, gid=f"fork-{len(y)}")
        for u in children[k]:
            p.rule(x[k], y[u], x[u], y[u], INK, 0.78)
    for i, tip in enumerate(tips):
        v = y[tip]
        p.text(x[tip] + 1.7, v, s.term(tip), align="left")
        for j, state in enumerate(nodes[tip]["features"]):
            axis = matrix + (j + 0.5) * pitch
            gid = p.record(tip, axis, v, state, "feature", feature=labels[j])
            if state == "?":
                p.text(axis, v, "?", bold=True, gid=gid)
            else:
                p.dot(axis, v, max(s.min_dot, 2.6), a, "square", state == "0", gid)
        if tip in values:
            q = convert(values[tip])
            p.rule(left, v, end, v, "#ccd3d6")
            p.dot(q, v, 2.45, b, gid=p.record(tip, q, v, values[tip], "trait"))
        else:
            p.text(
                (left + end) / 2,
                v,
                "NA",
                s.small,
                gid=p.record(tip, (left + end) / 2, v, None, "trait"),
            )
    p.axis(left, end, v + ypitch * 0.54, limits)
    for u, word in enumerate(("Present", "Absent", "Unknown")):
        z = 3 + u * (20 if compact else 26)
        if u < 2:
            p.dot(z, height - 4, 2.4, a, "square", u == 1)
        else:
            p.text(z, height - 4, "?", bold=True)
        p.text(z + 2.8, height - 4, word, s.small, "left")
    p.text(width - 2, height - 4, "Topology only", s.small, "right", c=MID)
    assets["tables"]["tip_order"] = [{"tip": t, **nodes[t]} for t in tips]
    nv = len(tips) - len(values)
    counts = [sum(nodes[t]["features"][j] == "1" for t in tips) for j in range(len(labels))]
    denom = [sum(nodes[t]["features"][j] != "?" for t in tips) for j in range(len(labels))]
    detail = ", ".join(
        f"{l} {n} of {d}" if d else f"{l} unobserved" for l, n, d in zip(labels, counts, denom)
    )
    return (
        p,
        (
            f"{title} and character states for {len(tips)} tips. Branches encode topology only. Filled squares indicate presence and outlined squares absence. Question marks indicate unknown states. Dots show measurements. NA indicates a missing measurement. Presence counts among scored tips are {detail}."
        ),
        (
            f"Rooted tree with {len(tips)} tips and {len(labels)} characters. {detail}. {title} spans {num(min(values.values()), 4)} to {num(max(values.values()), 4)} with {nv} missing."
        ),
    )
