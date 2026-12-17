#!/usr/bin/env python3
"""Reaction-path NEB (ASE + GFN2-xTB) energy profile PNG & PyMOL 3D animated GIF helper."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np


def _find_xtb() -> str:
    found = shutil.which("xtb")
    if found:
        return found
    fallback = Path("/home/boltzmann16/anaconda3/envs/xtb_env/bin/xtb")
    if fallback.is_file():
        return str(fallback)
    raise FileNotFoundError("xtb binary not found")


def _xtb_energy_and_grad(atoms, xtb_bin: str, charge: int = 0, uhf: int = 0) -> tuple[float, np.ndarray]:
    """Run single-point GFN2-xTB energy + gradient on an ASE Atoms object."""
    from ase.units import Bohr, Hartree

    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        xyz = tdir / "struc.xyz"
        lines = [str(len(atoms)), "ase_xtb"]
        for sym, pos in zip(atoms.get_chemical_symbols(), atoms.get_positions()):
            lines.append(f"{sym:<2} {pos[0]:14.8f} {pos[1]:14.8f} {pos[2]:14.8f}")
        xyz.write_text("\n".join(lines) + "\n", encoding="utf-8")

        cmd = [xtb_bin, str(xyz), "--gfn", "2", "--grad", "--chrg", str(charge), "--uhf", str(uhf)]
        proc = subprocess.run(cmd, cwd=tdir, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"xtb failed: {proc.stderr or proc.stdout}")

        m = re.search(r"TOTAL ENERGY\s+([-\d.]+)\s+Eh", proc.stdout)
        if not m:
            raise RuntimeError("Could not parse TOTAL ENERGY from xtb output")
        energy_ev = float(m.group(1)) * Hartree

        grad_file = tdir / "gradient"
        grad_lines = grad_file.read_text(encoding="utf-8").splitlines()
        n = len(atoms)
        # Last n lines before $end are Cartesian gradients in Eh/Bohr
        g_rows = grad_lines[2 + n : 2 + 2 * n]
        grad = np.array([[float(x.replace("D", "E")) for x in row.split()] for row in g_rows])
        forces = -grad * (Hartree / Bohr)
        return energy_ev, forces


def _make_xtb_calc(xtb_bin: str, charge: int = 0, uhf: int = 0):
    from ase.calculators.calculator import Calculator, all_changes

    class _XtbCalc(Calculator):
        implemented_properties = ["energy", "forces"]

        def calculate(self, atoms=None, properties=("energy",), system_changes=all_changes):
            super().calculate(atoms, properties, system_changes)
            e, f = _xtb_energy_and_grad(self.atoms, xtb_bin, charge=charge, uhf=uhf)
            self.results["energy"] = e
            self.results["forces"] = f

    return _XtbCalc()


def _plot_energy_profile(energies_kcal: list[float], out_png: Path, title: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    xs = list(range(len(energies_kcal)))
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=120, facecolor="#0f172a")
    ax.set_facecolor("#111c33")

    ax.plot(xs, energies_kcal, "-o", color="#38bdf8", linewidth=2.6, markersize=7, markerfacecolor="#f8fafc", markeredgecolor="#38bdf8")
    ax.fill_between(xs, min(energies_kcal) - 1.5, energies_kcal, color="#38bdf8", alpha=0.12)

    ts_idx = int(np.argmax(energies_kcal))
    ts_e = energies_kcal[ts_idx]
    rxn_e = energies_kcal[-1]

    ax.annotate(f"TS\n+{ts_e:.1f} kcal/mol", xy=(ts_idx, ts_e), xytext=(ts_idx, ts_e + max(1.5, ts_e * 0.12)),
                ha="center", color="#fbbf24", fontsize=10, fontweight="bold",
                arrowprops={"arrowstyle": "->", "color": "#fbbf24", "lw": 1.5})
    ax.annotate(f"Reactants\n0.0", xy=(0, 0), xytext=(0.2, 0.8), color="#94a3b8", fontsize=9)
    ax.annotate(f"Products\n{rxn_e:+.1f} kcal/mol", xy=(xs[-1], rxn_e), xytext=(xs[-1] - 0.3, rxn_e + 0.8),
                ha="right", color="#4ade80", fontsize=9, fontweight="bold")

    ax.set_title(title, color="#f8fafc", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Reaction Coordinate (Image Index)", color="#cbd5e1", fontsize=10)
    ax.set_ylabel("Relative Energy (kcal/mol)", color="#cbd5e1", fontsize=10)
    ax.tick_params(colors="#94a3b8")
    ax.grid(color="#1e293b", linestyle="--", linewidth=0.8)
    for spine in ax.spines.values():
        spine.set_color("#334155")

    plt.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=120, facecolor="#0f172a")
    plt.close(fig)


def _render_pymol_gif(images: list, energies_kcal: list[float], out_gif: Path, title: str) -> None:
    from ase.io import write as ase_write
    from PIL import Image, ImageDraw, ImageFont
    import pymol

    pymol.finish_launching(["pymol", "-cq"])
    cmd = pymol.cmd
    ts_idx = int(np.argmax(energies_kcal))

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    if Path(font_path).is_file():
        f_title = ImageFont.truetype(font_path, 18)
        f_sub = ImageFont.truetype(font_path, 15)
    else:
        f_title = f_sub = ImageFont.load_default()

    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        annotated_frames: list[Image.Image] = []
        n = len(images)
        for idx, atoms in enumerate(images):
            xyz_p = tdir / f"frame_{idx:02d}.xyz"
            png_p = tdir / f"frame_{idx:02d}.png"
            ase_write(str(xyz_p), atoms, format="xyz")

            cmd.reinitialize()
            cmd.load(str(xyz_p), "mol")
            cmd.bg_color("0x0f172a")
            cmd.show_as("sticks", "mol")
            cmd.show("spheres", "mol")
            cmd.set("sphere_scale", 0.28)
            cmd.set("stick_radius", 0.14)
            cmd.set("ray_shadows", 0)
            cmd.label("mol", "elem + str(ID)")
            cmd.set("label_color", "white")
            cmd.set("label_size", 14)
            cmd.set("label_position", [0, 0, 1.2])
            cmd.orient("mol")
            cmd.zoom("mol", 1.6)
            cmd.png(str(png_p), width=560, height=420, ray=1)

            im = Image.open(png_p).convert("RGB")
            draw = ImageDraw.Draw(im)
            # Top HUD bar
            draw.rectangle([0, 0, 560, 58], fill="#1e293b")
            draw.text((14, 8), title[:44], fill="#38bdf8", font=f_title)

            if idx == 0:
                stage, scol = "REACTANTS", "#94a3b8"
            elif idx == ts_idx:
                stage, scol = "TRANSITION STATE (TS)", "#fbbf24"
            elif idx == n - 1:
                stage, scol = "PRODUCTS", "#4ade80"
            else:
                stage, scol = "INTERMEDIATE", "#e2e8f0"

            e_val = energies_kcal[idx]
            draw.text((14, 32), f"Step {idx + 1}/{n}  |  {stage}  |  ΔE = {e_val:+.1f} kcal/mol", fill=scol, font=f_sub)

            # Bottom progress bar
            draw.rectangle([0, 396, 560, 420], fill="#1e293b")
            bar_w = int(520 * idx / max(n - 1, 1))
            draw.rectangle([20, 405, 540, 412], fill="#334155")
            draw.rectangle([20, 405, 20 + bar_w, 412], fill=scol)

            annotated_frames.append(im.convert("P", palette=Image.ADAPTIVE))

        loop_frames = annotated_frames + annotated_frames[-2:0:-1]
        durations = [3000 if (i in (0, ts_idx, n - 1)) else 2000 for i in range(len(annotated_frames))]
        durations += [2000] * (len(loop_frames) - len(annotated_frames))
        out_gif.parent.mkdir(parents=True, exist_ok=True)
        loop_frames[0].save(out_gif, save_all=True, append_images=loop_frames[1:], duration=durations, loop=0)


def main() -> None:
    parser = argparse.ArgumentParser(description="GFN2-xTB NEB reaction-path energy profile & 3D GIF")
    parser.add_argument("reactant_xyz", help="Path to reactant .xyz file")
    parser.add_argument("product_xyz", help="Path to product .xyz file (same atom order)")
    parser.add_argument("--n-images", type=int, default=7, help="Total NEB images including endpoints (default: 7)")
    parser.add_argument("--steps", type=int, default=20, help="Max NEB optimization steps (default: 20)")
    parser.add_argument("--charge", type=int, default=0, help="Molecular charge (default: 0)")
    parser.add_argument("--uhf", type=int, default=0, help="Unpaired electrons (default: 0)")
    parser.add_argument("--out-png", required=True, help="Output energy profile PNG path")
    parser.add_argument("--out-gif", required=True, help="Output 3D reaction-path GIF path")
    parser.add_argument("--title", default="GFN2-xTB Reaction Path (NEB)", help="Plot title")
    args = parser.parse_args()

    from ase.io import read as ase_read
    from ase.mep import NEB
    from ase.optimize import BFGS
    from ase.units import kcal, mol

    xtb_bin = _find_xtb()
    initial = ase_read(args.reactant_xyz)
    final = ase_read(args.product_xyz)

    images = [initial] + [initial.copy() for _ in range(args.n_images - 2)] + [final]
    neb = NEB(images, climb=True)
    neb.interpolate(method="idpp")

    for img in images:
        img.calc = _make_xtb_calc(xtb_bin, charge=args.charge, uhf=args.uhf)

    opt = BFGS(neb, logfile=None)
    opt.run(fmax=0.15, steps=args.steps)

    ev_to_kcal = 1.0 / (kcal / mol)
    raw_e = [img.get_potential_energy() for img in images]
    rel_kcal = [(e - raw_e[0]) * ev_to_kcal for e in raw_e]

    out_png = Path(args.out_png).resolve()
    out_gif = Path(args.out_gif).resolve()
    _plot_energy_profile(rel_kcal, out_png, args.title)
    _render_pymol_gif(images, rel_kcal, out_gif, args.title)

    print(f"MEDIA:{out_png}")
    print(json.dumps({
        "n_images": args.n_images,
        "energies_kcal_mol": [round(x, 2) for x in rel_kcal],
        "barrier_kcal_mol": round(max(rel_kcal), 2),
        "reaction_energy_kcal_mol": round(rel_kcal[-1], 2),
        "energy_png": str(out_png),
        "animation_gif": str(out_gif),
    }, indent=2))


if __name__ == "__main__":
    main()
