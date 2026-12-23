"""Compare hand-marked views with a two-point similarity transform. No network calls."""

import argparse
import base64
import json
import struct
from html import escape
from pathlib import Path
from urllib.parse import urlsplit


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def points(view):
    width, height = view["size"]
    require(
        all(type(n) is int and n > 0 for n in (width, height)),
        "Use positive pixel dimensions.",
    )
    result = {}
    for name, pair in view["points"].items():
        x, y = pair
        require(
            name.strip()
            and all(type(n) in (int, float) for n in (x, y))
            and 0 <= x < width
            and 0 <= y < height,
            f"Check coordinates for {name}.",
        )
        result[name] = complex(x, y)
    return result


def compare(reference, drawing, anchors):
    """Complex division removes translation, uniform scale and in-plane rotation only."""
    a, b = anchors
    require(
        set(reference) == set(drawing), "Use the same visible landmarks in both views."
    )
    require(
        {a, b} <= reference.keys() and a != b and len(reference) >= 3,
        "Choose two distinct anchors and at least one other visible landmark.",
    )
    ref = reference[b] - reference[a]
    span = drawing[b] - drawing[a]
    require(abs(ref) > 0 and abs(span) > 0, "The anchors coincide.")
    results = {}
    for name, z in drawing.items():
        if name in anchors:
            continue
        projected = drawing[a] + (reference[name] - reference[a]) * span / ref
        results[name] = (projected, 100 * abs(projected - z) / abs(span))
    return results


def citation(item):
    require(item["credit"].strip(), "Identify the source and view.")
    url = item.get("url")
    if not url:
        return escape(item["credit"])
    parsed = urlsplit(url)
    require(
        parsed.scheme in ("http", "https") and parsed.hostname,
        "Supply a credited source with a web link.",
    )
    return f'<a href="{escape(url)}">{escape(item["credit"])}</a>'


def panel(view, reference, anchors, root):
    path = (root / view["image"]).resolve()
    require(
        path.is_relative_to(root.resolve()) and path.suffix.lower() == ".png",
        "Provide a local PNG proof inside the review directory.",
    )
    png = path.read_bytes()
    require(
        png[:8] == b"\x89PNG\r\n\x1a\n"
        and png[12:16] == b"IHDR"
        and list(struct.unpack(">II", png[16:24])) == view["size"],
        "Check the saved PNG and pixel dimensions.",
    )
    actual = points(view)
    result = compare(reference, actual, anchors)
    w, h = view["size"]
    svg = [
        f'<svg role="img" aria-label="{escape(view["name"])}" viewBox="0 0 {w} {h}">',
        '<image width="100%" height="100%" href="data:image/png;base64,'
        + base64.b64encode(png).decode("ascii")
        + '"/>',
    ]
    r = max(w, h) * 0.009

    def dot(z, color):
        return f'<circle cx="{z.real:g}" cy="{z.imag:g}" r="{r:g}" stroke="{color}" fill="none"/>'

    svg.append('<g class="anchors">')
    svg.extend(dot(actual[k], "#445465") for k in anchors)
    svg.append("</g>")
    items = []
    for name, (expected, distance) in result.items():
        draw = actual[name]
        svg.append(f'<g class="marker"><title>{escape(name)}</title>')
        svg.append(
            f'<line x1="{draw.real}" y1="{draw.imag}" x2="{expected.real}" y2="{expected.imag}" stroke="#974120" stroke-dasharray="5 4"/>'
        )
        svg.append(dot(draw, "#1b51cf"))
        u, v = expected.real, expected.imag
        svg.append(
            f'<path d="M{u - r},{v - r}l{2 * r},{2 * r} M{u - r},{v + r}l{2 * r},{-2 * r}" stroke="#b43f10"/></g>'
        )
        outside = "" if 0 <= u < w and 0 <= v < h else " (outside crop)"
        items.append(
            f"<li>{escape(name)} <strong>{distance:.1f}%</strong>{outside}</li>"
        )
    svg.append("</svg>")
    return (
        f"<article><h2>{escape(view['name'])}</h2>{''.join(svg)}"
        f"<p>{escape(view['observation'])}</p><ul>{''.join(items)}</ul></article>"
    )


def report(spec, root):
    ref = spec["reference"]
    anchors = spec["anchors"]
    require(
        len(anchors) == 2 and spec["drawings"],
        "Specify two anchors and one or more drawings.",
    )
    require(
        all(spec[k].strip() for k in ("subject", "pose", "limits")),
        "Describe the pose and limits.",
    )
    cards = "".join(panel(d, points(ref), anchors, root) for d in spec["drawings"])
    sources = "".join(
        f"<li>{citation(s)}. {escape(s['use'])}</li>"
        for s in [ref, *spec.get("context", [])]
    )
    template = Path(__file__).with_name("landmarks.html").read_text(encoding="utf-8")
    return template.format(
        subject=escape(spec["subject"]),
        pose=escape(spec["pose"]),
        a=escape(anchors[0]),
        b=escape(anchors[1]),
        cards=cards,
        limits=escape(spec["limits"]),
        sources=sources,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("review", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        require(args.out.suffix == ".html", "Choose a new .html report.")
        spec = json.loads(args.review.read_text(encoding="utf-8"))
        content = report(spec, args.review.parent)
        with args.out.open("x", encoding="utf-8") as f:
            f.write(content)
    except (
        ValueError,
        KeyError,
        OSError,
        TypeError,
        AttributeError,
        struct.error,
    ) as e:
        cli.error(str(e))
    print(f"Wrote {args.out}. Inspect contours, visibility and pose independently.")


if __name__ == "__main__":
    main()
