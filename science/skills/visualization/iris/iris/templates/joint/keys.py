"""Iris context, dissected view and axis keys. These illustrations carry no scale."""

from art import Frame, component
from canvas import INK, MID, require, tint
from iris_art import GOLD, VIOLET, iris


@component
def blade(p, x, y, length, organ, *, vertical=False, dimension=None):
    """Preserve attachment, tip and transverse extremes as texture drops out."""
    require(organ in ("petal", "sepal"), "Use a named floral organ.")
    b = Frame(p, x, y, length, angle=-90 if vertical else 0)
    detail = dimension is None
    half = 20 if organ == "petal" else 24
    # Schematic unfolded outline. The two halves meet exactly at the distal tip.
    outline = [(0, 0), (18, -2), (45, -half), (72, -half)]
    if organ == "petal":
        outline += [
            (83, -20),
            (83, -17),
            (90, -17),
            (97, -17),
            (93, -9),
            (98, -8),
            (100, -6),
            (100, -3),
            (100, 0),
        ]
    else:
        outline += [(90, -24), (100, -14), (100, 0)]
    outline += [(u, -v) for u, v in reversed(outline[:-1])]
    b.path(outline, tint(VIOLET, 0.21 if organ == "petal" else 0.34), VIOLET, 0.55)
    b.path([(6, 0), (37, 1), (64, 0), (97, 0)], ec=VIOLET, lw=0.42)
    for side in (-1, 1):
        if detail:
            for i in (0.34, 0.60, 0.83):
                b.path(
                    [
                        (13, 0),
                        (34, side * i * 3),
                        (65, side * i * half),
                        (87, side * i * (half - 4)),
                    ],
                    ec=tint(VIOLET, 0.78),
                    lw=0.34,
                )
    if organ == "sepal":
        b.path(
            [(20, 0), (31, -6), (52, -7), (67, 0), (52, 7), (31, 6), (20, 0)],
            "white",
            VIOLET,
            0.4,
        )
        b.path(
            [(27, 0), (36, -3), (55, -3), (62, 0), (55, 3), (36, 3), (27, 0)],
            GOLD,
            "none",
        )
    anchors = {
        "base": b.pt(0, 0),
        "tip": b.pt(100, 0),
        "near": b.pt(72, -half),
        "far": b.pt(72, half),
    }
    if dimension:
        horizontal = dimension == "length"
        a, c = (
            (anchors["base"], anchors["tip"]) if horizontal else (anchors["near"], anchors["far"])
        )
        # Transform the same endpoints and offset the ruler beyond the silhouette.
        dx, dy = c[0] - a[0], c[1] - a[1]
        scale = (dx * dx + dy * dy) ** 0.5
        nx, ny = -dy / scale, dx / scale
        offset = (half * length / 100 + 0.8) if horizontal else -(0.28 * length + 0.8)
        ends = []
        for tx, ty in (a, c):
            u, v = tx + offset * nx, ty + offset * ny
            ends.append((u, v))
            p.rule(u - 0.52 * nx, v - 0.52 * ny, u + 0.52 * nx, v + 0.52 * ny, INK, 0.55)
        p.line(ends, INK, 0.6)
        anchors.update(start=ends[0], end=ends[1])
    return anchors


def anatomy(p):
    p.heading(2, 3.3, "Floral anatomy", 54)
    p.text(85, 3.3, "Schematic views", p.s.small, "right", c=MID)
    origin = iris(p, 56, 7, 19)
    for name, y in (("petal", 12), ("sepal", 26)):
        x0, y0 = origin[name]
        p.line([(41, y), (53, y), (x0, y0)], MID, 0.45)
        p.oval(x0, y0, 0.85, 0.85, INK, "white", 0.35)
        p.text(28, y, name.capitalize(), align="left")
        blade(p, 2, y, 23, name)
