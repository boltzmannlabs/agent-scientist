import {schemeMoleculeIDs} from '../web/scheme-contract.mjs';

// Match RDKit's default flagCloseContactsDist (3 drawing pixels). This checks
// 2D atom positions, not physical clashes, bond crossings or chemical validity.
function overlapWarning(molecule, location) {
  const atoms = molecule.atoms.filter(atom => atom.visible);
  const pairs = [];
  let count = 0;
  for (let i = 0; i < atoms.length; i++) {
    for (let j = i + 1; j < atoms.length; j++) {
      if ((atoms[i].x - atoms[j].x) ** 2 + (atoms[i].y - atoms[j].y) ** 2 <= 9) {
        count++;
        if (pairs.length < 8) pairs.push(atoms[i].id + '/' + atoms[j].id);
      }
    }
  }
  if (!count) return null;
  return location + ': 2D drawing has ' + count + ' overlapping atom pair(s): ' +
    pairs.join(', ') + (count > pairs.length ? ' (list truncated)' : '') +
    '. ' + (molecule.depiction ? 'Revise' : 'Supply') +
    ' depiction to separate these atoms, preserving atom IDs and stereochemistry.';
}

// Report only drawings used in 2D displays, including occurrence overrides.
// Deduplicate molecule defaults shared by several views and bound the receipt.
export function depictionWarnings(pkg, views = pkg.views) {
  const drawings = new Map();
  for (const view of views) {
    if (view.kind === 'scheme' && view.items) {
      for (const item of view.items) {
        if (item.kind !== 'molecule' || item.representation === '3d') continue;
        const key = item._drawing ? view.id + '/' + item.id + ' (' + item.molecule_id + ')' : item.molecule_id;
        drawings.set(key, item._drawing ?? pkg.molecules.get(item.molecule_id));
      }
    } else if (view.representation !== '3d') {
      const ids = view.kind === 'scheme' ? schemeMoleculeIDs(view) : view.molecule_ids ?? [...pkg.molecules.keys()];
      for (const id of ids) drawings.set(id, pkg.molecules.get(id));
    }
  }
  const warnings = [];
  for (const [location, molecule] of drawings) {
    const warning = overlapWarning(molecule, location);
    if (warning) warnings.push(warning);
  }
  return warnings.length > 20
    ? [...warnings.slice(0, 20), (warnings.length - 20) + ' additional drawings have overlapping atoms (warnings truncated).']
    : warnings;
}
