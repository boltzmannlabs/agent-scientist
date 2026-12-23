"""Render the component reference sheet. Each illustration returns its own landmarks."""

import art
from canvas import INK, MID, Canvas

FIELDS = ()
OPTIONS = ()


def render(s, rows, opt, assets):
    compact = s.compact
    slots = 1 if compact else 2
    width = (s.width - 4) / slots
    row = 26.2 if compact else 37.4
    p = Canvas(s, row * (6 // slots) + 8)
    a, b, g, green = [s.role(key)[0] for key in ("first", "second", "third", "plant")]
    titles = [
        "Cell section",
        "Surface complex",
        "Shoot development",
        "Cap anatomy",
        "From chromosome to protein",
        "Alternative trees",
    ]

    def caption(x, y, word):
        p.text(x, y, word, s.small, c=MID)

    for i, name in enumerate(titles):
        l = 2 + width * (i % slots)
        top = (i // slots) * row
        p.heading(l, top + 3.2, name, l + width - 2)
        y = top + row * 0.53
        z = top + row - 2.35
        coords = [l + f * width for f in (0.16, 0.49, 0.82)]
        w = min(width * 0.278, 18 if compact else 30)
        if i == 0:
            loc = art.cell(p, l + width * 0.295, y, w * 1.24, a, b, g)
            q = art.mitochondrion(p, l + width * 0.745, y, w * 1.06, g, -12)
            p.line(
                [
                    loc["mitochondrion"],
                    (l + width * 0.55, y - 0.4 * w),
                    (q["center"][0], y - 0.4 * w),
                    (q["center"][0], y - 0.18 * w),
                ],
                INK,
                0.55,
            )
            caption(l + width * 0.295, z, "Cell")
            caption(l + width * 0.745, z, "Mitochondrion")
        if i == 1:
            for x, state, word in zip(
                coords, ("free", "docked", "blocked"), ("Free", "Bound", "Blocked")
            ):
                art.receptor(p, x, y + 1, w, state, a, b, g)
                caption(x, z, word)
        if i == 2:
            for x, state in zip(coords, ("bud", "opening", "expanded")):
                art.shoot(p, x, y, w, state, green)
                caption(x, z, state.capitalize())
        if i == 3:
            for x, t, surface, word in zip(
                coords,
                ("under", "section", "under"),
                ("gills", "gills", "pores"),
                ("Gills", "Section", "Pores"),
            ):
                art.cap(p, x, y, w, a if surface == "gills" else b, surface, t)
                caption(x, z, word)
        if i == 4:
            art.chromosome(p, coords[0], y, 0.87 * w, a)
            center = coords[1]
            p.rule(center - 11.5, y, center + 11.5, y, INK, 0.65)
            for l0, l1 in ((-11.5, -8.5), (-5, -1), (4, 6), (8, 11.5)):
                art.feature(p, center + l0, center + l1, y, 4.1, a, "+", l1 == 11.5)
            art.domains(
                p,
                coords[2] - 11.5,
                y,
                23,
                4.8,
                250,
                [("head", 11, 75), ("core", 94, 181), ("tail", 201, 245)],
                {"head": a, "core": b, "tail": g},
            )
            for x, t in zip(coords, ("Chromosome", "Exons", "Domains")):
                caption(x, z, t)
        if i == 5:
            for x, pair, col in zip(coords, [("AB", "CD"), ("AC", "BD"), ("AD", "BC")], (a, b, g)):
                art.topology(p, x, y, min(18.5, width * 0.2), pair, col)
                caption(x, z, " | ".join(pair))
        if i // slots < (6 // slots - 1):
            p.rule(l, top + row, l + width - 3, top + row)
    p.text(
        2,
        p.h - 3,
        "Schematic views. Colors identify features within each panel.",
        s.small,
        "left",
        c=MID,
    )
    return (
        p,
        (
            "Six sets of biological illustrations. The three surface states and shoot stages are illustrative. "
            "The cap section corresponds to the gilled surface. The chromosome, exons and protein domains use different illustrative scales. Tree lengths are arbitrary."
        ),
        (
            "A cell with a mitochondrial detail, three receptor states, three shoots, two mushroom cap surfaces and a section, genome features and the three unrooted four-taxon splits."
        ),
    )
