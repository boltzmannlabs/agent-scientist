"""Original schematic of an Adélie head, in local coordinates increasing downward.

Landmarks follow the measurements described by the palmerpenguins authors.
No individual contour, natural colour, or physical scale is inferred.
"""

from matplotlib.colors import to_rgb
from matplotlib.patches import Circle, PathPatch
from matplotlib.path import Path


def penguin(ax, blue, size):
    ax.set_gid("bill-landmarks")
    ax.set(xlim=(0, 100), ylim=(76, 0), aspect="equal")
    ax.axis("off")
    ink = "#202020"

    def tint(fraction):
        return tuple(1 - (1 - c) * fraction for c in to_rgb(blue))

    def curve(coords, fill="none", edge=ink, width=0.6):
        xy = list(zip(coords[::2], coords[1::2], strict=True))
        path = Path(xy, [Path.MOVETO] + [Path.CURVE4] * (len(xy) - 1))
        ax.add_patch(PathPatch(path, fc=fill, ec=edge, lw=width, capstyle="round", joinstyle="round"))

    def line(name, xs, ys):
        ax.plot(xs, ys, c=ink, lw=0.55, solid_capstyle="butt", gid=name)

    # The nape, rounded crown, jaw and chest share a single outside contour.
    # fmt: off
    curve([3,71, 10,60,7,46,13,34, 19,21,34,17,45,22,
           52,25,51,31,60,34, 63,37,63,42,61,45,
           56,49,46,49,46,57, 45,64,53,65,58,71,
           42,71,23,71,3,71], tint(.05))
    curve([3,71, 10,60,7,46,13,34, 19,21,34,17,45,22,
           52,25,51,31,60,34, 63,37,63,42,61,45,
           56,49,46,49,46,57, 45,60,46,60,47,62,
           44,61,44,59,42,61, 41,59,39,59,38,61,
           36,60,35,61,34,63, 31,63,28,66,26,71,
           19,71,10,71,3,71], tint(1))
    # Separate the crown and cheek with subtle changes of feather direction.
    curve([9,62, 13,49,11,34,24,27, 29,24,38,21,45,24,
           39,23,30,27,25,31, 15,40,16,53,9,62], tint(.82), "none")
    curve([16,69, 20,59,19,55,25,48, 31,42,35,44,44,41,
           37,48,28,45,23,58, 21,63,20,66,16,69], tint(.87), "none")
    for x,y in [(17,41),(19,37),(22,34),(15,47),(20,42),(22,39)]:
        curve([x,y, x+.8,y-2,x+2,y-4,x+4,y-5], edge=tint(.55), width=.5)

    # White eye ring, iris, pupil and highlight.
    for center, radius, color in [((38.7,35.9),4.35,"white"),((38.7,35.9),3.24,ink),
                                  ((39,35.9),2.5,tint(.55)),((39.4,35.9),1.88,ink),
                                  ((40,35.1),.57,"white")]:
        ax.add_patch(Circle(center, radius, fc=color, ec="none"))

    # Exposed bill projects from the dark facial feathers. The cutting edges
    # of both mandibles meet at the same tip.
    base, tip, top, bottom = 53, 78, 32.7, 44.8
    curve([48,39.2, 51,38,52,34,base,top, 61,32.8,76,35,tip,39.7,
           70,38,63,38,48,39.2], ink)
    curve([48,39.2, 57,38,69,37.6,tip,39.7, 75,42.2,68,bottom,60,bottom,
           55,44,51,41,48,39.2], ink)
    curve([52,38.3, 53,36,54,34.4,55,34, 64,34.4,72,36,75,37.8,
           67,36,58,37,52,38.3], tint(.58), "none")
    curve([53,40.1, 59,39.2,68,39.6,74,40.3, 65,41,64,43.6,59,43.1,
           57,42.8,55,41.7,53,40.1], tint(.65), "none")
    curve([49,39.3, 57,37.9,69,38.2,77,39.8], edge="white", width=.5)
    curve([56,35.6, 57.3,35,59,35,61.1,35.4], edge=ink, width=.6)
    # fmt: on

    line("length-bracket", [base, base, tip, tip], [top - 2, 24, 24, 37])
    line("depth-bracket", [62, 83, 83, 64], [top, top, bottom, bottom])
    ax.text((base + tip) / 2, 19.5, "Bill length", ha="center", va="center", fontsize=size)
    ax.text(91.5, (top + bottom) / 2, "Bill\ndepth", ha="center", va="center", fontsize=size)
    ax.text(77, 62, "Adélie penguin\n(schematic)", ha="center", va="center", fontsize=size)
