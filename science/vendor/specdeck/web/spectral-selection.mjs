// Human selections reference original datasets, never display-transformed values.
export const spectralAnchors = anchor => anchor?.kind === 'regions' ? anchor.anchors : anchor?.dataset_id ? [anchor] : [];
function clippedRange(range, bounds) {
  if (!Array.isArray(range) || range.length !== 2 || !range.every(Number.isFinite)) return null;
  const lo = Math.max(Math.min(...range), bounds[0]);
  const hi = Math.min(Math.max(...range), bounds[1]);
  return lo < hi ? [lo, hi] : null;
}
export function comparisonRegion(datasets, range) {
  const anchors = [];
  for (const dataset of new Map(datasets.map(d => [d.id, d])).values()) {
    if (dataset.kind !== 'trace') continue;
    const x = clippedRange(range, dataset.bounds.x);
    if (x) anchors.push({kind: 'region', dataset_id: dataset.id, coordinates: {x}});
  }
  return anchors.length > 1 ? {kind:'regions', anchors} : anchors[0] ?? null;
}
export function visibleRegion(anchor, datasetIds) {
  if (anchor?.kind !== 'regions') return anchor;
  const anchors = anchor.anchors.filter(a => datasetIds.has(a.dataset_id));
  if (!anchors.length) return null;
  return {kind:'region',dataset_id:anchors[0].dataset_id,coordinates:{x:[
    Math.min(...anchors.map(a=>a.coordinates.x[0])), Math.max(...anchors.map(a=>a.coordinates.x[1])),
  ]}};
}
// Both platforms use the same modifier; AltGraph and OS/browser commands do not.
export function regionModifier(event) {
  return Boolean(event.altKey && !event.ctrlKey && !event.metaKey && !event.getModifierState?.('AltGraph'));
}
export function selectedRegion(datasets, coordinates) {
  if (!datasets.length) return null;
  if (datasets.every(d => d.kind === 'trace')) return comparisonRegion(datasets, coordinates.x);
  const dataset = datasets[0];
  const clipped = {};
  for (const axis of ['x', 'y']) {
    clipped[axis] = clippedRange(coordinates[axis], dataset.bounds[axis]);
    if (!clipped[axis]) return null;
  }
  return {kind: 'region', dataset_id: dataset.id, coordinates: clipped};
}
