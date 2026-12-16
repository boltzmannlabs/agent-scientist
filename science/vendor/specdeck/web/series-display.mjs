// Presentation only: datasets and evidence always retain source coordinates.
export function displayValue(value, axis, display) {
  return axis === 'y' ? value * (display?.y_scale ?? 1) + (display?.y_offset ?? 0) : value;
}
export function sourceValue(value, axis, display) {
  return axis === 'y' ? (value - (display?.y_offset ?? 0)) / (display?.y_scale ?? 1) : value;
}
export function hasDisplayTransform(display) {
  return (display?.y_scale ?? 1) !== 1 || (display?.y_offset ?? 0) !== 0;
}
export function seriesProjection(projection, display) {
  return {
    project: (value, axis) => projection.project(displayValue(value, axis, display), axis),
    unproject: (value, axis) => sourceValue(projection.unproject(value, axis), axis, display),
  };
}
export function validateSeriesDisplay(view, datasets) {
  const transformed = view.series.some(series => series.display !== undefined);
  if (!transformed) return;
  const check = (ok, message) => { if (!ok) throw new Error(view.id + ': ' + message); };
  check(['line', 'sticks'].includes(view.kind) && (view.y?.scale ?? 'linear') === 'linear',
    'series display requires a line/stick view with a linear y axis');
  check(new Set(view.series.map(s => s.dataset_id)).size === view.series.length,
    'series display requires distinct datasets so evidence has an unambiguous position');
  for (const series of view.series) {
    const display = series.display;
    if (display === undefined) continue;
    check(display && typeof display === 'object' && !Array.isArray(display), 'series display must be an object');
    check(Object.keys(display).every(key => ['y_scale', 'y_offset'].includes(key)), 'unknown series display field');
    check(display.y_scale === undefined || (Number.isFinite(display.y_scale) && display.y_scale > 0), 'y_scale must be positive and finite');
    check(display.y_offset === undefined || Number.isFinite(display.y_offset), 'y_offset must be finite');
    const bounds = datasets.get(series.dataset_id).bounds.y;
    const mapped = bounds.map(value => displayValue(value, 'y', display));
    check(mapped.every(Number.isFinite) && (bounds[0] === bounds[1] || mapped[1] > mapped[0]),
      'series display collapses or overflows the data range');
  }
}
