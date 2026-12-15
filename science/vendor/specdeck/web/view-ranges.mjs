import { displayValue } from './series-display.mjs';
import { forward } from './geometry.mjs';

export function validRange(range) {
  return Array.isArray(range) && range.length === 2 && range.every(Number.isFinite)
    && range[0] < range[1] && Number.isFinite(range[1] - range[0]);
}

export function validateViewRange(range, axis, view, datasets) {
  if (!validRange(range)) throw new Error('Axis ranges must be finite increasing pairs');
  if (view[axis]?.scale === 'log' && !(range[0] > 0 && Math.log10(range[0]) < Math.log10(range[1])))
    throw new Error('Logarithmic bounds must be positive with distinct endpoints');
  const spans = view.series.map(s => {
    const dataset = datasets.find(d => d.id === s.dataset_id);
    return dataset.bounds[axis].map(value => displayValue(value, axis, s.display));
  });
  if (!(range[1] >= Math.min(...spans.map(s => s[0])) && range[0] <= Math.max(...spans.map(s => s[1]))))
    throw new Error('Axis ranges must intersect the displayed data');
}

// Authored framing is separate from the full extent used for navigation.
export function initialWindow(view, full) {
  return Object.fromEntries(['x', 'y'].map(axis => [axis, view[axis]?.range
    ? view[axis].range.map(value => forward(value, view[axis].scale))
    : [...full[axis]]]));
}

// Coordinates and window bounds are in the same transformed display space.
// Reveal an off-screen annotation by panning only; visible evidence stays still.
export function revealWindow(current, coordinates, axes) {
  const positions = axes.filter(axis => coordinates[axis]?.length).map(axis => ({
    axis, center: (Math.min(...coordinates[axis]) + Math.max(...coordinates[axis])) / 2,
  }));
  if (positions.every(({axis, center}) => center >= current[axis][0] && center <= current[axis][1]))
    return current;
  const next = {...current};
  for (const {axis, center} of positions) {
    const halfWidth = (current[axis][1] - current[axis][0]) / 2;
    next[axis] = [center - halfWidth, center + halfWidth];
  }
  return next;
}
