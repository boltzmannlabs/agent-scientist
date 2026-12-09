"""Small molecules for the stage: 2D structure drawings, 3D conformers and per-atom colours.

Everything is deterministic (fixed seeds), so a video renders the same way twice. RDKit does the
chemistry: SMILES are parsed, laid out in 2D, embedded in 3D and optimised.
"""
from __future__ import annotations

import base64
import re
from typing import Any

ACCENT = (0.22, 0.55, 0.98)      # the highlighted atoms (distinct from RDKit's nitrogen blue)
ACCENT_2D = '#388cfa'
MUTED = (0.56, 0.60, 0.68)       # everything that is not highlighted
INK = '#dce4f0'                   # bonds and carbon in 2D drawings
ELEMENT = {                      # 3D colours by element
    'C': (0.80, 0.83, 0.88), 'N': (0.40, 0.66, 1.00), 'O': (1.00, 0.47, 0.36), 'H': (0.62, 0.66, 0.74),
    'S': (0.96, 0.82, 0.40), 'F': (0.60, 0.92, 0.60), 'Cl': (0.45, 0.90, 0.50), 'Br': (0.80, 0.47, 0.28),
    'I': (0.85, 0.55, 0.85), 'P': (1.00, 0.65, 0.30), 'B': (0.95, 0.70, 0.60),
}
# RDKit's default heteroatom colours are too dark for the stage, so they are replaced in the SVG.
FLAT = {                      # RDKit's heteroatom colours, too dark for the stage, and their replacements
    '#ff0000': '#ff8a73', '#0000ff': '#8fb4ff', '#337ced': '#8fb4ff', '#ffa500': '#f5d066', '#00ff00': '#99e699',
    '#00ffff': '#8fe8e8', '#ff1493': '#d98cd9', '#a52a2a': '#cc7a4d', '#8b6914': '#ffb373',
}


def _rdkit():
    try:
        from rdkit import Chem, RDLogger
        from rdkit.Chem import AllChem, rdDepictor
        from rdkit.Chem.Draw import rdMolDraw2D
    except ImportError as error:  # the environment is built by the pipeline's prepare step
        raise ValueError('RDKit is not installed in the video environment; run prepare-video') from error
    RDLogger.DisableLog('rdApp.*')
    return Chem, AllChem, rdDepictor, rdMolDraw2D


def parse(smiles: str):
    """The molecule behind a SMILES, or a plain error naming it."""
    Chem, *_ = _rdkit()
    mol = Chem.MolFromSmiles(smiles)
    if mol is None or not mol.GetNumAtoms():
        raise ValueError(f'{smiles!r} is not a valid SMILES')
    return mol


def _match(mol, smarts: str) -> tuple[list[int], list[int]]:
    """Atoms and bonds of `mol` that a SMARTS pattern covers."""
    Chem, *_ = _rdkit()
    query = Chem.MolFromSmarts(smarts)
    if query is None:
        raise ValueError(f'{smarts!r} is not a valid SMARTS')
    match = mol.GetSubstructMatches(query)
    if not match:
        raise ValueError(f'the highlight {smarts!r} matches nothing in {Chem.MolToSmiles(mol)}')
    atoms = sorted({index for hit in match for index in hit})
    chosen = set(atoms)
    bonds = [bond.GetIdx() for bond in mol.GetBonds() if bond.GetBeginAtomIdx() in chosen and bond.GetEndAtomIdx() in chosen]
    return atoms, bonds


def _accented(match: re.Match) -> str:
    return re.sub(r"#[0-9a-f]{6}", ACCENT_2D, match.group(0), flags=re.IGNORECASE)


def depict(smiles: str, highlight: str | None = None, width: int = 420, height: int = 340) -> str:
    """A 2D skeletal drawing as an SVG data URL, drawn for the dark stage.

    `highlight` is a SMARTS; its atoms and bonds take the accent colour and get a soft glow.
    """
    Chem, _, rdDepictor, rdMolDraw2D = _rdkit()
    mol = parse(smiles)
    rdDepictor.Compute2DCoords(mol)
    drawer = rdMolDraw2D.MolDraw2DSVG(width, height)
    options = drawer.drawOptions()
    options.clearBackground = False
    options.padding = 0.09
    atoms, bonds = ([], []) if not highlight else _match(mol, highlight)
    rdMolDraw2D.PrepareAndDrawMolecule(
        drawer, mol, highlightAtoms=atoms, highlightBonds=bonds,
        highlightAtomColors={index: ACCENT for index in atoms}, highlightBondColors={index: ACCENT for index in bonds})
    drawer.FinishDrawing()
    svg = drawer.GetDrawingText().replace('#000000', INK)
    for dark, light in FLAT.items():
        svg = re.sub(re.escape(dark), light, svg, flags=re.IGNORECASE)
    # RDKit marks every element with its atom and bond index, so the highlighted atoms, their
    # labels and the bonds between them can take the accent colour outright.
    for index in atoms:
        svg = re.sub(r"<[a-z]+[^>]*class='atom-%d'[^>]*>" % index, _accented, svg)
    for index in bonds:
        svg = re.sub(r"<[a-z]+[^>]*class='bond-%d [\s'][^>]*>" % index, _accented, svg)
    return 'data:image/svg+xml;base64,' + base64.b64encode(svg.encode()).decode()


def conformer(smiles: str, hydrogens: bool = False):
    """A molecule with an optimised 3D conformer."""
    Chem, AllChem, _, _ = _rdkit()
    mol = parse(smiles)
    if hydrogens:
        mol = Chem.AddHs(mol)
    params = AllChem.ETKDGv3()
    params.randomSeed = 7
    if AllChem.EmbedMolecule(mol, params) != 0:
        params.useRandomCoords = True
        if AllChem.EmbedMolecule(mol, params) != 0:
            raise ValueError(f'no 3D coordinates could be generated for {smiles!r}')
    try:
        AllChem.MMFFOptimizeMolecule(mol, maxIters=2000)
    except Exception:  # a molecule MMFF cannot parameterise keeps its embedded geometry
        pass
    return mol


def join(first, second: Any, gap: float = 7.0):
    """Two conformers as one object, side by side along x, for showing a pair of reactants."""
    Chem, _, _, _ = _rdkit()
    import numpy
    placed = []
    for sign, mol in ((-1, first), (1, second)):
        copy = Chem.Mol(mol)
        centre = numpy.mean(copy.GetConformer().GetPositions(), axis=0)
        offset = numpy.array([sign * gap, 0.0, 0.0]) - centre
        for atom in copy.GetAtoms():
            position = copy.GetConformer().GetAtomPosition(atom.GetIdx())
            copy.GetConformer().SetAtomPosition(atom.GetIdx(), (position.x + offset[0], position.y + offset[1], position.z + offset[2]))
        placed.append(copy)
    return Chem.CombineMols(*placed)


def block(mol) -> str:
    """An SDF text holding one molecule with its coordinates."""
    Chem, _, _, _ = _rdkit()
    return Chem.MolToMolBlock(mol) + '$$$$\n'


def palettes(mol, highlights: dict[str, str]) -> dict[str, list[list[float]]]:
    """Per-atom colours for every named highlight, plus the plain `cpk` palette.

    In a highlight palette the matched atoms (and their hydrogens) take the accent colour and every
    other atom turns grey. `muted` greys everything out.
    """
    count = mol.GetNumAtoms()
    cpk = [list(ELEMENT.get(atom.GetSymbol(), (0.85, 0.85, 0.9))) for atom in mol.GetAtoms()]
    result = {'cpk': cpk, 'muted': [list(MUTED)] * count}
    for name, smarts in highlights.items():
        atoms, _ = _match(mol, smarts)
        chosen = set(atoms)
        for index in list(atoms):                 # a highlighted heavy atom brings its hydrogens
            for neighbour in mol.GetAtomWithIdx(index).GetNeighbors():
                if neighbour.GetSymbol() == 'H':
                    chosen.add(neighbour.GetIdx())
        result[name] = [list(ACCENT) if index in chosen else list(MUTED) for index in range(count)]
    return result


def focus_points(mol, highlights: dict[str, str]) -> dict[str, list[float]]:
    """The centroid of each named highlight in 3D, for camera targets."""
    import numpy
    points = {}
    for name, smarts in highlights.items():
        atoms, _ = _match(mol, smarts)
        points[name] = [float(value) for value in numpy.mean(mol.GetConformer().GetPositions()[atoms], axis=0)]
    return points


def legend(mol) -> list[dict[str, str]]:
    """Element colour key for the atoms present (hydrogens left out)."""
    items, seen = [], set()
    for atom in mol.GetAtoms():
        symbol = atom.GetSymbol()
        if symbol in seen or symbol == 'H':
            continue
        seen.add(symbol)
        items.append({'label': NAMES.get(symbol, symbol), 'colour': '#%02x%02x%02x' % tuple(round(255 * channel) for channel in ELEMENT.get(symbol, (0.85, 0.85, 0.9)))})
    return items


NAMES = {'C': 'Carbon', 'N': 'Nitrogen', 'O': 'Oxygen', 'S': 'Sulfur', 'F': 'Fluorine', 'Cl': 'Chlorine',
         'Br': 'Bromine', 'I': 'Iodine', 'P': 'Phosphorus', 'B': 'Boron'}
