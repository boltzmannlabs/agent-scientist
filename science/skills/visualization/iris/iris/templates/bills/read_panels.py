"""Read the Palmer schematic, symbol keys and correlations from their printed geometry."""

import math

import pymupdf as pdf


def signed(value):
    return f"{value:+.2f}".replace("-", "−")


# A specification independent of the figure generator. A revised design must be
# reviewed against its own specifications. The first tuple item is the source key.
KEY = {
    "Pooled": (None, "1f1f1f", "llll"),
    "Adélie": ("Adelie", "041840", "cccccccc"),
    "Chinstrap": ("Chinstrap", "993052", "lll"),
    "Gentoo": ("Gentoo", "bd820e", "re"),
}
SEASONS = {"All seasons": None, "2007–08": "PAL0708", "2008–09": "PAL0809", "2009–10": "PAL0910"}


def center(rect):
    return (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2


def matches(mark, group, render):
    _, color, shape = KEY[group]
    actual = "".join(f"{round(255 * n):02x}" for n in mark.get("fill", ()))
    return (
        actual == color
        and "".join(i[0] for i in mark["items"]) == shape
        and render.visible(pdf.Rect(mark["rect"]), f"#{color}")
    )


def exactly_one(items, what):
    if len(items) != 1:
        raise ValueError(f"Cannot locate {what} uniquely in this layout. Found {len(items)}.")
    return items[0]


def check_landmarks(draw, issues):
    # In this specific schematic, both mandibles are three-segment cubic paths.
    bill = [d for d in draw if d["type"] == "fs" and [it[0] for it in d["items"]] == ["c"] * 3]
    guides = [d for d in draw if d["type"] == "s" and [it[0] for it in d["items"]] == ["l"] * 3]
    if len(bill) != 2 or len(guides) != 2:
        raise ValueError("Cannot identify both mandibles and both measurement brackets.")
    upper, lower = sorted(bill, key=lambda d: d["rect"][1])
    length, depth = sorted(guides, key=lambda d: d["rect"][1])
    base, tip = (seg[-1] for seg in upper["items"][:2])
    lower_tip, bottom = (seg[-1] for seg in lower["items"][:2])
    if math.dist(tip, lower_tip) > 0.05:
        issues.append("The two mandibular tips do not meet.")
    for label, expected, actual in [
        ("length", (base[0], tip[0]), length["rect"][0::2]),
        ("depth", (base[1], bottom[1]), depth["rect"][1::2]),
    ]:
        if max(abs(a - b) for a, b in zip(expected, actual, strict=True)) > 0.05:
            issues.append(f"Bill {label} bracket misses a drawn landmark.")


def check_keys_and_estimates(draw, labels, estimates, issues, compact, render):
    # Match symbols to text by proximity. Estimate values use the printed
    # −1, 0, +1 ticks and the measured centers of the corresponding marks.
    marks = [
        d
        for d in draw
        if d["type"] == "fs"
        and abs(d["width"] - 0.55) < 0.01
        and 4 < pdf.Rect(d["rect"]).width < 9
        and d.get("fill_opacity") == 1
    ]
    row_y = {}
    for group in KEY:
        boxes = [b for t, b in labels if t == group]
        if len(boxes) != (1 if group == "Pooled" else 2):
            raise ValueError(f"Unrecognized number of keys for {group}.")
        for box in boxes:
            y = center(box)[1]
            adjacent = [
                m
                for m in marks
                if 0 < box[0] - center(m["rect"])[0] < 12 and abs(center(m["rect"])[1] - y) < 1
            ]
            if len(adjacent) != 1 or not matches(adjacent[0], group, render):
                issues.append(f"Check color and shape next to {group} at y = {y:.1f} pt.")
        row_y[group] = max(center(box)[1] for box in boxes)
    ticks = []
    for text, box in labels:
        if text not in {"−1", "0", "1"}:
            continue
        label_x, label_y = center(box)
        # Use the actual tick strokes to avoid typographic centering error when
        # the value is close to a rounding boundary.
        near = [
            d["rect"][0]
            for d in draw
            if d["type"] == "s"
            and abs(d["rect"][0] - d["rect"][2]) < 0.01
            and abs(d["rect"][0] - label_x) < 0.5
            and 0 < label_y - d["rect"][3] < 10
            and 2 < d["rect"][3] - d["rect"][1] < 5
        ]
        ticks.append((exactly_one(near, "printed correlation tick"), text))
    ticks.sort()
    if len(ticks) != 12:
        raise ValueError("Cannot recover all four correlation scales.")
    for start in range(0, len(ticks), 3):
        (lo, left_label), (zero, mid_label), (hi, right_label) = ticks[start : start + 3]
        if (left_label, mid_label, right_label) != ("−1", "0", "1") or abs(
            (lo + hi) / 2 - zero
        ) > 0.05:
            raise ValueError("Read the polarity and spacing of the correlation scale.")
        title = exactly_one(
            [t for t, b in labels if t in SEASONS and abs(center(b)[0] - zero) < 1],
            "season heading",
        )
        for group, y in row_y.items():
            expected, n = estimates[group, title]
            nearby = [
                m
                for m in marks
                if lo <= center(m["rect"])[0] <= hi and abs(center(m["rect"])[1] - y) < 1
            ]
            if compact:
                numeric = [
                    t
                    for t, b in labels
                    if abs(center(b)[0] - zero) < 1 and 6 < center(b)[1] - y < 12
                ]
                expected_text = [f"{signed(expected)} ({n})"]
            else:
                numeric = [
                    t
                    for t, b in labels
                    if hi < center(b)[0] < hi + 50 and abs(center(b)[1] - y) < 1
                ]
                expected_text = [str(n), signed(expected)]
            if numeric != expected_text:
                issues.append(
                    f"Check the heading and numbers for {title}, {group}. Expected {n} and {signed(expected)}."
                )
            if len(nearby) != 1 or not matches(nearby[0], group, render):
                issues.append(f"Check the summary symbol for {title}, {group}.")
                continue
            x, cy = center(nearby[0]["rect"])
            measured = 2 * (x - zero) / (hi - lo)
            stems = [
                d
                for d in draw
                if d["type"] == "s"
                and abs(d["rect"][1] - cy) < 0.05
                and abs(d["rect"][3] - cy) < 0.05
                and abs(d["rect"][0] - min(x, zero)) < 0.05
                and abs(d["rect"][2] - max(x, zero)) < 0.05
            ]
            if len(stems) != 1:
                issues.append(f"Check the connection between zero and the {title}, {group} marker.")
            if abs(measured - expected) > 0.001:
                issues.append(
                    f"Check the stem and marker for {title}, {group}. Read {signed(measured)}, expected {signed(expected)}."
                )
