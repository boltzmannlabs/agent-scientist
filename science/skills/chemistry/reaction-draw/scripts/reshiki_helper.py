#!/usr/bin/env python3
"""ReShiki helper for publication-grade 2D drawing, properties, and offline NMR prediction."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def cmd_draw(args: argparse.Namespace) -> None:
    import reshiki

    out = Path(args.output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if ">>" in args.smiles or ">" in args.smiles:
        obj = reshiki.Reaction.from_smiles(args.smiles)
    else:
        obj = reshiki.Molecule.from_smiles(args.smiles)

    fmt = out.suffix.lstrip(".").lower() or "png"
    rendered = reshiki.export(obj, fmt)
    if isinstance(rendered, bytes):
        out.write_bytes(rendered)
    else:
        out.write_text(str(rendered), encoding="utf-8")
    if fmt == "png":
        print(f"MEDIA:{out}")
    else:
        print(str(out))


def cmd_props(args: argparse.Namespace) -> None:
    import reshiki

    mol = reshiki.Molecule.from_smiles(args.smiles)
    props = reshiki.properties(mol)
    data = {k: getattr(props, k) for k in dir(props) if not k.startswith("_") and not callable(getattr(props, k))}
    print(json.dumps(data, indent=2, default=str))


def cmd_nmr(args: argparse.Namespace) -> None:
    import reshiki

    mol = reshiki.Molecule.from_smiles(args.smiles)
    pred = mol.predict_nmr(args.nucleus)
    shifts = getattr(pred, "shifts", pred)
    out = []
    for s in shifts:
        out.append({k: getattr(s, k) for k in dir(s) if not k.startswith("_") and not callable(getattr(s, k))})
    print(json.dumps(out, indent=2, default=str))


def main() -> None:
    parser = argparse.ArgumentParser(description="ReShiki helper for reaction-draw")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_draw = sub.add_parser("draw", help="Render molecule or reaction SMILES to PNG/SVG/PDF")
    p_draw.add_argument("smiles", help="Molecule SMILES or reaction SMILES (A.B>>C)")
    p_draw.add_argument("-o", "--output", required=True, help="Output file path (.png/.svg/.pdf)")
    p_draw.set_defaults(func=cmd_draw)

    p_props = sub.add_parser("props", help="Compute offline molecular properties")
    p_props.add_argument("smiles", help="Molecule SMILES")
    p_props.set_defaults(func=cmd_props)

    p_nmr = sub.add_parser("nmr", help="Predict offline NMR chemical shifts")
    p_nmr.add_argument("smiles", help="Molecule SMILES")
    p_nmr.add_argument("--nucleus", default="1H", help="Nucleus (e.g. 1H, 13C)")
    p_nmr.set_defaults(func=cmd_nmr)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
