"""Palette lookup and measurements, shared by the two independently installable skills."""

from functools import lru_cache
from itertools import combinations

import numpy as np
from matplotlib import colors
from matplotlib.colors import to_hex, to_rgb, to_rgba
from pypubfigs import friendly_pal

VIEWS = ("original", "gray", "protanomaly", "deuteranomaly", "tritanomaly")


def require(test, message):
    if not test:
        raise ValueError(message)


@lru_cache(maxsize=32)
def palette(name="contrast_three"):
    # Local roles are deliberately distinct from the upstream palette names.
    if name == "deep_three":
        return ("#041840", "#993052", "#bd820e")
    if name == "ink_pine_teal":
        return tuple(palette("glasbey_twelve")[i] for i in (3, 5, 11))
    try:
        result = friendly_pal(name)
        require(
            isinstance(result, (list, tuple, np.ndarray)) and len(result) > 0, "Unknown palette."
        )
        return tuple(colors.to_hex(c) for c in result)
    except (KeyError, ValueError, TypeError, AttributeError, IndexError):
        raise ValueError(f"Choose a pypubfigs palette, deep_three or ink_pine_teal, got {name!r}.") from None


def linear(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def luminance(x):
    return x @ [0.2126, 0.7152, 0.0722]


def oklab(rgb):
    lms = (
        rgb
        @ np.array(
            [
                [0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005],
            ]
        ).T
    )
    return (
        np.cbrt(lms)
        @ np.array(
            [
                [0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660],
            ]
        ).T
    )


def views(srgb):
    """Model solid sRGB patches. Round the simulated proof to displayable 8-bit colors."""
    from colorspacious.cvd import machado_et_al_2009_matrix

    x = linear(srgb)
    for mode in VIEWS:
        if mode == "original":
            sim = x
        elif mode == "gray":
            sim = np.repeat(luminance(x)[:, None], 3, axis=1)
        else:
            sim = np.clip(x @ machado_et_al_2009_matrix(mode, 100).T, 0, 1)
        encoded = np.where(sim <= 0.0031308, 12.92 * sim, 1.055 * sim ** (1 / 2.4) - 0.055)
        yield mode, np.rint(encoded * 255) / 255


def screen(colors, background, alpha):
    require(to_rgba(background)[3] == 1, "Choose an opaque background.")
    bg = np.array(to_rgb(background))
    ink = np.array([to_rgb(c) for c in colors])
    result = {}
    for mode, rgb in views(np.vstack([alpha * ink + (1 - alpha) * bg, bg])):
        x = linear(rgb)
        y = luminance(x) + 0.05
        labs = oklab(x[:-1])
        result[mode] = {
            "patches": [to_hex(c) for c in rgb],
            "ratios": np.maximum(y[:-1] / y[-1], y[-1] / y[:-1]).tolist(),
            "gap": 100 * min(np.linalg.norm(a - b) for a, b in combinations(labs, 2)),
        }
    return result


def measure(name, background, alpha):
    """Measure the first three slots. Do not rank or change the mapping."""
    trio = palette(name)[:3]
    require(len(trio) == 3, "The proof requires three colors.")
    proof = screen(trio, background, alpha)
    return {
        "colors": trio,
        "views": proof,
        "minimum_ratio": min(min(d["ratios"]) for d in proof.values()),
        "minimum_gap": min(d["gap"] for d in proof.values()),
    }
