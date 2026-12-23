"""Original vector illustrations. Coordinates are millimeters, origin at upper left.

Use the returned named landmarks for annotation. Distances inside schematics
are illustrative. Only functions with explicit data scales encode lengths.
"""

from functools import wraps
from math import cos, pi, radians, sin

from canvas import INK, require, scale, shade, tint


def component(draw):
    """Name each motif and its subassemblies without rasterizing them."""

    @wraps(draw)
    def build(p, *args, **kwargs):
        begin = p._order
        anchors = draw(p, *args, **kwargs)
        objects = sorted(
            (
                a
                for a in [*p.ax.patches, *p.ax.lines, *p.ax.texts]
                if begin < a.get_zorder() <= p._order
            ),
            key=lambda a: a.get_zorder(),
        )
        if objects:
            for obj in objects:
                if obj.get_gid() is None:
                    obj.set_gid(f"art-part-{obj.get_zorder()}")
            p.art.append(
                {
                    "svg_id": f"art-{draw.__name__}-{len(p.art) + 1}",
                    "component": draw.__name__,
                    "landmarks_mm": anchors,
                    "first": objects[0].get_gid(),
                    "last": objects[-1].get_gid(),
                }
            )
        return anchors

    return build


class Frame:
    """Transform an entire local drawing and its anchors together."""

    def __init__(self, p, x, y, w, angle=0, mirror=False):
        self.p = p
        self.x = x
        self.y = y
        self.s = w / 100
        self.angle = angle
        self.mirror = mirror

    def pt(self, u, v):
        a = radians(self.angle)
        u = (-u if self.mirror else u) * self.s
        v *= self.s
        return self.x + u * cos(a) - v * sin(a), self.y + u * sin(a) + v * cos(a)

    def path(self, coords, fc="none", ec=INK, lw=0.65, dash=False):
        return self.p.curve([self.pt(*xy) for xy in coords], fc, ec, lw, dash=dash)

    def oval(self, x, y, w, h, fc, ec="none", lw=0.55, turn=0):
        return self.p.oval(
            *self.pt(x, y),
            w * self.s,
            h * self.s,
            fc,
            ec,
            lw,
            angle=self.angle + (-turn if self.mirror else turn),
        )

    def line(self, xy, c=INK, lw=0.65):
        return self.p.line([self.pt(*q) for q in xy], c, lw)


@component
def mitochondrion(p, x, y, w, c, angle=0):
    f = Frame(p, x, y, w, angle)
    edge = shade(c)
    f.path(
        [
            (-48, 1),
            (-53, -15),
            (-31, -28),
            (-6, -19),
            (17, -11),
            (40, -26),
            (48, -6),
            (56, 16),
            (31, 25),
            (9, 19),
            (-15, 12),
            (-39, 28),
            (-48, 1),
        ],
        tint(c, 0.36),
        edge,
    )
    if w >= 7.75:
        # Folds attach to the inner membrane. They do not cross the outer contour.
        f.path(
            [
                (-43, 0),
                (-44, -10),
                (-28, -19),
                (-18, -16),
                (-20, -5),
                (-27, 2),
                (-22, 5),
                (-16, 7),
                (-14, -13),
                (-10, -14),
                (-1, -14),
                (6, -10),
                (10, -10),
                (4, -1),
                (-2, 3),
                (3, 6),
                (9, 7),
                (13, -10),
                (17, -11),
                (27, -13),
                (42, -15),
                (43, -3),
                (47, 5),
                (37, 14),
                (28, 15),
                (25, 7),
                (34, -1),
                (29, -4),
                (21, -9),
                (21, 13),
                (18, 14),
                (10, 15),
                (-1, 9),
                (-5, 10),
                (-10, 7),
                (-2, -2),
                (-7, -4),
                (-12, -5),
                (-16, 12),
                (-18, 12),
                (-30, 17),
                (-42, 11),
                (-43, 0),
            ],
            tint(c, 0.09),
            edge,
            0.55,
        )
    return {"center": f.pt(0, 0), "outer": f.pt(-48, 1), "fold": f.pt(3, 6) if w >= 7.75 else None}


@component
def cell(p, x, y, w, membrane, nucleus, organelle, angle=0, mirror=False):
    """Cell section, roughly w by 0.7 w. Omit internal texture at icon scale."""
    f = Frame(p, x, y, w, angle, mirror)
    contour = [
        (-48, 1),
        (-50, -18),
        (-27, -35),
        (-7, -32),
        (9, -30),
        (23, -36),
        (40, -19),
        (54, -6),
        (49, 14),
        (32, 23),
        (16, 31),
        (-1, 36),
        (-18, 30),
        (-37, 23),
        (-46, 19),
        (-48, 1),
    ]
    f.path(contour, tint(membrane, 0.17), shade(membrane), 0.85)
    if w >= 22:
        f.path(
            [(u * 0.948, v * 0.925) for u, v in contour],
            tint(membrane, 0.06),
            tint(membrane, 0.68),
            0.55,
        )
        for i in range(3):
            f.path(
                [
                    (-33 - i * 2, -6),
                    (-29 - i, -23 - i * 2),
                    (-8, -25 - 2 * i),
                    (1 + i * 2, -16 - 2 * i),
                ],
                ec=membrane,
                lw=0.73,
            )
        for i in range(3):
            f.path(
                [(10 + 2 * i, -9), (17 + 2 * i, -5), (15 + 2 * i, 3), (9 + 2 * i, 6)],
                ec=shade(organelle, 0.85),
                lw=1.0,
            )
        f.oval(23, -5, 4, 4, tint(organelle, 0.4), shade(organelle))
        f.oval(20, 8, 3, 3, organelle)
        f.oval(13, 11, 2, 2, organelle)
    f.oval(-11, 1, 34, 32, tint(nucleus, 0.28), shade(nucleus), 0.78)
    f.oval(-15, -1, 9.4, 9.4, nucleus)
    if w >= 20:
        f.oval(-11, 1, 29, 27, "none", tint(nucleus, 0.66))
        for j in range(5):
            a = 2 * pi * j / 5
            f.oval(-11 + 15.8 * cos(a), 1 + 14.8 * sin(a), 2.3, 2.3, shade(nucleus))
    for a, b, z, r in [(20, -19, 26, 7), (-19, 21, 22, 21), (33, 8, 23, -40)]:
        if w < 23 and r != 7:
            continue
        mitochondrion(p, *f.pt(a, b), z * f.s, organelle, angle + (-r if mirror else r))
    return {
        "nucleus": f.pt(-11, 1),
        "nucleolus": f.pt(-15, -1),
        "membrane": f.pt(-48, 1),
        "mitochondrion": f.pt(20, -19),
        "center": (x, y),
    }


@component
def bilayer(p, x, y, w, h, c):
    """Two leaflets centered on y. Head groups face outwards."""
    n = max(5, int(w / (h * 0.29)))
    dx = w / n
    for i in range(n):
        a = x + (i + 0.5) * dx
        for side in (-1, 1):
            for sign in (-1, 1):
                p.line(
                    [
                        (a + sign * dx * 0.12, y + side * h * 0.34),
                        (a + sign * dx * 0.12, y + side * h * 0.21),
                        (a + sign * dx * 0.21, y + side * h * 0.11),
                        (a + sign * dx * 0.14, y + side * h * 0.026),
                    ],
                    tint(c, 0.53),
                    0.55,
                )
            p.oval(
                a, y + side * h * 0.387, dx * 0.83, h * 0.216, tint(c, 0.26), shade(c, 0.85), 0.5
            )
    return {
        "outside": (x + w / 2, y - h / 2),
        "inside": (x + w / 2, y + h / 2),
        "midplane": (x + w / 2, y),
    }


@component
def ligand(p, x, y, w, c):
    f = Frame(p, x, y, w)
    f.path(
        [
            (-46, 6),
            (-60, -17),
            (-32, -36),
            (-10, -25),
            (0, -45),
            (41, -39),
            (37, -14),
            (63, -5),
            (44, 29),
            (22, 24),
            (9, 43),
            (-11, 39),
            (-19, 23),
            (-39, 32),
            (-49, 19),
            (-46, 6),
        ],
        tint(c, 0.66),
        shade(c),
    )
    if w > 6:
        f.path([(-34, 0), (-29, -19), (-14, -7), (-10, -18)], ec="white", lw=0.7)
    return {"center": (x, y), "contact": f.pt(-1, 34)}


@component
def receptor(p, x, y, w, state, membrane, protein, signal):
    """A hypothetical surface complex. Dashes indicate a proposal, never missing data."""
    require(state in ("empty", "free", "docked", "blocked", "proposal"), "Unknown receptor state.")
    f = Frame(p, x, y, w)
    anchors = bilayer(p, x - w * 0.49, y, w * 0.98, w * 0.18, membrane)
    edge = shade(protein)
    f.path(
        [
            (-6, 10),
            (-5, -3),
            (-7, -12),
            (-15, -14),
            (-32, -22),
            (-23, -39),
            (-13, -36),
            (-12, -27),
            (-7, -21),
            (0, -21),
            (8, -21),
            (12, -27),
            (13, -36),
            (27, -40),
            (28, -21),
            (16, -14),
            (7, -10),
            (6, 2),
            (6, 11),
            (18, 18),
            (12, 29),
            (3, 28),
            (-11, 33),
            (-19, 19),
            (-6, 10),
        ],
        tint(protein, 0.55),
        edge,
        0.79,
        dash=state == "proposal",
    )
    if w >= 21:
        for d in (-2, 2):
            f.path([(d, -12), (d + 4, -6), (d - 4, 2), (d, 11)], ec=shade(protein, 0.82), lw=0.7)
        f.path([(-17, -31), (-22, -24), (-14, -20), (-10, -18)], ec="white", lw=0.8)
        f.path([(-9, 20), (-7, 17), (-4, 15), (1, 17)], ec=edge, lw=0.6)
    if state == "blocked":
        f.line([(-16, -30), (16, -30)], INK, 2.2)
    if state != "empty":
        a, b = (0, -30) if state in ("docked", "proposal") else (-40, -35)
        anchors["ligand"] = ligand(p, *f.pt(a, b), w * 0.22, signal)["center"]
    anchors.update({"pocket": f.pt(0, -21), "tail": f.pt(2, 27), "protein": f.pt(0, 0)})
    return anchors


@component
def leaf(p, x, y, w, c, angle=0, mirror=False, slender=1):
    """Leaf blade and petiole. x,y is the attachment at one end of the petiole."""
    require(0.25 <= slender <= 1.25, "Choose a positive blade aspect between .25 and 1.25.")
    f = Frame(p, x, y, w, angle, mirror)

    def xy(u, v):
        return (u, v * slender)

    edge = shade(c)
    f.path([(0, 0), (10, 1), (16, 0), (26, -1)], ec=edge, lw=0.84)
    upper = [(18, 0), (28, -23), (48, -32), (75, -16), (86, -10), (89, -5), (100, -3)]
    lower = [(85, 1), (82, 13), (62, 18), (47, 22), (27, 18), (18, 0)]
    f.path([xy(*k) for k in upper + lower], tint(c, 0.26), edge, 0.67)
    f.path([xy(*k) for k in upper + [(85, -3), (42, -4), (18, 0)]], tint(c, 0.45), "none")
    f.path([(18, 0), xy(42, -4), xy(85, -3), xy(99, -3)], ec=edge, lw=0.65)

    def vein_base(t):
        b = 1 - t
        return (
            18 * b**3 + 3 * 42 * b * b * t + 3 * 85 * b * t * t + 99 * t**3,
            -12 * b * b * t - 9 * b * t * t - 3 * t**3,
        )

    def edge_height(points, target):
        # Evaluate the same two monotone cubics used by the silhouette.
        controls = points[:4] if target < points[3][0] else points[3:]

        def at(t, axis):
            a, b, c, d = (point[axis] for point in controls)
            return a * (1 - t) ** 3 + 3 * b * t * (1 - t) ** 2 + 3 * c * t * t * (1 - t) + d * t**3

        a, b = 0, 1
        for j in range(18):
            m = (a + b) / 2
            if at(m, 0) < target:
                a = m
            else:
                b = m
        return at((a + b) / 2, 1)

    if w >= 10:
        for t in (0.14, 0.305, 0.46, 0.62):
            u, v = vein_base(t)
            for contour in (upper, list(reversed([upper[-1]] + lower))):
                tip = u + 12
                height = v + 0.76 * (edge_height(contour, tip) - v)
                f.path(
                    [
                        xy(u, v),
                        xy(u + 4, v + (height - v) * 0.21),
                        xy(tip - 4, height + (v - height) * 0.18),
                        xy(tip, height),
                    ],
                    ec=edge,
                    lw=0.52,
                )
    return {
        "petiole": f.pt(0, 0),
        "base": f.pt(18, 0),
        "tip": f.pt(100, -3 * slender),
        "midrib": f.pt(*xy(*vein_base(0.39))),
    }


@component
def shoot(p, x, y, w, phase, c, mirror=False):
    """Schematic stages in a w × .78w region. The base is fixed across stages."""
    require(phase in ("bud", "opening", "expanded"), "Choose bud, opening or expanded.")
    f = Frame(p, x, y, w, 0, mirror)
    stem = shade(c)
    f.path([(0, 32), (-2, 24), (3, 5), (0, -6)], ec=stem, lw=1.1)
    for j in (-1, 1):
        f.path(
            [(0, 20), (5 * j, 17), (11 * j, 13), (18 * j, 19), (11 * j, 25), (4 * j, 26), (0, 20)],
            tint(c, 0.46),
            stem,
            0.53,
        )
    state = {"bud": (23, -76, 0.55), "opening": (31, -52, 0.8), "expanded": (43, -22, 1)}
    length, angle, aspect = state[phase]
    result = {}
    for i, s in enumerate((-1, 1)):
        ox, oy = f.pt(1, 5 + 6 * i)
        vals = leaf(
            p,
            ox,
            oy,
            length * f.s,
            c,
            angle if (s == 1) ^ mirror else -angle,
            mirror=(s < 0) ^ mirror,
            slender=aspect,
        )
        result["left" if i == 0 else "right"] = vals["tip"]
    if phase != "bud":
        f.path(
            [(0, 2), (-10, -9), (-7, -17), (0, -23), (4, -18), (9, -7), (0, 2)],
            tint(c, 0.6),
            stem,
            0.58,
        )
        f.line([(0, 1), (0, -17)], stem, 0.55)
    else:
        f.oval(0, -8, 7, 12, tint(c, 0.67), stem)
    result["base"] = f.pt(0, 32)
    return result


@component
def cap(p, x, y, w, c, surface="gills", view="under"):
    """A schematic section or an underside view of the same cap."""
    require(
        surface in ("gills", "pores") and view in ("under", "section"),
        "Choose gills or pores and under or section.",
    )
    f = Frame(p, x, y, w)
    edge = shade(c)
    if view == "section":
        f.path(
            [
                (-7, -9),
                (-8, 4),
                (-4, 11),
                (-11, 26),
                (-6, 31),
                (7, 30),
                (11, 27),
                (7, 15),
                (9, 3),
                (7, -9),
            ],
            tint(c, 0.13),
            edge,
        )
        f.path(
            [
                (-48, 1),
                (-42, -19),
                (-14, -29),
                (2, -27),
                (25, -27),
                (42, -17),
                (48, 1),
                (28, -4),
                (13, -12),
                (0, -10),
                (-18, -13),
                (-31, -1),
                (-48, 1),
            ],
            tint(c, 0.48),
            edge,
        )
        for s in (-1, 1):
            if surface == "gills":
                f.path(
                    [
                        (s * 8, -10),
                        (s * 19, -10),
                        (s * 34, -3),
                        (s * 46, 1),
                        (s * 30, 9),
                        (s * 14, 6),
                        (s * 8, 3),
                        (s * 8, -2),
                        (s * 8, -9),
                        (s * 8, -10),
                    ],
                    tint(c, 0.18),
                    edge,
                )
                for j in range(2):
                    f.path(
                        [
                            (s * 10, -7 + j * 4),
                            (s * 21, -6 + j * 5),
                            (s * 28, -2 + j * 5),
                            (s * 41, 1 + j * 1),
                        ],
                        ec=c,
                        lw=0.52,
                    )
            else:
                for u in range(10, 46, 4):
                    f.line(
                        [
                            (s * u, -10 + (u - 10) * 0.29),
                            (s * u, 4),
                            (s * (u + 2), 4),
                            (s * (u + 2), -9 + (u - 10) * 0.29),
                        ],
                        c,
                        0.52,
                    )
        return {"margin": f.pt(48, 1), "stipe": f.pt(0, 24), "apex": f.pt(2, -27)}
    f.oval(0, 0, 98, 64, tint(c, 0.6), edge, 0.77)
    f.oval(0, 0, 94, 59, tint(c, 0.12), edge)
    if surface == "gills":
        many = 36 if w >= 29 else 22
        for i in range(many):
            a = 2 * pi * i / many
            u, v = cos(a), sin(a)
            start = 9 if i % 2 else 23
            f.path(
                [
                    (start * u, 0.61 * start * v),
                    (25 * u - 3 * v, 15 * v + 2 * u),
                    (38 * u - 2 * v, 24 * v + u),
                    (46 * u, 28 * v),
                ],
                ec=c,
                lw=0.57,
            )
    else:
        gap = 6 if w >= 27 else 8
        for j in range(-6, 7):
            for i in range(-8, 9):
                u = (i + j % 2 / 2) * gap
                v = j * gap * 0.79
                if 0.055 < (u / 43) ** 2 + (v / 26) ** 2 < 1:
                    f.oval(u, v, 0.63 * gap, 0.48 * gap, "white", c, 0.5)
    f.oval(0, 0, 23, 15, tint(c, 0.5), edge)
    f.path(
        [
            (-10, -1),
            (-11, 5),
            (-8, 16),
            (-14, 24),
            (-10, 31),
            (3, 31),
            (7, 26),
            (13, 16),
            (10, 6),
            (10, 0),
            (6, -5),
            (-5, -5),
            (-10, -1),
        ],
        tint(c, 0.17),
        edge,
    )
    f.oval(-3, 25, 20, 8, tint(c, 0.33), edge)
    return {"margin": f.pt(49, 0), "surface": f.pt(26, -10), "stipe": f.pt(-3, 25)}


@component
def topology(p, x, y, w, pairs, c):
    """Unrooted four-tip tree. Pair membership is literal, lengths schematic."""
    require(
        len(pairs) == 2 and all(len(pair) == 2 for pair in pairs) and len(set("".join(pairs))) == 4,
        "Four distinct one-character tip labels required.",
    )
    r = w / 2
    result = {}
    for side, names in zip((-1, 1), pairs):
        for v, tip in zip((-1, 1), names):
            p.rule(x + side * 0.31 * r, y, x + side * 0.76 * r, y + v * 0.38 * r, INK, 0.88)
            result[tip] = (x + side * r, y + v * 0.38 * r)
            p.text(*result[tip], tip, p.s.body, bold=True)
    p.rule(x - 0.31 * r, y, x + 0.31 * r, y, c, 2.1)
    return result


@component
def feature(p, x0, x1, y, h, c, strand=".", arrow=False):
    """An interval already projected onto an axis. Preserve both endpoints."""
    require(x1 > x0 and strand in ("+", "-", "."), "Check feature interval and orientation.")
    if arrow and strand != ".":
        tip, base = (x1, x0) if strand == "+" else (x0, x1)
        bend = tip + min((x1 - x0) * 0.45, h * 0.65) * (1 if strand == "-" else -1)
        p.poly(
            [(base, y - h / 2), (bend, y - h / 2), (tip, y), (bend, y + h / 2), (base, y + h / 2)],
            tint(c, 0.46),
            shade(c),
        )
    else:
        p.box(x0, y - h / 2, x1 - x0, h, tint(c, 0.48), shade(c))
    return {
        "start": (x0, y),
        "end": (x1, y),
        "center": ((x0 + x1) / 2, y),
        "five_prime": (x1 if strand == "-" else x0, y) if strand != "." else None,
    }


@component
def domains(p, x, y, w, h, length, regions, colors):
    """A protein track on [0,length). Domain boundaries use one shared scale."""
    require(length > 0 and w > 0 and h > 0, "A positive scale is required.")
    convert = scale(0, length, x, x + w)
    p.rule(x, y, x + w, y, INK, 1.15)
    result = {}
    for name, a, b in regions:
        require(
            0 <= a < b <= length and name not in result, "Check domain endpoints or identifiers."
        )
        u, v = convert(a), convert(b)
        tone = colors[name]
        p.box(
            u, y - h / 2, v - u, h, tint(tone, 0.54), shade(tone), 0.62, min(h * 0.35, (v - u) / 3)
        )
        result[name] = {"start": (u, y), "end": (v, y), "middle": ((u + v) / 2, y)}
    return result


@component
def chromosome(p, x, y, w, c):
    """An iconic duplicated chromosome. Width controls scale in both axes."""
    f = Frame(p, x, y, w)
    for sign in (-1, 1):
        a = sign
        coords = [
            (0, -3),
            (4 * a, -15),
            (9 * a, -29),
            (28 * a, -40),
            (39 * a, -45),
            (45 * a, -31),
            (37 * a, -25),
            (24 * a, -18),
            (17 * a, -8),
            (13 * a, 0),
            (15 * a, 9),
            (29 * a, 19),
            (36 * a, 28),
            (44 * a, 38),
            (28 * a, 48),
            (21 * a, 38),
            (13 * a, 27),
            (5 * a, 16),
            (0, 5),
            (0, 3),
            (0, -1),
            (0, -3),
        ]
        f.path(coords, tint(c, 0.3 if a > 0 else 0.6), shade(c), 0.68)
        if w >= 14:
            for b in (-1, 1):
                f.line([(a * 15, b * 27), (a * 24, b * 17)], tint(c, 0.85), 1.05)
                f.line([(a * 19, b * 31), (a * 28, b * 21)], tint(c, 0.78), 0.72)
    f.oval(0, 0, 18, 12, tint(c, 0.9), shade(c))
    return {"centromere": (x, y), "end": f.pt(29, -40)}


@component
def dimension(p, start, end, offset, word, c=INK):
    """Draw parallel extensions and end ticks for an actual landmark pair."""
    from math import atan2, degrees, hypot

    a, b = start
    x, y = end
    length = hypot(x - a, y - b)
    require(
        length > 2.5 and abs(offset) > 2, "Separate the landmarks and leave room for the bracket."
    )
    u, v = (x - a) / length, (y - b) / length
    normal = (-v, u)

    def shift(anchor, dist):
        return tuple(z + dist * q for z, q in zip(anchor, normal, strict=True))

    s, t = shift(start, offset), shift(end, offset)
    sign = 1 if offset > 0 else -1
    for base, tip in ((start, s), (end, t)):
        p.line([shift(base, 0.45 * sign), shift(tip, -1.1 * sign)], c, 0.5, True)
        p.line([shift(tip, -1.1), shift(tip, 1.1)], c, 0.85)
    p.line([s, t], c, 0.7)
    center = shift(((s[0] + t[0]) / 2, (s[1] + t[1]) / 2), 3.1 * sign)
    rotation = (degrees(atan2(-v, u)) + 90) % 180 - 90
    p.text(*center, word, p.s.small, c=c, rotation=rotation, span=length + 3)
    return {"start": start, "end": end, "first_tick": s, "last_tick": t, "label": center}


@component
def leader(p, anchor, elbow, x, word, c=INK):
    """Place text outside a structure, with one bend and a horizontal landing."""
    require(
        anchor is not None and abs(elbow[0] - x) >= 2,
        "Choose a visible feature and a horizontal landing at least 2 mm long.",
    )
    end = (x, elbow[1])
    side = 1 if x > elbow[0] else -1
    p.line([anchor, elbow, end], c, 0.59)
    at = (end[0] + side * 1.1, end[1])
    p.text(*at, word, p.s.small, "left" if side > 0 else "right", c=c)
    return {"anchor": anchor, "elbow": elbow, "label": at}
