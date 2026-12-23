"""Original Iris drawing. All coordinates are schematic, including the veins and folds."""

from art import Frame, component
from canvas import palette, shade, tint

VIOLET, GREEN = palette("muted_nine")[:2]
GOLD = palette()[2]


class Brush(Frame):
    """Local pen coordinates. Each initial (x, y) is followed by cubic control triples."""

    def stroke(self, *xy, fill="none", ink=VIOLET, width=0.48):
        return self.path(zip(xy[::2], xy[1::2], strict=True), fill, ink, width)


# Keep successive Bézier segments together on the same line.
# fmt: off
@component
def stalk_and_spathes(p, x, y, w):
    b = Brush(p,x,y,w)
    dark, mid, light = shade(GREEN,0.74),tint(GREEN,0.66),tint(GREEN,0.23)
    # Stalk, then a narrow ovary below the floral tube.
    b.stroke(42,156, 45,122, 50,111, 49,78, 48,70, 45,66, 48,56,
             50,55, 51,55, 53,56, 55,67, 52,72, 52,78,
             53,112, 49,131, 47,156, fill=light,ink=dark)
    b.stroke(47,156, 50,121, 53,106, 52,78, 50,80, 51,87, 50,98,
             49,119, 46,136, 45,156,fill=mid,ink="none")
    b.stroke(48,60, 49,66, 50,71, 50,77,ink=dark,width=0.35)
    # The two bracts clasp the base. One leans back and the other crosses the stem.
    b.stroke(46,116, 45,104, 48,87, 71,79, 62,88, 64,95, 55,106,
             51,110, 49,113, 46,116,fill=mid,ink=dark)
    b.stroke(48,112, 51,98, 60,90, 71,79, 62,87, 64,94, 55,104,
             51,109, 49,111, 48,112,fill=light,ink="none")
    b.stroke(49,110, 55,98, 61,94, 68,82,ink=dark,width=0.32)
    b.stroke(50,123, 45,115, 40,109, 39,97, 35,92, 31,89, 26,87,
             47,88, 55,104, 50,123,fill=tint(GREEN,0.36),ink=dark)
    b.stroke(49,118, 43,101, 42,91, 26,87, 39,96, 33,102, 49,118,
             fill=mid,ink="none")
    b.stroke(50,121, 46,104, 44,93, 27,87,ink=dark,width=0.45)
    b.stroke(49,110, 48,98, 43,95, 40,92,ink=GREEN,width=0.32)
    # A blade continues out of the bottom of this detail.
    b.stroke(57,156, 59,137, 75,110, 88,92, 77,117, 75,132, 68,156,
             fill=tint(GREEN,0.28),ink=dark)
    b.stroke(58,156, 64,131, 75,113, 88,92, 76,114, 69,134, 63,156,
             fill=mid,ink="none")
    b.stroke(63,156, 68,136, 74,120, 83,103,ink=dark,width=0.35)
    b.stroke(66,156, 71,137, 75,124, 78,119,ink=GREEN,width=0.32)
    return {"tube":b.pt(50,57)}


@component
def standard(p, x, y, w, angle=0, mirror=False, folded=False):
    b = Brush(p,x,y,w,angle,mirror)
    b.stroke(0,0, -2,-15, -9,-24, -9,-36,
             -9,-40, -7,-43, -6,-47, -5,-50, -2,-54, 1,-53,
             3,-56, 8,-52, 8,-47, 14,-33, 4,-20, 2,0,
             1,0, 1,0, 0,0,fill=tint(VIOLET,0.29 if folded else 0.17))
    b.stroke(0,0, -2,-17, -11,-34, -6,-47, -4,-41, -2,-24, 1,-14,
             1,-9, 1,-4, 0,0,fill=tint(VIOLET,0.47),ink="none")
    b.stroke(1,-4, 1,-20, 7,-43, 1,-53, 9,-46, 6,-34, 3,-21,
             2,-13, 2,-8, 1,-4,fill=tint(VIOLET,0.08),ink="none")
    b.stroke(1,-4, 0,-24, 6,-37, 1,-53,ink=tint(VIOLET,0.68),width=0.42)
    for i in range(3):
        b.stroke(1,-11, 1-i,-19, -2-i*2,-36, -1-i*2,-48+i,
                 ink=tint(VIOLET,0.6),width=0.26)
    b.stroke(3,-21, 6,-33, 9,-41, 6,-47,ink=tint(VIOLET,0.54),width=0.3)
    return {"margin":b.pt(-9,-36),"tip":b.pt(1,-53)}


@component
def lateral_fall(p,x,y,w,angle=0,mirror=False):
    b = Brush(p,x,y,w,angle,mirror)
    b.stroke(0,0, 8,-8, 15,-15, 29,-13, 41,-12, 48,-3, 49,6,
             49,9, 47,13, 45,12, 42,16, 38,16, 36,14,
             33,15, 31,13, 30,10, 26,-2, 19,-6, 2,2,
             1,2, 1,1, 0,0, fill=tint(VIOLET,0.39))
    b.stroke(19,-7, 32,-11, 34,5, 44,12, 41,15, 37,16, 36,14,
             32,14, 31,13, 30,10, 28,2, 24,-4, 19,-7,
             fill=tint(VIOLET,0.59),ink="none")
    b.stroke(3,0, 12,-9, 27,-15, 38,-6, 25,-8, 25,-1, 17,-2,
             11,-2, 6,0, 3,0,fill="white",ink="none")
    b.stroke(5,-1, 11,-5, 20,-10, 28,-8, 23,-7, 22,-4, 18,-4,
             14,-4, 12,-3, 5,-1,fill=tint(GOLD,0.84),ink=shade(GOLD,0.76),width=0.32)
    for vein in [
        (14,-8, 28,-17, 42,-10, 48,5),
        (20,-9, 32,-14, 42,-3, 45,10),
        (25,-8, 35,-8, 35,4, 43,12),
        (23,-6, 33,-7, 31,5, 39,13),
        (18,-3, 28,-5, 29,6, 33,11),
        (30,-10, 38,-8, 43,0, 43,4),
        (33,-6, 36,-5, 38,1, 40,3),
        (32,3, 33,7, 35,11, 36,13),
    ]:
        b.stroke(*vein,ink=tint(VIOLET,0.87),width=0.31)
    return {"edge":b.pt(38,15)}


@component
def front_fall(p,x,y,w):
    b=Brush(p,x,y,w)
    b.stroke(0,1, -3,-4, -9,-1, -9,6, -11,11, -17,16, -15,24,
             -16,29, -11,35, -8,34, -7,38, 0,39, 3,37,
             7,39, 13,35, 12,32, 19,30, 17,18, 12,13,
             8,8, 10,0, 5,-1, 4,-2, 1,-1, 0,1,fill=tint(VIOLET,0.42))
    b.stroke(-9,5, -8,21, -16,23, -8,34, -12,34, -16,29, -15,24,
             -17,16, -11,11, -9,5,fill=tint(VIOLET,0.62),ink="none")
    b.stroke(7,2, 10,9, 9,11, 14,17, 17,24, 16,30, 12,32,
             15,17, 6,17, 7,2,fill=tint(VIOLET,0.26),ink="none")
    b.stroke(-7,4, -5,-2, 4,-2, 7,3, 7,13, 12,17, 10,23,
             5,17, 2,24, 1,29, -1,26, -2,19, -5,21,
             -7,22, -10,22, -11,26, -10,16, -6,16, -7,4,
             fill=tint(VIOLET,0.06),ink="none")
    b.stroke(-5,4, -1,-1, 4,1, 5,5, 6,11, 4,15, 2,16,
             1,19, -2,20, -3,16, -5,14, -6,7, -5,4,
             fill=tint(GOLD,0.94),ink=shade(GOLD,0.74),width=0.38)
    b.stroke(-3,5, -4,11, -2,13, 0,15, 2,13, 3,8, 3,5,
             fill=tint(GOLD,0.38),ink="none")
    for sign in (-1,1):
        for vein in [
          (6,4, 6,14, 15,17, 14,26),
          (6,7, 6,18, 13,23, 9,32),
          (5,11, 6,20, 9,22, 7,35),
          (4,14, 3,22, 7,27, 4,36),
          (1,19, 1,27, 4,32, 2,36),
          (7,17, 7,20, 11,22, 12,28),
          (4,20, 5,24, 3,28, 4,29),
          (8,24, 10,26, 10,29, 10,30),
          (11,16, 12,20, 14,20, 15,23),
          (6,28, 7,30, 6,31, 6,33),
        ]:
            b.stroke(*(n*sign if j%2==0 else n for j,n in enumerate(vein)),
                     ink=tint(VIOLET,0.82),width=0.32)
    return {"margin":b.pt(-15,24)}


@component
def style_branches(p,x,y,w):
    b=Brush(p,x,y,w)
    for side in (-1,1):
        arm=Brush(p,x,y,w,mirror=side<0)
        arm.stroke(0,1, 4,-8, 10,-16, 17,-14, 16,-17, 22,-17, 22,-19,
                   23,-17, 22,-15, 21,-13, 24,-14, 25,-13, 27,-14,
                   27,-10, 22,-8, 19,-10, 11,-11, 6,-1, 1,2,
                   0,2, 0,2, 0,1,fill=tint(VIOLET,0.2))
        arm.stroke(3,-2, 10,-12, 16,-12, 20,-12,ink=tint(VIOLET,0.74),width=0.38)
    b.stroke(-5,3, -9,0, -7,-6, -9,-9, -6,-10, -2,-8, 0,-5,
             2,-9, 6,-10, 9,-10, 6,-6, 9,-2, 5,3,
             4,6, -3,6, -5,3,fill=tint(VIOLET,0.14))
    b.stroke(-5,3, -4,1, 3,1, 5,3, 3,1, 1,-1, 0,-5,ink=VIOLET,width=0.36)
    return {"crest":b.pt(0,-5)}


# fmt: on


@component
def iris(p, x, y, w):
    """Return label anchors in page mm. Only the layout sets this drawing's size."""
    f = Brush(p, x, y, w)
    stalk_and_spathes(p, x, y, w)
    standard(p, *f.pt(51, 55), w * 0.98, angle=-3, folded=True)
    left = standard(p, *f.pt(50, 54), w * 0.92, angle=-30)
    standard(p, *f.pt(51, 55), w * 0.87, angle=33, mirror=True)
    lateral_fall(p, *f.pt(51, 54), w, angle=-6, mirror=True)
    lateral_fall(p, *f.pt(50, 54), w, angle=-2)
    front = front_fall(p, *f.pt(50, 51), w)
    style_branches(p, *f.pt(50, 51), w)
    return {"petal": left["margin"], "sepal": front["margin"]}
