#!/usr/bin/env python3
"""GFN2-xTB quantum chemistry helper for reaction-draw (geometry optimization, energies, HOMO-LUMO gap, dipole)."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def _find_xtb() -> str:
    found = shutil.which("xtb")
    if found:
        return found
    fallback = Path("/home/boltzmann16/anaconda3/envs/xtb_env/bin/xtb")
    if fallback.is_file():
        return str(fallback)
    raise FileNotFoundError("xtb binary not found on PATH or in /home/boltzmann16/anaconda3/envs/xtb_env/bin/xtb")


def _smiles_to_xyz(smiles: str) -> str:
    from rdkit import Chem
    from rdkit.Chem import AllChem

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES: {smiles}")
    mol = Chem.AddHs(mol)
    if AllChem.EmbedMolecule(mol, AllChem.ETKDGv3()) != 0:
        AllChem.EmbedMolecule(mol, useRandomCoords=True)
    AllChem.MMFFOptimizeMolecule(mol)
    conf = mol.GetConformer()
    lines = [str(mol.GetNumAtoms()), f"SMILES: {smiles}"]
    for i, atom in enumerate(mol.GetAtoms()):
        pos = conf.GetAtomPosition(i)
        lines.append(f"{atom.GetSymbol():<2} {pos.x:14.8f} {pos.y:14.8f} {pos.z:14.8f}")
    return "\n".join(lines) + "\n"


def _render_orbitals_png(molden_path: Path, out_png: Path, smiles: str) -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    import numpy as np
    from pyscf.dft import numint
    from pyscf.tools import molden
    from skimage.measure import marching_cubes

    mol, mo_energy, mo_coeff, mo_occ, _, _ = molden.load(str(molden_path))
    occ_idx = np.where(mo_occ > 0)[0]
    homo_idx = int(occ_idx[-1])
    lumo_idx = homo_idx + 1 if homo_idx + 1 < mo_coeff.shape[1] else homo_idx

    coords_bohr = mol.atom_coords()
    pad = 2.0
    mins = coords_bohr.min(axis=0) - pad
    maxs = coords_bohr.max(axis=0) + pad
    # Keep cubic aspect centered on molecule
    center = (mins + maxs) / 2.0
    half_span = float(np.max(maxs - mins)) / 2.0
    mins = center - half_span
    maxs = center + half_span

    n_pts = 56
    xs = np.linspace(mins[0], maxs[0], n_pts)
    ys = np.linspace(mins[1], maxs[1], n_pts)
    zs = np.linspace(mins[2], maxs[2], n_pts)
    grid = np.stack(np.meshgrid(xs, ys, zs, indexing="ij"), axis=-1).reshape(-1, 3)

    ao = numint.eval_ao(mol, grid)
    spacing = (xs[1] - xs[0], ys[1] - ys[0], zs[1] - zs[0])
    atom_colors = {"H": "#f8fafc", "C": "#64748b", "N": "#3b82f6", "O": "#ef4444", "S": "#eab308", "F": "#22c55e", "Cl": "#10b981"}

    try:
        import os
        if not os.environ.get("DISPLAY"):
            raise RuntimeError("No DISPLAY for VTK off-screen OpenGL")
        import pyvista as pv

        pv.OFF_SCREEN = True
        pl = pv.Plotter(shape=(1, 2), off_screen=True, window_size=(1400, 720))
        pl.set_background("#0f172a")

        for panel_i, (mo_i, label) in enumerate([(homo_idx, "HOMO"), (lumo_idx, "LUMO")]):
            pl.subplot(0, panel_i)
            vals = (ao @ mo_coeff[:, mo_i]).reshape(n_pts, n_pts, n_pts)
            iso = max(0.03, float(np.max(np.abs(vals))) * 0.22)

            # Atoms (smooth spheres) & bonds (smooth cylinders)
            for a_idx in range(mol.natm):
                sym = mol.atom_symbol(a_idx)
                c = coords_bohr[a_idx]
                rad = 0.42 if sym == "H" else 0.68
                sph = pv.Sphere(radius=rad, center=c, theta_resolution=24, phi_resolution=24)
                pl.add_mesh(sph, color=atom_colors.get(sym, "#a855f7"), smooth_shading=True, specular=0.35)
            for i in range(mol.natm):
                for j in range(i + 1, mol.natm):
                    diff = coords_bohr[j] - coords_bohr[i]
                    dist = float(np.linalg.norm(diff))
                    if dist < 3.2:
                        cyl = pv.Cylinder(center=(coords_bohr[i] + coords_bohr[j]) / 2.0, direction=diff / dist, radius=0.16, height=dist, resolution=20)
                        pl.add_mesh(cyl, color="#cbd5e1", smooth_shading=True, specular=0.2)

            # Smooth orbital isosurfaces
            grid_pv = pv.ImageData(dimensions=(n_pts, n_pts, n_pts), spacing=spacing, origin=mins)
            grid_pv.point_data["mo"] = vals.ravel(order="F")
            for level, color in [(iso, "#38bdf8"), (-iso, "#f43f5e")]:
                if (vals.max() > level) if level > 0 else (vals.min() < level):
                    surf = grid_pv.contour(isosurfaces=[level], scalars="mo").smooth(n_iter=25)
                    if surf.n_points > 0:
                        pl.add_mesh(surf, color=color, opacity=0.68, smooth_shading=True, specular=0.4)

            e_ev = float(mo_energy[mo_i]) * 27.2114
            pl.add_text(f"{label} (MO {mo_i + 1}, {e_ev:.2f} eV)", position="upper_edge", font_size=13, color="#f8fafc")
            pl.camera_position = "iso"
            pl.reset_camera()
            pl.camera.zoom(1.35)

        out_png.parent.mkdir(parents=True, exist_ok=True)
        pl.screenshot(str(out_png))
        pl.close()
        return str(out_png.resolve())
    except Exception:
        pass

    fig = plt.figure(figsize=(12, 6), dpi=200, facecolor="#0f172a")

    for panel_i, (mo_i, label) in enumerate([(homo_idx, "HOMO"), (lumo_idx, "LUMO")], 1):
        ax = fig.add_subplot(1, 2, panel_i, projection="3d", facecolor="#0f172a")
        vals = (ao @ mo_coeff[:, mo_i]).reshape(n_pts, n_pts, n_pts)
        iso = max(0.03, float(np.max(np.abs(vals))) * 0.22)

        for sign, color in [(1, "#38bdf8"), (-1, "#f43f5e")]:
            vol = vals * sign
            if vol.max() > iso:
                verts, faces, _, _ = marching_cubes(vol, level=iso, spacing=spacing)
                verts += mins
                mesh = Poly3DCollection(verts[faces], alpha=0.62, facecolor=color, edgecolor="none")
                ax.add_collection3d(mesh)

        # Draw atoms and bonds
        for a_idx in range(mol.natm):
            sym = mol.atom_symbol(a_idx)
            c = coords_bohr[a_idx]
            ax.scatter([c[0]], [c[1]], [c[2]], color=atom_colors.get(sym, "#a855f7"), s=110 if sym != "H" else 42, edgecolors="#0f172a", linewidths=0.8, depthshade=False)
        for i in range(mol.natm):
            for j in range(i + 1, mol.natm):
                if np.linalg.norm(coords_bohr[i] - coords_bohr[j]) < 3.2:
                    ax.plot([coords_bohr[i, 0], coords_bohr[j, 0]], [coords_bohr[i, 1], coords_bohr[j, 1]], [coords_bohr[i, 2], coords_bohr[j, 2]], color="#cbd5e1", lw=2.2)

        ax.set_xlim(mins[0], maxs[0])
        ax.set_ylim(mins[1], maxs[1])
        ax.set_zlim(mins[2], maxs[2])
        ax.set_box_aspect([1, 1, 1])
        ax.view_init(elev=22, azim=35)
        ax.axis("off")
        e_ev = float(mo_energy[mo_i]) * 27.2114
        ax.set_title(f"{label} (MO {mo_i + 1}, {e_ev:.2f} eV)", color="#f8fafc", fontsize=13, fontweight="bold", pad=2)

    fig.suptitle(f"GFN2-xTB Frontier Orbitals: {smiles}", color="#38bdf8", fontsize=15, fontweight="bold", y=0.96)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.88, bottom=0.02, wspace=0.04)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=200, facecolor="#0f172a")
    plt.close(fig)
    return str(out_png.resolve())


def run_xtb(
    smiles: str,
    opt: bool = True,
    charge: int = 0,
    uhf: int = 0,
    solvent: str | None = None,
    out_xyz: str | None = None,
    orbitals_out: str | None = None,
) -> dict:
    xtb_bin = _find_xtb()
    xyz_text = _smiles_to_xyz(smiles)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        in_xyz = tmp_dir / "input.xyz"
        in_xyz.write_text(xyz_text, encoding="utf-8")

        cmd = [xtb_bin, str(in_xyz), "--gfn", "2", "--chrg", str(charge), "--uhf", str(uhf)]
        if opt:
            cmd.append("--opt")
        if solvent:
            cmd.extend(["--alpb", solvent])
        if orbitals_out:
            cmd.append("--molden")

        proc = subprocess.run(cmd, cwd=tmp_dir, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"xtb failed (exit {proc.returncode}):\n{proc.stderr or proc.stdout}")

        stdout = proc.stdout
        total_energy = None
        homo_lumo_gap = None
        dipole_debye = None

        if m := re.search(r"TOTAL ENERGY\s+([-\d.]+)\s+Eh", stdout):
            total_energy = float(m.group(1))
        if m := re.search(r"HOMO-LUMO GAP\s+([-\d.]+)\s+eV", stdout):
            homo_lumo_gap = float(m.group(1))
        if m := re.search(r"molecular dipole:.*?full:\s+[-\d.]+\s+[-\d.]+\s+[-\d.]+\s+([-\d.]+)", stdout, re.S):
            dipole_debye = float(m.group(1))

        opt_xyz_path = tmp_dir / "xtbopt.xyz"
        saved_xyz = None
        if out_xyz and opt_xyz_path.is_file():
            dest = Path(out_xyz).resolve()
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(opt_xyz_path.read_text(encoding="utf-8"), encoding="utf-8")
            saved_xyz = str(dest)

        saved_orbitals = None
        molden_path = tmp_dir / "molden.input"
        if orbitals_out and molden_path.is_file():
            saved_orbitals = _render_orbitals_png(molden_path, Path(orbitals_out), smiles)

        return {
            "smiles": smiles,
            "method": "GFN2-xTB",
            "optimized": opt and opt_xyz_path.is_file(),
            "solvent": solvent,
            "total_energy_eh": total_energy,
            "homo_lumo_gap_ev": homo_lumo_gap,
            "dipole_debye": dipole_debye,
            "optimized_xyz": saved_xyz,
            "orbitals_png": saved_orbitals,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="GFN2-xTB helper for reaction-draw")
    parser.add_argument("smiles", help="Molecule SMILES")
    parser.add_argument("--no-opt", action="store_true", help="Single-point energy only (skip geometry optimization)")
    parser.add_argument("--charge", type=int, default=0, help="Molecular charge (default: 0)")
    parser.add_argument("--uhf", type=int, default=0, help="Unpaired electrons (default: 0)")
    parser.add_argument("--solvent", default=None, help="Implicit ALPB solvent (e.g. water, ethanol, dmso)")
    parser.add_argument("-o", "--out-xyz", default=None, help="Optional path to save optimized .xyz")
    parser.add_argument("--orbitals-out", default=None, help="Optional path to render 3D HOMO/LUMO orbitals PNG")
    args = parser.parse_args()

    res = run_xtb(
        smiles=args.smiles,
        opt=not args.no_opt,
        charge=args.charge,
        uhf=args.uhf,
        solvent=args.solvent,
        out_xyz=args.out_xyz,
        orbitals_out=args.orbitals_out,
    )
    if res.get("orbitals_png"):
        print(f"MEDIA:{res['orbitals_png']}")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
