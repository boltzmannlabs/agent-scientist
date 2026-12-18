"""Coordinates to compact JSON for the cinema stage.

`build(path, focus)` reads a coordinate file (`.pdb`, `.ent`, `.cif`/`.mmcif` via gemmi, or `.sdf`
via RDKit) and returns the JSON the cinema page builds meshes from:

  protein / nucleic   one smoothed backbone tube per chain (CA atoms, or P for nucleic acids) with
                      an organic radius along it, ligand heavy atoms as spheres with bond
                      cylinders, and the side chains named in `focus` ("A/58") as lit sticks
  small molecule      every heavy atom as a sphere and every bond as a cylinder, a double bond
                      drawn as two thinner cylinders

The JSON stays a few hundred KB at most: coordinates are rounded to 0.01 A and long traces are
decimated to at most `MAX_POINTS` control points per chain. Everything here is deterministic.
"""
from __future__ import annotations

import math
from pathlib import Path

MAX_POINTS = 600        # control points per chain tube
BACKBONE = {'N', 'CA', 'C', 'O', 'OXT', 'P', "O5'", 'C5"', "C4'", "C3'", "O3'", "C2'", "C1'",
            'OP1', 'OP2', 'OP3'}
WATER = {'HOH', 'DOD', 'WAT', 'H2O'}
PHOSPHATE = {'P', 'OP1', 'OP2', 'OP3'}
# element code for the page's per-element tints, and a radius factor on the shared base
CODE = {'C': 0, 'N': 1, 'O': 2, 'S': 3, 'P': 4, 'H': 6, 'F': 7, 'Cl': 8, 'Br': 9, 'I': 10}
FACTOR = {0: 1.0, 1: 1.05, 2: 0.95, 3: 1.45, 4: 1.40, 5: 1.2, 6: 0.72, 7: 0.95, 8: 1.12, 9: 1.22, 10: 1.34}
COVALENT = {'C': 0.76, 'N': 0.71, 'O': 0.66, 'S': 1.05, 'P': 1.07, 'F': 0.57, 'CL': 1.02,
            'BR': 1.20, 'I': 1.39, 'SE': 1.20, 'ZN': 1.22, 'FE': 1.32, 'MG': 1.41, 'CA': 1.76,
            'MN': 1.39, 'CU': 1.32, 'NA': 1.66, 'K': 2.03}
BOND_CAP = 2.30          # no perceived bond longer than this
DOUBLE_SHARE = 0.905     # shorter than this share of the single-bond length reads as a double bond


def _code(element: str) -> int:
    return CODE.get(element.strip().upper().capitalize(), 5) if element else 5


def _radius(element: str) -> float:
    return COVALENT.get(element.strip().upper(), 0.77)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _bump(i: int, n: int) -> float:
    """A smooth, seed-free swell along a chain: the tube thickens and thins organically."""
    return 0.84 + 0.20 * math.sin(i * 0.61) + 0.11 * math.sin(i * 0.173 + 1.7) + 0.06 * math.sin(i * 1.13 + 0.5)


# ------------------------------------------------------------------- gemmi side

def _model(path: Path):
    import gemmi
    structure = gemmi.read_structure(str(path))
    structure.setup_entities()
    return structure[0]


def _perceive(placed: list[tuple[str, list[float]]]) -> list[tuple[int, int, int]]:
    """Bonds among `(element, [xyz])` by distance: order 2 when the pair is far shorter than a
    single bond of those elements."""
    bonds = []
    for a in range(len(placed)):
        ea, pa = placed[a]
        ra = _radius(ea)
        for b in range(a + 1, len(placed)):
            eb, pb = placed[b]
            d = math.dist(pa, pb)
            single = ra + _radius(eb)
            if d <= min(BOND_CAP, single * 1.15 + 0.55):
                bonds.append((a, b, 2 if d < single * DOUBLE_SHARE else 1))
    return bonds


def _offset_for(a: int, b: int, placed, neighbours: dict[int, list]) -> list[float]:
    """A unit vector perpendicular to the a-b bond and in the plane of its neighbours, so a double
    bond can be drawn as two cylinders side by side."""
    import numpy
    pa, pb = numpy.array(placed[a][1], dtype=float), numpy.array(placed[b][1], dtype=float)
    axis = pb - pa
    length = max(1e-9, float(numpy.linalg.norm(axis)))
    axis /= length
    best = None
    for other in neighbours.get(a, []) + neighbours.get(b, []):
        v = numpy.array(other, dtype=float) - pa
        v -= axis * float(v @ axis)
        n = float(numpy.linalg.norm(v))
        if n > 0.25 and (best is None or n > best[0]):
            best = (n, v / n)
    if best is None:                                   # a terminal double bond: any perpendicular
        helper = numpy.array([0.0, 1.0, 0.0]) if abs(axis[1]) < 0.9 else numpy.array([1.0, 0.0, 0.0])
        v = numpy.cross(axis, helper)
        best = (1.0, v / max(1e-9, float(numpy.linalg.norm(v))))
    return [round(float(x), 3) for x in best[1]]


def _protein(model, focus_residues: list[str]) -> dict:
    chains: list[dict] = []
    ligand_residues: list = []
    detail_residues: list = []                 # sugar and base of every nucleic residue
    for chain in model:
        ca: list[list[float]] = []
        phos: list[list[float]] = []
        for residue in chain:
            if residue.het_flag == 'A':
                for atom in residue:
                    name = atom.name.strip()
                    if name == 'CA':
                        ca.append([atom.pos.x, atom.pos.y, atom.pos.z])
                    elif name == 'P':
                        phos.append([atom.pos.x, atom.pos.y, atom.pos.z])
            elif residue.name not in WATER:
                ligand_residues.append(residue)
        if len(ca) < 4 and len(phos) < 4:
            continue
        nuc = len(phos) > len(ca)
        raw = phos if nuc else ca
        step = max(1, math.ceil(len(raw) / MAX_POINTS))
        picked = raw[::step] if step > 1 else raw
        if picked[-1] != raw[-1]:
            picked.append(raw[-1])
        chains.append({'id': chain.name, 'nuc': nuc,
                       'trace': [round(v, 2) for p in picked for v in p],
                       'radii': [round(_bump(i, len(picked)), 3) for i in range(len(picked))]})
        if nuc:
            detail_residues.extend(residue for residue in chain if residue.het_flag == 'A')
    if not chains:
        raise ValueError('no polymer chain with CA or P atoms was found in the file')

    atoms: list[list] = []
    bonds: list[list] = []
    placed: list[tuple[str, list[float]]] = []
    for residue in ligand_residues:
        for atom in residue:
            if atom.element.name and atom.element.name.upper() == 'H':
                continue
            placed.append((atom.element.name, [atom.pos.x, atom.pos.y, atom.pos.z]))
    neighbours: dict[int, list] = {index: [] for index in range(len(placed))}
    guess = _perceive(placed)
    for a, b, _order in guess:                # neighbours give the double-bond its plane
        neighbours[a].append(placed[b][1])
        neighbours[b].append(placed[a][1])
    for index, (element, point) in enumerate(placed):
        atoms.append([round(point[0], 2), round(point[1], 2), round(point[2], 2), 0.0, _code(element)])
    for a, b, order in guess:
        pa, pb = placed[a][1], placed[b][1]
        side = [0.0, 0.0, 0.0] if order == 1 else _offset_for(a, b, placed, neighbours)
        bonds.append([round(pa[0], 2), round(pa[1], 2), round(pa[2], 2),
                      round(pb[0], 2), round(pb[1], 2), round(pb[2], 2), 0.0, order, *side])

    focus_atoms: list[list] = []
    focus_bonds: list[list] = []
    wanted: dict[str, set[int]] = {}
    for name in focus_residues:
        chain, _, number = name.partition('/')
        wanted.setdefault(chain, set()).add(int(number))
    for chain in model:
        numbers = wanted.get(chain.name)
        if not numbers:
            continue
        for residue in chain:
            if residue.seqid.num not in numbers:
                continue
            placed_f = [(atom.element.name, [atom.pos.x, atom.pos.y, atom.pos.z])
                        for atom in residue
                        if atom.element.name and atom.element.name.upper() != 'H'
                        and atom.name.strip() not in BACKBONE]
            base = len(atoms)
            local: list[list] = []
            for element, point in placed_f:
                local.append([round(point[0], 2), round(point[1], 2), round(point[2], 2),
                              0.0, _code(element)])
            for a, b, order in _perceive(placed_f):
                pa, pb = placed_f[a][1], placed_f[b][1]
                side = _offset_for(a, b, placed_f, {}) if order == 2 else [0.0, 0.0, 0.0]
                focus_bonds.append([round(pa[0], 2), round(pa[1], 2), round(pa[2], 2),
                                    round(pb[0], 2), round(pb[1], 2), round(pb[2], 2), 0.0, order, *side])
            focus_atoms.extend(local)

    detail_atoms: list[list] = []
    detail_bonds: list[list] = []
    for residue in detail_residues:            # the sugar-and-base sticks that make a duplex read
        if len(detail_atoms) > 4000:           # as DNA: everything but the phosphate group
            break
        placed_d = [(atom.element.name, [atom.pos.x, atom.pos.y, atom.pos.z]) for atom in residue
                    if atom.element.name and atom.element.name.upper() != 'H'
                    and atom.name.strip() not in PHOSPHATE]
        local = [[round(p[0], 2), round(p[1], 2), round(p[2], 2), 0.0, _code(e)] for e, p in placed_d]
        for a, b, order in _perceive(placed_d):
            pa, pb = placed_d[a][1], placed_d[b][1]
            side = [0.0, 0.0, 0.0] if order == 1 else _offset_for(a, b, placed_d, {})
            detail_bonds.append([round(pa[0], 2), round(pa[1], 2), round(pa[2], 2),
                                 round(pb[0], 2), round(pb[1], 2), round(pb[2], 2), 0.0, order, *side])
        detail_atoms.extend(local)

    points = [p for c in chains for p in zip(c['trace'][0::3], c['trace'][1::3], c['trace'][2::3])]
    centre = [round(sum(p[i] for p in points) / len(points), 2) for i in range(3)] if points else [0.0, 0.0, 0.0]
    extent = max((math.dist(p, centre) for p in points), default=10.0)
    tube = _clamp(extent * 0.05, 0.35, 3.0)
    stick = _clamp(extent * 0.012, 0.10, 0.30)
    ligand_base = _clamp(stick * 3.0, 0.45, 1.40)
    focus_base = stick * 2.8
    for atom in atoms:
        atom[3] = round(ligand_base * FACTOR[atom[4]], 3)
    for atom in focus_atoms:
        atom[3] = round(focus_base * FACTOR[atom[4]], 3)
    for bond in bonds:
        bond[6] = round(stick, 3)
    for bond in focus_bonds:
        bond[6] = round(stick * 1.15, 3)
    for bond in detail_bonds:
        bond[6] = round(stick * 0.85, 3)
    for atom in detail_atoms:
        atom[3] = round(stick * 2.2, 3)
    return {'kind': 'protein', 'centre': centre, 'extent': round(extent, 2),
            'tube': round(tube, 3), 'stick': round(stick, 3),
            'chains': chains, 'atoms': atoms, 'bonds': bonds,
            'focusAtoms': focus_atoms, 'focusBonds': focus_bonds,
            'detailAtoms': detail_atoms, 'detailBonds': detail_bonds}


# ------------------------------------------------------------------- rdkit side

def _small(path: Path, hydrogens: bool = False) -> dict:
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog('rdApp.*')
    mol = next(iter(Chem.SDMolSupplier(str(path), removeHs=not hydrogens, sanitize=True)), None)
    if mol is None or mol.GetNumAtoms() == 0:
        raise ValueError(f'no molecule with coordinates could be read from {path.name}')
    try:
        Chem.Kekulize(mol, clearAromaticFlags=True)
    except Exception:
        pass
    conformer = mol.GetConformer()
    atoms, placed = [], []
    for atom in mol.GetAtoms():
        pos = conformer.GetAtomPosition(atom.GetIdx())
        placed.append((atom.GetSymbol(), [pos.x, pos.y, pos.z]))
    neighbours: dict[int, list] = {i: [] for i in range(len(placed))}
    raw = []
    for bond in mol.GetBonds():
        a, b = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        order = {1: 1, 2: 2, 3: 2}.get(round(float(bond.GetBondTypeAsDouble())), 1)
        raw.append((a, b, order))
        neighbours[a].append(placed[b][1])
        neighbours[b].append(placed[a][1])
    for index, (element, point) in enumerate(placed):
        atoms.append([round(point[0], 2), round(point[1], 2), round(point[2], 2), 0.0, _code(element)])
    bonds = []
    for a, b, order in raw:
        pa, pb = placed[a][1], placed[b][1]
        side = _offset_for(a, b, placed, {}) if order == 2 else [0.0, 0.0, 0.0]
        bonds.append([round(pa[0], 2), round(pa[1], 2), round(pa[2], 2),
                      round(pb[0], 2), round(pb[1], 2), round(pb[2], 2), 0.0, order, *side, a, b])
    centre = [round(sum(p[1][i] for p in placed) / len(placed), 2) for i in range(3)]
    extent = max((math.dist(p[1], centre) for p in placed), default=5.0)
    base = _clamp(extent * 0.115, 0.55, 1.15)
    for atom in atoms:
        atom[3] = round(base * FACTOR[atom[4]], 3)
    for bond in bonds:
        bond[6] = round(base * 0.34, 3)
    return {'kind': 'small', 'centre': centre, 'extent': round(extent, 2),
            'atoms': atoms, 'bonds': bonds}


def build(path, focus=None, hydrogens: bool = False) -> dict:
    """The geometry JSON for one coordinate file. A small molecule keeps its hydrogens when asked."""
    suffix = Path(path).suffix.lower()
    if suffix in {'.pdb', '.ent', '.cif', '.mmcif'}:
        return _protein(_model(Path(path)), list(focus or []))
    if suffix == '.sdf':
        return _small(Path(path), hydrogens)
    raise ValueError(f'{Path(path).name!r} is not a coordinate file this pack reads')
