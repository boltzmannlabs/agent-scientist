import {getTheme} from './theme.mjs';
// Presentation only: no dataset transformations or experiment-name inference.
export const LINE_PATTERNS = {
  solid: [], dashed: [6, 3], dotted: [1, 3], 'dash-dot': [6, 3, 1, 3],
  'long-dash': [10, 4], 'dash-dot-dot': [6, 3, 1, 3, 1, 3],
};
export const TRACE_PALETTES = {
  specdeck: ['#171717', '#0f766e', '#315ba8', '#a65b18', '#784a94', '#b13f58', '#667638'],
  monochrome: ['#171717'],
  // Dark/mid Plasma samples remain visible as thin lines on white.
  plasma: ["#0d0887","#5901a5","#9511a1","#c43e7f","#e66c5c","#fba139"],
};
// Plasma colour data by Nathaniel J. Smith and Stefan van der Walt (CC0),
// sampled from Matplotlib's 256-entry plasma colormap; no runtime dependency.
const PLASMA = ["#0d0887","#100788","#130789","#16078a","#19068c","#1b068d","#1d068e","#20068f","#220690","#240691","#260591","#280592","#2a0593","#2c0594","#2e0595","#2f0596","#310597","#330597","#350498","#370499","#38049a","#3a049a","#3c049b","#3e049c","#3f049c","#41049d","#43039e","#44039e","#46039f","#48039f","#4903a0","#4b03a1","#4c02a1","#4e02a2","#5002a2","#5102a3","#5302a3","#5502a4","#5601a4","#5801a4","#5901a5","#5b01a5","#5c01a6","#5e01a6","#6001a6","#6100a7","#6300a7","#6400a7","#6600a7","#6700a8","#6900a8","#6a00a8","#6c00a8","#6e00a8","#6f00a8","#7100a8","#7201a8","#7401a8","#7501a8","#7701a8","#7801a8","#7a02a8","#7b02a8","#7d03a8","#7e03a8","#8004a8","#8104a7","#8305a7","#8405a7","#8606a6","#8707a6","#8808a6","#8a09a5","#8b0aa5","#8d0ba5","#8e0ca4","#8f0da4","#910ea3","#920fa3","#9410a2","#9511a1","#9613a1","#9814a0","#99159f","#9a169f","#9c179e","#9d189d","#9e199d","#a01a9c","#a11b9b","#a21d9a","#a31e9a","#a51f99","#a62098","#a72197","#a82296","#aa2395","#ab2494","#ac2694","#ad2793","#ae2892","#b02991","#b12a90","#b22b8f","#b32c8e","#b42e8d","#b52f8c","#b6308b","#b7318a","#b83289","#ba3388","#bb3488","#bc3587","#bd3786","#be3885","#bf3984","#c03a83","#c13b82","#c23c81","#c33d80","#c43e7f","#c5407e","#c6417d","#c7427c","#c8437b","#c9447a","#ca457a","#cb4679","#cc4778","#cc4977","#cd4a76","#ce4b75","#cf4c74","#d04d73","#d14e72","#d24f71","#d35171","#d45270","#d5536f","#d5546e","#d6556d","#d7566c","#d8576b","#d9586a","#da5a6a","#da5b69","#db5c68","#dc5d67","#dd5e66","#de5f65","#de6164","#df6263","#e06363","#e16462","#e26561","#e26660","#e3685f","#e4695e","#e56a5d","#e56b5d","#e66c5c","#e76e5b","#e76f5a","#e87059","#e97158","#e97257","#ea7457","#eb7556","#eb7655","#ec7754","#ed7953","#ed7a52","#ee7b51","#ef7c51","#ef7e50","#f07f4f","#f0804e","#f1814d","#f1834c","#f2844b","#f3854b","#f3874a","#f48849","#f48948","#f58b47","#f58c46","#f68d45","#f68f44","#f79044","#f79143","#f79342","#f89441","#f89540","#f9973f","#f9983e","#f99a3e","#fa9b3d","#fa9c3c","#fa9e3b","#fb9f3a","#fba139","#fba238","#fca338","#fca537","#fca636","#fca835","#fca934","#fdab33","#fdac33","#fdae32","#fdaf31","#fdb130","#fdb22f","#fdb42f","#fdb52e","#feb72d","#feb82c","#feba2c","#febb2b","#febd2a","#febe2a","#fec029","#fdc229","#fdc328","#fdc527","#fdc627","#fdc827","#fdca26","#fdcb26","#fccd25","#fcce25","#fcd025","#fcd225","#fbd324","#fbd524","#fbd724","#fad824","#fada24","#f9dc24","#f9dd25","#f8df25","#f8e125","#f7e225","#f7e425","#f6e626","#f6e826","#f5e926","#f5eb27","#f4ed27","#f3ee27","#f3f027","#f2f227","#f1f426","#f1f525","#f0f724","#f0f921"];
export const COLOR_SCALES = {
  teal: ['#f3faf8', '#d3ebe5', '#9dcbc1', '#5aab9c', '#187f73', '#07554f', '#033f3b'],
  'rose-teal': ['#be123c', '#ffffff', '#0f766e'],
  'purple-green': ['#3d1a78', '#5049cc', '#7bade2', '#ffffff', '#98e8c1', '#26ceaa', '#078d70'],
  plasma: PLASMA,
};
export const HEX_COLOR = /^#[0-9a-fA-F]{6}$/;
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
function check(ok, message) { if (!ok) throw new Error(message); }
function validateStyle(style, label) {
  check(object(style), label + ': expected a style object');
  check(Object.keys(style).every(key => ['color', 'line_style', 'line_width'].includes(key)), label + ': unknown style field');
  check(style.color === undefined || (typeof style.color === 'string' && HEX_COLOR.test(style.color)), label + '.color: use #RRGGBB');
  check(style.line_style === undefined || (typeof style.line_style === 'string' && Object.hasOwn(LINE_PATTERNS, style.line_style)), label + '.line_style: unknown line pattern');
  check(style.line_width === undefined || (Number.isFinite(style.line_width) && style.line_width > 0 && style.line_width <= 10), label + '.line_width: expected > 0 and <= 10 CSS pixels');
}
export function validatePlotStyle(view) {
  const label = view.id, trace = ['line', 'sticks'].includes(view.kind);
  if (view.palette !== undefined) check(trace && typeof view.palette === 'string' && Object.hasOwn(TRACE_PALETTES, view.palette), label + '.palette: use specdeck, monochrome or plasma on line/stick views');
  if (view.color_scale !== undefined) {
    const value = view.color_scale;
    check(view.kind === 'heatmap', label + '.color_scale: requires a heatmap');
    check(typeof value === 'string' ? Object.hasOwn(COLOR_SCALES, value) : Array.isArray(value) && value.length >= 2 && value.length <= 32 && value.every(c => typeof c === 'string' && HEX_COLOR.test(c)), label + '.color_scale: use a named scale or 2–32 #RRGGBB stops');
  }
  if (view.contour_style !== undefined) {
    const value = view.contour_style;
    check(view.kind === 'contour' && object(value), label + '.contour_style: requires a contour style object');
    check(Object.keys(value).every(key => ['positive', 'negative'].includes(key)), label + '.contour_style: use positive and/or negative');
    for (const sign of ['positive', 'negative']) if (value[sign] !== undefined) validateStyle(value[sign], label + '.contour_style.' + sign);
  }
  for (const series of view.series ?? []) if (series?.style !== undefined) {
    check(trace, label + ': series.style requires a line/stick view');
    validateStyle(series.style, label + '.series.style');
  }
}
export function traceStyle(view, index, theme = getTheme()) {
  const name = view.palette ?? 'specdeck';
  const palette = theme.mode === 'dark' && name !== 'plasma'
    ? (name === 'monochrome' ? [theme.ink] : [theme.ink,'#50b8a8','#7b9fdf','#d8a05e','#b38dcc','#df8197','#a5b56e'])
    : TRACE_PALETTES[name];
  const explicit = view.series[index].style ?? {};
  const patterns = view.palette === 'monochrome' ? Object.keys(LINE_PATTERNS) : ['solid'];
  return {
    color: explicit.color ?? palette[index % palette.length],
    dash: LINE_PATTERNS[explicit.line_style ?? patterns[index % patterns.length]],
    width: explicit.line_width ?? 0.85,
  };
}
export function contourStyle(view, level, theme = getTheme()) {
  const explicit = view.contour_style?.[level < 0 ? 'negative' : 'positive'] ?? {};
  return {color: explicit.color ?? (level < 0 ? theme.negative : theme.ink), dash: LINE_PATTERNS[explicit.line_style ?? 'solid'], width: explicit.line_width ?? 0.8};
}
const clamp = value => Math.max(0, Math.min(1, value));
function rgb(hex) {return [1,3,5].map(i => parseInt(hex.slice(i,i+2),16));}
function interpolate(stops, fraction) {
  const p=clamp(fraction)*(stops.length-1), i=Math.min(stops.length-2,Math.floor(p)), t=p-i;
  return stops[i].map((v,c) => v+(stops[i+1][c]-v)*t);
}
// Display-only square-root mapping, including gain and clipping.
export function heatmapScale(view, bounds, gain = 1, theme = getTheme()) {
  const signed = bounds[0] < 0;
  const name = view.color_scale ?? (signed ? 'rose-teal' : 'teal');
  const darkScales = {'rose-teal':['#ed7895',theme.background,'#50b8a8'],
    teal:[theme.background,'#2c615a','#50b8a8','#b1e9d7'],
    'purple-green':['#b5a0ef',theme.background,'#68cba7']};
  const stops = (Array.isArray(name) ? name : (theme.mode === 'dark' && darkScales[name]) || COLOR_SCALES[name]).map(rgb);
  const diverging = ['rose-teal', 'purple-green'].includes(name);
  const limit = Math.max(Math.abs(bounds[0]),Math.abs(bounds[1])) / gain;
  const domain = [signed ? -limit : 0, limit];
  return {
    domain,
    color(value) {
      const t = Math.sqrt(clamp(Math.abs(value) / (limit || 1)));
      const fraction = signed ? 0.5 + Math.sign(value)*t/2 : diverging ? 0.5+t/2 : t;
      return interpolate(stops, fraction);
    },
  };
}
