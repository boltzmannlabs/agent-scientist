"""Original, unscaled surface keys. Draw in an equal-aspect, downward y system."""

import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.patches import Circle, Ellipse, PathPatch
from matplotlib.path import Path


def tint(ink, fraction):
    """Mix one palette color with paper. A tint never codes another variable."""
    return 1 - fraction * (1 - np.array(to_rgb(ink)))


def mushroom(ax, x, y, ink, surface):
    """A cap seen from below. The inset repeats the diagnostic surface at larger size."""
    if surface not in {"gills", "pores"}:
        raise ValueError("Expected gills or pores")
    gills = surface == "gills"

    def path(coords, fill=0, edge=1, weight=0.65, clip=None):
        # One move followed by triples of cubic control points.
        pts = np.reshape(coords, (-1, 2)) + (x, y)
        curve = Path(pts, [Path.MOVETO] + [Path.CURVE4] * (len(pts) - 1))
        ax.add_patch(
            PathPatch(
                curve,
                facecolor=tint(ink, fill) if fill else "none",
                edgecolor=tint(ink, edge),
                lw=weight,
                capstyle="round",
                clip_path=clip,
            )
        )

    def oval(u, v, w, h, fill, edge=0, weight=0.6, clip=None):
        ax.add_patch(
            Ellipse(
                (x + u, y + v),
                w,
                h,
                fc=tint(ink, fill),
                ec=tint(ink, edge),
                lw=weight if edge else 0,
                clip_path=clip,
            )
        )

    # fmt: off
    # The rim and the underside meet at both ends of the same major axis.
    if gills:
        path([5, 63, 5, 49, 32, 37, 51, 26, 71, 14, 77, 8, 91, 10,
              119, 12, 126, 35, 151, 45, 160, 50, 170, 55, 171, 63], .89)
        path([12, 55, 39, 36, 77, 29, 83, 15], edge=.42, weight=1.3)
        path([36, 45, 50, 39, 61, 38, 68, 31], edge=.43)
    else:
        path([5, 63, 6, 36, 20, 28, 32, 26, 52, 5, 99, 3, 126, 16,
              149, 16, 169, 35, 171, 63], .86)
        path([19, 41, 29, 29, 37, 33, 44, 25, 60, 14, 86, 13, 96, 17],
             edge=.42, weight=1.6)
        path([43, 31, 54, 21, 62, 22, 72, 20], edge=.38)

    oval(88, 63, 166, 55, .12, 1, .9)
    if gills:
        # Run lamellae from the stem to the margin, interleaving shorter ones.
        for i in range(96):
            t = 2*np.pi*i/96
            u, v = 81*np.cos(t), 26*np.sin(t)
            r = .55 if i % 2 else .11
            path([88+r*u, 63+r*v, 88+.62*u, 63+.62*v+2,
                  88+.83*u, 63+.83*v+1, 88+u, 63+v], edge=.76, weight=.45)
        path([73, 60, 84, 89, 62, 126, 58, 160, 56, 174, 76, 175, 80, 164,
              80, 147, 84, 99, 102, 66, 100, 59, 84, 56, 73, 60], .13)
        path([93, 69, 80, 97, 76, 150, 74, 164], edge=.45, weight=1.8)
        path([82, 71, 84, 94, 66, 130, 64, 152], edge=.71, weight=.55)
        path([83, 99, 80, 117, 75, 136, 73, 140], edge=.68)
    else:
        # Rows of openings foreshorten with the view of the underside.
        for j in range(-5, 6):
            for i in range(-13, 14):
                u, v = 6*i + 3*(j % 2), 4.3*j
                if (u/78)**2 + (v/24)**2 < 1:
                    oval(88+u, 63+v, 3.9, 2.5, .71)
        path([62, 63, 73, 87, 47, 121, 50, 150, 50, 174, 96, 175, 103, 155,
              115, 127, 97, 92, 112, 64, 109, 55, 70, 55, 62, 63], .14)
        path([101, 67, 87, 101, 113, 151, 84, 160], edge=.43, weight=3.2)
        path([69, 103, 63, 124, 55, 141, 62, 152], edge=.58)
        for i in range(5):
            u = 71 + i*7
            path([u, 69, u-4, 79+i*3, u+1, 81+i*3, u-6, 90+i*5], edge=.58, weight=.5)

    # fmt: on

    # The inset repeats the viewing direction of the marked surface.
    # Tangents connect the two circles without covering the feature.
    start, end = np.array([140.0, 69.0]), np.array([158.0, 145.0])
    radius, zoom = 8.5, 36
    delta = end - start
    d = np.linalg.norm(delta)
    normal = np.array([-delta[1], delta[0]]) / d
    slope = (radius - zoom) / d
    for side in (-1, 1):
        unit = slope * delta / d + side * np.sqrt(1 - slope**2) * normal
        a, b = start + radius * unit, end + zoom * unit
        ax.plot([x + a[0], x + b[0]], [y + a[1], y + b[1]], color="white", lw=1.8, zorder=1)
        ax.plot([x + a[0], x + b[0]], [y + a[1], y + b[1]], color=ink, lw=0.6, zorder=1)
    for color, lw in [("white", 2.3), (ink, 0.85)]:
        ax.add_patch(Circle((x + 140, y + 69), radius, fill=False, ec=color, lw=lw))
    lens = Circle((x + 158, y + 145), zoom, fc=tint(ink, 0.1), ec=ink, lw=0.95)
    ax.add_patch(lens)
    if gills:
        for i in range(-6, 7):
            path(
                [119, 140 + 5 * i, 144, 149 + 7 * i, 172, 145 + 9 * i, 198, 149 + 12 * i],
                edge=0.56,
                weight=2.3,
                clip=lens,
            )
            path(
                [119, 139 + 5 * i, 144, 148 + 7 * i, 172, 144 + 9 * i, 198, 148 + 12 * i],
                edge=1,
                weight=0.75,
                clip=lens,
            )
            path(
                [158, 150 + 8 * i, 170, 150 + 9 * i, 188, 153 + 11 * i, 198, 155 + 12 * i],
                edge=0.87,
                weight=0.75,
                clip=lens,
            )
    else:
        for j in range(-3, 4):
            for i in range(-4, 4):
                u = 158 + 12 * i + 6 * (j % 2)
                v = 145 + 10.4 * j
                oval(u, v, 10.6, 9.6, 0.49, clip=lens)
                oval(u + 0.3, v + 0.8, 9, 7.8, 0.97, clip=lens)
    ax.add_patch(Circle((x + 158, y + 145), zoom, fill=False, ec=ink, lw=0.95))
