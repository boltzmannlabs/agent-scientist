const NS = 'http://www.w3.org/2000/svg';
let sequence = 0;
const node = (tag, attrs) => {
  const element = document.createElementNS(NS, tag);
  for (const [name, value] of Object.entries(attrs)) element.setAttribute(name, value);
  return element;
};

// Equally wound discs and gently tapered bridges form one nonzero-filled silhouette, so joins
// never accumulate opacity. Only visible atoms participate in a 2D depiction.
export function moleculeHighlightPath(atoms, bonds, radius = 10) {
  const positions = new Map(atoms.map(atom => [atom.id, atom]));
  const paths = atoms.map(({x, y}) =>
    `M ${x + radius} ${y} a ${radius} ${radius} 0 1 0 ${-2 * radius} 0 a ${radius} ${radius} 0 1 0 ${2 * radius} 0 Z`);
  for (const bond of bonds) {
    const [a, b] = bond.atoms.map(id => positions.get(id));
    if (!a || !b) continue;
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    if (length <= radius) continue;
    const ux = (b.x - a.x) / length, uy = (b.y - a.y) / length;
    const point = (along, across) => `${a.x + ux * along - uy * across} ${a.y + uy * along + ux * across}`;
    // Meet each atom circle tangentially, only eight degrees from its widest
    // point. This keeps the bridge almost full-width with a slight inward bow.
    const angle = 82 * Math.PI / 180;
    const offset = radius * Math.cos(angle), height = radius * Math.sin(angle);
    const handle = Math.min((length - 2 * offset) / 3, radius);
    const dx = handle * Math.sin(angle), dy = handle * Math.cos(angle);
    paths.push(`M ${point(offset, height)} C ${point(offset + dx, height - dy)} ${point(length - offset - dx, height - dy)} ${point(length - offset, height)} L ${point(length - offset, -height)} C ${point(length - offset - dx, -height + dy)} ${point(offset + dx, -height + dy)} ${point(offset, -height)} Z`);
  }
  return paths.join(' ');
}

export function createMoleculeHighlight(atoms, bonds) {
  const group = node('g', {class: 'whole-molecule-highlight', 'pointer-events': 'none', 'aria-hidden': 'true'});
  if (!atoms.length) return group;
  const d = moleculeHighlightPath(atoms, bonds), id = `molecule-highlight-outline-${++sequence}`;
  const x = Math.min(...atoms.map(a => a.x)) - 12, y = Math.min(...atoms.map(a => a.y)) - 12;
  const bounds = {x, y, width: Math.max(...atoms.map(a => a.x)) + 12 - x, height: Math.max(...atoms.map(a => a.y)) + 12 - y};
  // Cut the entire union out of the outline. This removes internal bridge and
  // circle edges while retaining a crisp vector boundary around the framework.
  const mask = node('mask', {id, maskUnits: 'userSpaceOnUse', ...bounds});
  mask.append(node('rect', {...bounds, fill: 'white'}), node('path', {d, fill: 'black'}));
  const defs = node('defs', {});
  defs.append(mask);
  // The mask removes the inner half of the stroke; double it to retain the
  // same visible 1.2-unit outline as an individual atom circle.
  group.append(defs,
    node('path', {d, fill: '#0f766e', 'fill-opacity': 4 / 15}),
    node('path', {d, fill: 'none', stroke: '#0f766e', 'stroke-width': 2.4, mask: `url(#${id})`}));
  return group;
}
