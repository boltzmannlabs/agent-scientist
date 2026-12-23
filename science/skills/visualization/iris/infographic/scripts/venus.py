"""Draw one marked location on Venus in a circular, uniform orbit model."""

import argparse
import csv
from math import cos, isclose, pi, sin, tau
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Polygon, Rectangle, Wedge
from pypubfigs import friendly_pal, theme_simple

SOURCE = Path(__file__).resolve().parents[1] / "assets" / "venus.csv"
# Deep ink on ivory, lighter berry and gold against the dark orbit panel.
BLUE = "#041840"
ROSE = friendly_pal("muted_nine")[2]
GOLD = friendly_pal("contrast_three")[2]
PAPER, INK, GRAY, SKY = "#fffcf5", "#132f49", "#40566d", BLUE
LIGHT, NIGHT = "#fff3d4", "#255783"
YEAR = 365.25  # days per Julian year


def periods(file):
    with file.open(encoding="utf-8-sig", newline="") as src:
        rows = list(csv.DictReader(src))
    indexed = {r["quantity"]: r for r in rows}
    if len(rows) != 2 or set(indexed) != {"sidereal_rotation", "sidereal_orbit"}:
        raise ValueError("Expected one rotation and one orbital period.")
    rotation, orbit = indexed["sidereal_rotation"], indexed["sidereal_orbit"]
    if (
        any(r["body"] != "Venus" or not r["source"] for r in rows)
        or rotation["unit"] != "Earth days"
        or orbit["unit"] != "Julian years"
    ):
        raise ValueError("Review the object, units and sources.")
    spin = float(rotation["value"])
    year = float(orbit["value"]) * YEAR
    # Signs use prograde orbital motion as positive. Venus spins retrograde.
    if not (-250 < spin < -year and 220 < year < 230):
        raise ValueError("Review the orbital model, direction, scale and headline.")
    solar = 1 / (1 / year - 1 / spin)
    return solar, year, spin


def states(solar, year, spin):
    """Positive angles are counterclockwise, seen from north of the orbital plane."""
    for label, t in zip(("Noon", "Midnight", "Next noon"), (0, solar / 2, solar), strict=True):
        theta = tau * t / year
        mark = pi + tau * t / spin
        facing = cos(mark - (theta + pi))
        if not isclose(facing, -1 if label == "Midnight" else 1):
            raise ValueError("Local time and direction disagree.")
        yield {
            "event": label,
            "elapsed_days": t,
            "orbit_rad": theta,
            "meridian_rad": mark,
            "sun_alignment": facing,
        }


def draw(out, periods_days, positions, simple):
    solar, year, spin = periods_days
    w, h = 166, 85 if simple else 206
    theme_simple(base_size=9)
    matplotlib.rcParams.update(
        {
            "svg.fonttype": "none",
            "svg.hashsalt": "venus",
            "pdf.fonttype": 42,
            "savefig.bbox": None,
        }
    )
    fig = plt.figure(figsize=(w / 25.4, h / 25.4), facecolor=PAPER)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, w), ylim=(0, h))
    ax.set_axis_off()

    def label(x, y, s, size=9, color=INK, bold=False, align="left", serif=False):
        ax.text(
            x,
            h - y,
            s,
            va="center",
            ha=align,
            fontsize=size,
            color=color,
            fontweight="bold" if bold else "normal",
            zorder=9,
            family="STIXGeneral" if serif else "DejaVu Sans",
        )

    def path(x, y, c, lw=0.6, z=2, **kwargs):
        return ax.plot(x, h - np.asarray(y), color=c, lw=lw, zorder=z, **kwargs)[0]

    def rect(x, y, width, height, c, **kwargs):
        ax.add_patch(Rectangle((x, h - y - height), width, height, fc=c, ec="none", **kwargs))

    def dot(x, y, r, c, z=3, **kwargs):
        patch = Circle((x, h - y), r, fc=c, zorder=z, **kwargs)
        ax.add_patch(patch)
        return patch

    def arrow(x, y, r, a, b, color, lw, head, name):
        q = np.linspace(a, b, 90)
        path(x + r * np.cos(q), y - r * np.sin(q), color, lw, 4, gid=name)
        sign = 1 if b > a else -1
        x0, y0 = x + r * cos(b), h - y + r * sin(b)
        verts = [
            (x0 - head * sin(b) * sign, y0 + head * cos(b) * sign),
            (x0 + head * 0.52 * cos(b), y0 + head * 0.52 * sin(b)),
            (x0 - head * 0.52 * cos(b), y0 - head * 0.52 * sin(b)),
        ]
        ax.add_patch(Polygon(verts, color=color, lw=0, zorder=5))

    title = "Periods on Venus" if simple else "Two clocks on Venus"
    if simple:
        label(8, 10, title, 20, bold=True, serif=True)
        label(8, 20, "Mean periods in Earth days", 10, GRAY)
    else:
        label(8, 7.8, "THE SOLAR SYSTEM     /     VENUS", 8.2, BLUE, True)
        label(8, 19.5, title, 29, bold=True, serif=True)
        label(
            8,
            30.5,
            "Venus spins backward as it circles the Sun. At one spot on the surface,",
            10.4,
        )
        label(
            8,
            36.1,
            "noon returns before the planet has made half a turn against the stars.",
            10.4,
        )
        rect(0, 43, w, 90, SKY)
        # Draw the orbit from the same angles used for the illuminated halves.
        cx, cy, radius = 83, 101, 39
        q = np.linspace(-0.32, pi + 0.42, 320)
        path(
            cx + radius * np.cos(q), cy - radius * np.sin(q), "#839eb2", 0.65, 2, ls=(0, (3, 3))
        )
        arrow(cx, cy, radius, 0.31, 1.15, LIGHT, 1.0, 2.2, "orbit-1")
        arrow(cx, cy, radius, 1.99, 2.72, LIGHT, 1.0, 2.2, "orbit-2")
        label(9, 51.5, "FOLLOW ONE SPOT", 8.5, LIGHT, True)
        dot(11, 59, 1.5, ROSE, ec="white", lw=0.9)
        label(15, 59, "Surface location", 8.3, "white")
        label(22, 77, "Orbit", 9.5, LIGHT, True)
        path([33, 47, 50.15], [77, 77, 79.8], "#aac1d3")
        label(141, 82, "Spin", 9.5, LIGHT, True, "center")
        path([141, 141, 132.65], [86, 91, 97], "#aac1d3")
        for k in range(32):
            a = tau * k / 32
            b = 12 if k % 4 == 0 else 10.8 if k % 2 == 0 else 10.1
            path(
                [cx + 9.2 * cos(a), cx + b * cos(a)],
                [cy - 9.2 * sin(a), cy - b * sin(a)],
                GOLD,
                0.72,
            )
        dot(cx, cy, 8.4, GOLD)
        dot(cx, cy, 7.7, "#f9d87a")
        label(cx, cy, "Sun", 9.3, INK, True, "center")
        for j, state in enumerate(positions):
            a, m = state["orbit_rad"], state["meridian_rad"]
            x, y = cx + radius * cos(a), cy - radius * sin(a)
            r = 7.6
            dark = dot(x, y, r, NIGHT, gid=f"disk-{j}")
            deg = np.degrees(a)
            lit = Wedge(
                (x, h - y),
                r,
                deg + 90,
                deg + 270,
                fc=GOLD,
                ec="none",
                zorder=3.1,
                gid=f"daylight-{j}",
            )
            ax.add_patch(lit)
            # Simplified cloud bands have no quantitative encoding.
            for dy in (-5.5, -3, -2, 0.6, 3.8, 4.7):
                u = np.linspace(-r, r, 70)
                stroke = path(
                    x + u,
                    y + dy + np.sin(u * 0.4 + dy * 0.32) * 0.52,
                    LIGHT,
                    1 if dy == -3 else 0.62,
                    3.2,
                    alpha=0.43,
                )
                stroke.set_clip_path(dark)
            dot(x, y, r, "none", ec=LIGHT, lw=0.6, z=4)
            dot(
                x + r * 0.89 * cos(m),
                y - r * 0.89 * sin(m),
                1.58,
                ROSE,
                z=6,
                ec="white",
                lw=1,
                gid=f"mark-{j}",
            )
            if j == 0:
                arrow(x, y, 11.2, 1.94, 0.04, GOLD, 1.1, 2.05, "spin")
            lx, ly, align = (
                (94, 55.5, "left") if j == 1 else (x, 118.2 if j == 0 else 120.3, "center")
            )
            label(lx, ly, f"{j + 1}   {state['event']}", 10, "white", True, align)
            elapsed = state["elapsed_days"]
            label(
                lx, ly + 5.7, f"Day {elapsed:.1f}" if j else "Day 0", 8.8, LIGHT, False, align
            )
        label(
            8,
            139,
            "View from orbital north. Sizes enlarged, orbit simplified. Times in Earth days.",
            8.5,
            GRAY,
        )
        label(8, 151, "How long until the cycle repeats?", 16, INK, True, serif=True)

    top = 31 if simple else 161
    last = top + 26
    x0, span = 59, 84
    for t in range(0, 251, 50):
        x = x0 + span * t / 250
        path([x, x], [top - 5, last + 5], GRAY if t == 0 else "#c3ced2", 0.6 if t else 0.8)
        label(x, last + 9, str(t), 8.1, GRAY, align="center")
    for j, (name, val, c) in enumerate(
        zip(
            ("Noon to noon", "One orbit of the Sun", "One spin against the stars"),
            (solar, year, -spin),
            (BLUE, "#778fa3", "#778fa3"),
            strict=True,
        )
    ):
        y = top + 13 * j
        label(8, y, name, 9.4 if j < 2 else 9.0, INK, not j)
        length = span * val / 250
        rect(x0, y - 2.15, length, 4.3, c, gid=f"duration-{j}", zorder=3)
        rect(x0 + length + 1.2, y - 2.4, 12, 4.8, PAPER, zorder=4)
        label(x0 + length + 2, y, f"{val:.1f}", 9.6, INK, True)
    label(158, last + 9, "days", 8.1, GRAY, align="right")
    label(
        8,
        h - 4.7,
        "Source   NASA / JPL Solar System Dynamics     ·     Mean periods, rounded to 0.1 Earth day",
        7.6,
        GRAY,
    )

    name = "periods" if simple else "figure"
    alt = (
        f"On Venus, {solar:.1f} Earth days pass between local noons. An orbit takes "
        f"{year:.1f} days and one spin relative to the stars takes {-spin:.1f} days."
    )
    if not simple:
        alt += (
            f" As Venus orbits counterclockwise and spins clockwise, one marked spot faces "
            f"the Sun at day 0, faces away at day {solar / 2:.1f}, then faces it again at day {solar:.1f}."
        )
    caption = (
        f"{title}. {alt} Mean periods in a circular, uniform orbit model with no axial tilt. "
        "The solar period is the reciprocal of the sum of the orbital and absolute spin rates "
        "in cycles per day. Source: NASA/JPL Solar System Dynamics, Planetary Physical Parameters."
    )
    for kind, value in (("caption", caption), ("alt", alt)):
        (out / f"{name}.{kind}.txt").write_text(value + "\n", encoding="utf-8")
    for ext in ("pdf", "svg", "png"):
        meta = {"Creator": "Iris", "Title": title}
        if ext == "pdf":
            meta.update(Subject=alt, CreationDate=None)
        elif ext == "svg":
            meta.update(Description=alt, Date=None)
        file = out / f"{name}.{ext}"
        fig.savefig(file, dpi=230, metadata=meta, facecolor=PAPER)
        if ext == "svg":
            lines = file.read_text(encoding="utf-8").splitlines()
            file.write_text("\n".join(s.rstrip() for s in lines) + "\n", encoding="utf-8")
    plt.close(fig)


def build(source, out):
    timing = periods(source)
    positions = list(states(*timing))
    out.mkdir(parents=True, exist_ok=False)
    with (out / "positions.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(positions[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(positions)
    for simple in (True, False):
        draw(out, timing, positions, simple)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=SOURCE, help="Venus periods CSV")
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    build(args.data, args.out)
