"""Reusable physical layout for a series of cases and linked supporting panels.

Use with Canvas. The boxes are layout guides in millimetres, with no visible frames.
"""

from dataclasses import dataclass

from canvas import INK, MID, RULE, positive, require


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float

    def split(self, weights, gap, vertical=False):
        """Split by content weights after reserving a physical gutter."""
        weights = [positive(weight, "panel weight") for weight in weights]
        extent = self.h if vertical else self.w
        require(
            weights and gap >= 0 and extent > gap * (len(weights) - 1),
            "Check panel sizes and gaps.",
        )
        step = (extent - gap * (len(weights) - 1)) / sum(weights)
        cursor = self.y if vertical else self.x
        out = []
        for weight in weights:
            length = weight * step
            out.append(
                Box(self.x, cursor, self.w, length)
                if vertical
                else Box(cursor, self.y, length, self.h)
            )
            cursor += length + gap
        return out


def tag(p, x, y):
    """A panel letter without a redundant title. Y is the text center."""
    require(len(p.panels) < 26, "Split the figure before adding more panels.")
    letter = chr((65 if p.s.case == "upper" else 97) + len(p.panels))
    p.panels += letter
    p.text(x, y, letter, p.s.panel, "left", True, gid="panel-" + letter)
    return letter


def case_header(p, box, subject, count, cue=None, height=9):
    """Label a case with its unit. A cue receives a square in mm for the subject drawing."""
    require(0 < height < box.h, "Reserve space for the evidence under each header.")
    cy = box.y + height / 2
    letter = tag(p, box.x, cy)
    left = box.x + p.s.extent(letter, p.s.panel, True) + 2
    right = box.x + box.w
    if cue:
        cue(p, Box(left, box.y, height, height))
        left += height + 1.2
    room = right - left - p.s.extent(count, p.s.small) - 2
    p.text(left, cy, subject, align="left", bold=True, span=room)
    p.text(right, cy, count, p.s.small, "right")
    return Box(box.x, box.y + height, box.w, box.h - height)


def bracket(p, x, end, y, label):
    """Group a set of steps or cases without implying a causal arrow."""
    center = (x + end) / 2
    padding = 1.3 + p.s.extent(label, p.s.small) / 2
    require(center - padding > x + 0.8, "Shorten the bracket label or widen its span.")
    for outside, inside in ((x, center - padding), (end, center + padding)):
        p.line([(outside, y + 1.4), (outside, y), (inside, y)], MID, 0.46)
    p.text(center, y, label, p.s.small)


def expansion(p, source, target, y0, y1):
    """Connect the *actual boundaries* of a selected span to its detail."""
    require(
        source[0] < source[1] and target[0] < target[1] and y1 > y0, "Check detail orientation."
    )
    for a, b in zip(source, target, strict=True):
        p.rule(a, y0, b, y1, RULE, 0.45)


def label_centers(values, low, high, gap):
    """Fit endpoint labels in data order by least squares with a minimum separation.

    Subtracting the accumulated gap makes this a bounded isotonic regression.
    Merge adjacent groups when the earlier mean would be below the later one on the page.
    """
    n = len(values)
    limit = high - (n - 1) * gap
    require(limit >= low and gap > 0, "Label column too short. Split it or label fewer lines.")
    order = sorted(range(n), key=values.__getitem__)
    blocks = []
    for k, index in enumerate(order):
        blocks.append((values[index] - k * gap, 1))
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            b, nb = blocks.pop()
            a, na = blocks.pop()
            blocks.append(((a * na + b * nb) / (na + nb), na + nb))
    out = [0.0] * n
    k = 0
    for v, size in blocks:
        for _ in range(size):
            out[order[k]] = min(limit, max(low, v)) + k * gap
            k += 1
    return out


def end_labels(p, x, labels, low, high, right=True, reach=3.0):
    """Labels are (y, text) pairs. Leave room past the endpoints for the longest word."""
    direction = 1 if right else -1
    slots = label_centers([v for v, _ in labels], low, high, p.s.small * 25.4 / 72 + 0.65)
    for (y, label), ty in zip(labels, slots, strict=True):
        p.line([(x, y), (x + direction * reach * 0.7, ty), (x + direction * reach, ty)], MID, 0.38)
        p.text(
            x + direction * (reach + 0.55),
            ty,
            label,
            p.s.small,
            "left" if right else "right",
            c=INK,
        )
