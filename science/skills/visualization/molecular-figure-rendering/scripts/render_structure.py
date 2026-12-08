"""Render an existing coordinate file using an isolated PyMOL interpreter."""

import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory


FORMATS = {".pdb": "pdb", ".cif": "cif", ".mmcif": "cif"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("structure", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    model_format = FORMATS.get(args.structure.suffix.lower())
    if model_format is None or not args.structure.is_file():
        parser.error("Provide an existing PDB or mmCIF structure file.")
    if args.output.suffix.lower() != ".png" or not args.output.parent.is_dir():
        parser.error("Choose a PNG output path in an existing directory.")
    if args.output.exists() or args.output.is_symlink():
        parser.error("Choose a new output path. The requested path already exists.")
    try:
        from pymol2 import PyMOL
    except (ImportError, OSError) as error:
        parser.exit(1, f"PyMOL is unavailable in this interpreter ({error}).\n")

    with TemporaryDirectory(prefix="sci-structure-render-", dir=args.output.parent) as tmp:
        rendered = Path(tmp) / "figure.png"
        with PyMOL() as engine:
            cmd = engine.cmd
            cmd.load(str(args.structure.resolve()), "structure", format=model_format)
            if not cmd.count_atoms("structure"):
                parser.exit(1, "The structure file did not contain readable atoms.\n")
            cmd.hide("everything", "structure")
            cmd.show("cartoon", "polymer")
            cmd.show("sticks", "not polymer and not solvent")
            cmd.show("spheres", "inorganic")
            if not cmd.count_atoms("polymer or not solvent"):
                cmd.show("spheres", "structure")
            cmd.bg_color("white")
            cmd.orient("structure")
            cmd.png(str(rendered.resolve()), width=1200, height=900, ray=1, quiet=1)
        with rendered.open("rb") as image:
            if image.read(8) != b"\x89PNG\r\n\x1a\n":
                parser.exit(1, "PyMOL did not produce a valid PNG header.\n")
            image.seek(0)
            with args.output.open("xb") as output:
                shutil.copyfileobj(image, output)
    print(args.output.resolve())


if __name__ == "__main__":
    main()
