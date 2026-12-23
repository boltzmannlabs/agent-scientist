"""Four discrete measurements, one complete-case denominator, stable IDs."""

import csv
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from itertools import groupby

from canvas import allowed, label, require


def number(text):
    try:
        value = Decimal(str(text))
    except InvalidOperation:
        raise ValueError(f"Expected a number, got {text!r}.") from None
    require(
        value.is_finite() and len(value.as_tuple().digits) <= 15 and abs(value.adjusted()) <= 12,
        f"Check {text!r}. Use finite values in appropriate units.",
    )
    return value


@dataclass(frozen=True)
class Axis:
    column: str
    label: str
    unit: str
    step: Decimal
    tick: Decimal

    @classmethod
    def read(cls, spec):
        allowed(spec, cls.__annotations__, "axis")
        step, tick = number(spec["step"]), number(spec["tick"])
        require(
            step > 0 and tick >= step and tick % step == 0,
            "Use a positive resolution and ticks at multiples of it.",
        )
        return cls(*(label(spec[k]) for k in ("column", "label", "unit")), step, tick)

    def parse(self, raw):
        v = number(raw)
        require(
            v % self.step == 0,
            f"{self.column}: {raw} is off the measurement grid. Check step.",
        )
        return v.quantize(self.step)


@dataclass(frozen=True)
class Row:
    key: str
    group: str
    values: tuple


def group(rows, indices):
    def key(r):
        return tuple(r.values[i] for i in indices)

    return {k: tuple(rs) for k, rs in groupby(sorted(rows, key=key), key)}


def load(path, cfg, example=False):
    allowed(cfg, ("id", "group", "groups", "axes", "panels", "credit", "illustration"), "study")
    axes = [Axis.read(c) for c in cfg["axes"]]
    require(cfg.get("illustration") in (None, "iris"), "Unknown drawing. Supply matching artwork.")
    if example:
        require(
            [(a.label, a.unit) for a in axes]
            == [
                (name, "cm")
                for name in ("Petal length", "Sepal length", "Petal width", "Sepal width")
            ],
            "Iris keys require petal and sepal lengths followed by widths in cm.",
        )
    labels = cfg["groups"]
    require(
        len(axes) == 4
        and isinstance(cfg["panels"], list)
        and len(cfg["panels"]) == 2
        and len(set(cfg["panels"])) == 2,
        "Supply two pairs of axes and two panel names.",
    )
    require(
        isinstance(labels, dict) and 1 <= len(labels) <= 3,
        "Define one to three groups in display order.",
    )
    require(len(set(labels.values())) == len(labels), "Choose distinct group labels.")
    fields = [cfg["id"], cfg["group"], *(a.column for a in axes)]
    for name in [*fields, *labels, *labels.values(), *cfg["panels"], cfg["credit"]]:
        label(name)
    require(len(set(fields)) == 6, "Use six distinct columns.")
    seen = set()
    rows = []
    omitted = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        names = reader.fieldnames or []
        require(
            set(fields) <= set(names) and len(names) == len(set(names)),
            "Missing or duplicate columns.",
        )
        for entry in reader:
            require(
                None not in entry and None not in entry.values(),
                "Malformed CSV record.",
            )
            key = label(entry[cfg["id"]], "ID")
            require(key not in seen, f"Duplicate ID {key}.")
            seen.add(key)
            g = label(entry[cfg["group"]], "group")
            require(g in labels, f"Unknown group {g}.")
            raw = [entry[a.column].strip() for a in axes]
            values = tuple(a.parse(v) if v else None for a, v in zip(axes, raw))
            if None in values:
                omitted[key] = [a.column for a, v in zip(axes, values) if v is None]
            else:
                rows.append(Row(key, g, values))
    require(rows, "No complete rows.")
    if example:
        require(all(min(r.values) > 0 for r in rows), "Check iris dimensions.")
    return axes, sorted(rows, key=lambda r: r.key), dict(sorted(omitted.items()))


def select(rows, key):
    first = group(rows, [0, 1])
    ties = [g for g in first.values() if len(g) > 1]
    unresolved = [g for g in ties if len(group(g, [2, 3])) < len(g)]
    if key is not None:
        chosen = next((g for g in first.values() if any(r.key == key for r in g)), None)
        require(chosen, f"ID {key} absent or incomplete.")
    else:
        chosen = (unresolved or ties or list(first.values()))[0]
    return chosen, len(ties), len(unresolved)
