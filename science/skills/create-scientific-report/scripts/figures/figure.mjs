// Print figures from saved SpecDeck views, for reports built with this skill's Typst template.
// Runs SpecDeck's own plot-drawing code from the plugin against a Canvas-to-SVG recorder at print size: the
// canvas is sized so the viewer's 11 px text prints at PRINT.text, and each figure is composed to a column (90.5 mm)
// or full (187 mm) width. Outside the plot frame (titles, y-axis title, legend) is a print layer. Uses the packaged Node runtime.
//
//   node figure.mjs views EXPORT_DIR      list the plottable views in a SpecDeck report export
//   node figure.mjs FIGURES.json          render every figure listed (see references/figures.md)
import fs from 'node:fs';
import vm from 'node:vm';
import crypto from 'node:crypto';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {PRINT, PRESETS, UNIT, mm, px} from './presets.mjs';
import {textWidth as fontWidth} from './fontmetrics.mjs';
import {assignmentLabels} from './labels.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const VIEWER = path.resolve(HERE, '../../../../web') + '/';
const FONTS = path.resolve(HERE, '../../assets/fonts') + '/';
const PLOTTABLE = ['line', 'sticks', 'contour'];

const g = await import(pathToFileURL(VIEWER + 'geometry.mjs').href), style = await import(pathToFileURL(VIEWER + 'plot-style.mjs').href),
  theme = await import(pathToFileURL(VIEWER + 'theme.mjs').href), series = await import(pathToFileURL(VIEWER + 'series-display.mjs').href),
  integ = await import(pathToFileURL(VIEWER + 'integration.mjs').href), groups = await import(pathToFileURL(VIEWER + 'view-group-model.mjs').href),
  ranges = await import(pathToFileURL(VIEWER + 'view-ranges.mjs').href), presentation = await import(pathToFileURL(path.resolve(HERE, '../../../../src/presentation.mjs')).href);
const app = fs.readFileSync(VIEWER + 'app.mjs', 'utf8');
const between = (a, b) => {
  const start = app.indexOf(a), end = app.indexOf(b, start + a.length);
  if (start < 0 || end < 0) throw Error('Viewer drawing interface changed; update and test the PDF exporter');
  return app.slice(start, end);
};
const fullFunction = name => between('function ' + name + '(', '\nfunction ');
// Exact drawing bodies from the viewer, not rewritten plotting algorithms.
const setup = between('function rect()', 'function fullWindow()') + fullFunction('fullWindow');
const drawing = between('function axes()', 'function heatmap(d)') + between('const integralScaleKey', 'function hitRecord');

const esc = s => String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('"', '&quot;');
// Presentation only: a leading isotope mass in an axis label is set as a superscript (13C → ¹³C).
const SUP = {0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹'};
// Tick labels that the viewer would write as 1.50e+7 print as 1.5, with ×10⁷ moved into the axis title.
const power = n => '×10' + [...String(n)].map(c => c === '-' ? '⁻' : SUP[c]).join('');
function axisPower(values) {
  const max = Math.max(...values.map(Math.abs));
  return max > 1e5 || (max > 0 && max < 0.001) ? Math.floor(Math.log10(max)) : 0;   // where format() switches to e-notation
}
const withPower = (title, e) => !e ? title : /\(([^()]*)\)$/.test(title)
  ? title.replace(/\(([^()]*)\)$/, (_, unit) => !/scaled|unspecified/.test(unit) ? `(${power(e)} ${unit})` : `(${unit}, ${power(e)})`)
  : `${title} (${power(e)})`;
const nucleus = s => s.replace(/^(\d{1,3})([A-Z][a-z]?)(?=\b|\s|$)/, (_, n, el) => [...n].map(d => SUP[d]).join('') + el);

const textWidth = (s, size, weight = 400) => fontWidth(FONTS, s, size, weight);
const text = (s, x, y, size, fill, {anchor = 'start', weight = 400} = {}) =>
  `<text x="${x}" y="${y}" font-family="Inter" font-size="${size}"${weight !== 400 ? ` font-weight="${weight}"` : ''} text-anchor="${anchor}" fill="${fill}">${esc(s)}</text>`;

class Path {constructor() {this.p = [];} moveTo(x, y) {this.p.push(`M${x},${y}`);} lineTo(x, y) {this.p.push(`L${x},${y}`);} closePath() {this.p.push('Z');}}
class Recorder extends Path {
  constructor(id) {
    super(); this.id = id; this.out = []; this.defs = []; this.stack = []; this.suppressed = new Set(); this.relabel = new Map();
    Object.assign(this, {fillStyle: '#000', strokeStyle: '#000', lineWidth: 1, globalAlpha: 1, textAlign: 'left',
      textBaseline: 'alphabetic', font: '11px Inter', transform: '', clipID: '', dash: [], lineCap: 'butt', lineJoin: 'miter'});
  }
  save() {this.stack.push(Object.fromEntries(['fillStyle', 'strokeStyle', 'lineWidth', 'globalAlpha', 'textAlign', 'textBaseline', 'font', 'transform', 'clipID', 'dash', 'lineCap', 'lineJoin', 'clipBounds'].map(k => [k, this[k]])));}
  restore() {Object.assign(this, this.stack.pop());}
  beginPath() {this.p = [];} setLineDash(v) {this.dash = v;}
  translate(x, y) {this.transform += ` translate(${x} ${y})`;} rotate(a) {this.transform += ` rotate(${a * 180 / Math.PI})`;} scale(k) {this.transform += ` scale(${k})`;}
  arc(x, y, r) {this.p.push(`M${x - r},${y}a${r},${r} 0 1 0 ${2 * r},0a${r},${r} 0 1 0 ${-2 * r},0`);}
  rect(x, y, w, h) {this.pendingBounds = [x, y, x + w, y + h]; this.p.push(`M${x},${y}h${w}v${h}h${-w}Z`);}
  attrs() {return `${this.globalAlpha !== 1 ? `opacity="${this.globalAlpha}" ` : ''}${this.transform ? `transform="${this.transform}"` : ''}`;}
  add(s) {this.out.push(this.clipID ? `<g clip-path="url(#${this.clipID})"><g ${this.attrs()}>${s}</g></g>` : `<g ${this.attrs()}>${s}</g>`);}
  stroke(path = this) {
    if (this.suppressedStroke === this.strokeStyle) return;
    let commands = path.p;
    // resvg fails on fully clipped geometry: cut line segments to the clip rectangle first.
    if (this.clipBounds && !this.transform) {
      const [xmin, ymin, xmax, ymax] = this.clipBounds; let prev = null; const clipped = [];
      for (const cmd of commands) {
        const m = cmd.match(/^([ML])([-+.\de]+),([-+.\de]+)$/); if (!m) throw Error('Unexpected path');
        const point = [+m[2], +m[3]];
        if (m[1] === 'L' && prev) {
          const [x, y] = prev, dx = point[0] - x, dy = point[1] - y; let lo = 0, hi = 1, ok = true;
          for (const [p, q] of [[-dx, x - xmin], [dx, xmax - x], [-dy, y - ymin], [dy, ymax - y]]) {
            if (p === 0) {if (q < 0) ok = false;} else {const t = q / p; if (p < 0) lo = Math.max(lo, t); else hi = Math.min(hi, t);}
          }
          if (ok && lo <= hi) clipped.push('M' + (x + lo * dx) + ',' + (y + lo * dy), 'L' + (x + hi * dx) + ',' + (y + hi * dy));
        }
        prev = point;
      }
      commands = clipped.filter((c, i) => !(c[0] === 'M' && i > 0 && clipped[i - 1].slice(1) === c.slice(1)));
      if (!commands.length) return;
    }
    if (this.captureContours) {
      let previous;
      for (const command of commands) {
        const m=command.match(/^([ML])([-+.\de]+),([-+.\de]+)$/);
        if (!m) continue;
        const point=[+m[2],+m[3]];
        if (m[1]==='L' && previous) this.contourSegments.push([...previous,...point]);
        previous=point;
      }
    }
    this.add(`<path d="${commands.join(' ')}" fill="none" stroke="${this.strokeStyle}" stroke-width="${this.lineWidth}" stroke-linecap="${this.lineCap}" stroke-linejoin="${this.lineJoin}"${this.dash.length ? ` stroke-dasharray="${this.dash.join(' ')}"` : ''}/>`);
  }
  fill() {this.add(`<path d="${this.p.join(' ')}" fill="${this.fillStyle}"/>`);}
  fillRect(x, y, w, h) {
    if (this.yTicks && x === this.yTicks.box && h === 14) return;   // in-frame label backing: not needed outside
    this.add(`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${this.fillStyle}"/>`);}
  strokeRect(x, y, w, h) {this.add(`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="none" stroke="${this.strokeStyle}" stroke-width="${this.lineWidth}"/>`);}
  clip() {this.clipBounds = this.pendingBounds; const id = this.id + 'c' + this.defs.length; this.defs.push(`<clipPath id="${id}"><path d="${this.p.join(' ')}"/></clipPath>`); this.clipID = id;}
  measureText(s) {return {width: textWidth(s, 11)};}
  fillText(s, x, y) {
    if (this.suppressed.has(s)) return;   // drawn by the print layer instead
    if (this.yTicks && x === this.yTicks.from && this.textAlign === 'left') {this.textAlign = 'right'; x = this.yTicks.to;}
    const label = this.relabel.get(s) ?? nucleus(s);
    this.add(text(label, x, y, 11, this.fillStyle, {anchor: {center: 'middle', right: 'end'}[this.textAlign] ?? 'start'}).replace('<text ', `<text dominant-baseline="${this.textBaseline === 'middle' ? 'central' : 'auto'}" `));
  }
}

const reports = new Map();
function report(dir) {
  if (!reports.has(dir)) {
    const file = path.join(dir, 'report.json');
    if (!fs.existsSync(file)) throw Error(`No SpecDeck export at ${dir} (expected report.json)`);
    reports.set(dir, {annotations: [], ...JSON.parse(fs.readFileSync(file))});
  }
  return reports.get(dir);
}
function loadSeries(dir, view) {
  const p = report(dir);
  return view.series.map(s => {
    const d = p.datasets.find(d => d.id === s.dataset_id), data = {}, bounds = {};
    if (!d) throw Error('Missing dataset ' + s.dataset_id);
    for (const [key, m] of Object.entries(d.data)) {
      const root = fs.realpathSync(dir), filename = fs.realpathSync(path.resolve(root, m.file));
      const relative = path.relative(root, filename);
      if (relative === '..' || relative.startsWith('..' + path.sep) || path.isAbsolute(relative)) throw Error('Dataset path leaves the exported report');
      const b = fs.readFileSync(filename);
      if (!Number.isSafeInteger(m.length) || m.length < 0 || b.length !== m.length * 8) throw Error('Invalid dataset length: ' + m.file);
      if (crypto.createHash('sha256').update(b).digest('hex') !== m.sha256) throw Error('checksum: ' + m.file);
      data[key] = Array.from({length: m.length}, (_, i) => {const v = b.readDoubleLE(i * 8); return Number.isNaN(v) ? null : v;});
    }
    for (const [key, vals] of Object.entries(data)) {
      let lo = Infinity, hi = -Infinity;
      for (const v of vals) if (v !== null) {lo = Math.min(lo, v); hi = Math.max(hi, v);}
      bounds[key] = [lo, hi];
    }
    return {...d, data, bounds, fingerprint: d.id};
  });
}
const findView = (p, ref) => p.views.find(v => v.id === ref) ?? p.views.find(v => v.title === ref);

// One plot: frame and x axis at widthPt × heightPt. Returns the viewer drawing plus what the print layer places.
function plot(job, widthPt, heightPt, preset, id) {
  const p = report(job.export), found = findView(p, job.view);
  if (!found) throw Error(`No view "${job.view}" in ${job.export}; list them with: node figure.mjs views ${job.export}`);
  if (!PLOTTABLE.includes(found.kind)) throw Error(`View "${job.view}" is a ${found.kind} view; only ${PLOTTABLE.join(', ')} views are plotted`);
  let view = structuredClone(found);
  if (job.series) view.series = job.series;
  if (job.datasets) view.series = job.datasets.map(id => view.series.find(s => s.dataset_id === id) ?? {dataset_id: id});
  // SpecDeck's display defaults, as when it opens the report: ppm and wavenumber axes run high to low, y includes 0.
  view = presentation.resolveView(view, new Map(p.datasets.map(d => [d.id, d])));
  // A window may be written either way round; the axis direction stays the view's.
  const window = r => [Math.min(...r), Math.max(...r)];
  if (job.x) view.x = {...view.x, range: window(job.x)};
  if (job.y) view.y = {...view.y, range: window(job.y)};
  const loaded = loadSeries(job.export, view);
  if (job.normalize) loaded.forEach((d, i) => {
    let max = 0;
    for (let j = 0; j < d.data.x.length; j++) if (d.data.x[j] >= job.normalize[0] && d.data.x[j] <= job.normalize[1]) max = Math.max(max, Math.abs(d.data.y[j] ?? 0));
    view.series[i].display = {y_scale: 1 / max, y_offset: i * (job.offset ?? 0)};
  });
  const w = px(widthPt), h = px(heightPt), ctx = new Recorder(id);
  // observations: false hides the observation diamonds and integral curves, which are drawn from the same records.
  if (job.grid_lines !== undefined && typeof job.grid_lines !== 'boolean') throw Error('grid_lines must be boolean');
  if (job.integrals !== undefined && typeof job.integrals !== 'boolean') throw Error('integrals must be boolean');
  const selected = Array.isArray(job.observations) ? job.observations : null;
  if (job.observations !== undefined && typeof job.observations !== 'boolean' && !selected) throw Error('observations must be boolean or an array of IDs');
  const available = groups.displayedAnnotationsForView(p, view);
  if (selected) {
    if (selected.some(id => typeof id !== 'string') || new Set(selected).size !== selected.length) throw Error('observations must contain distinct string IDs');
    const ids = new Set(available.map(a => a.id));
    const missing = selected.filter(id => !ids.has(id));
    if (missing.length) throw Error('Unknown observation IDs for this panel: ' + missing.join(', '));
  }
  const showObservations = selected !== null || (job.observations ?? view.kind !== 'contour');
  const rows = selected ? available.filter(a => selected.includes(a.id)) : showObservations || job.integrals === true ? available : [];
  const showIntegrals = job.integrals === true && job.observations !== false;
  // contour_scale multiplies the contour levels, as the viewer's threshold control does (below 1 shows weaker peaks).
  const thresholds = new Map(job.contour_scale ? [[view.id, 0.12 * job.contour_scale]] : []);
  const state = {view, session: p, loaded, windows: new Map(), thresholds, contours: new Map(), selected: null,
    integrals: integ.measureIntegrals(p.annotations.filter(a => loaded.some(d => d.id === a.anchor?.dataset_id)), new Map(loaded.map(d => [d.id, d])))};
  const scaled = (fn, base, target) => (...a) => {const s = fn(...a); return {...s, width: s.width * px(target) / base};};
  // axes() asks for x ticks, then y ticks, with a fixed count of 7: use the preset spacing over the frame length
  // instead, and at least three labelled ticks while they stay a reasonable distance apart.
  const tickLengths = [], powers = {x: 0, y: 0};
  let axis;
  const tickCount = (lo, hi, lengthPt, spacing) => {
    let n = Math.max(2, Math.round(lengthPt / spacing));
    while (g.ticks(lo, hi, n).length < 3 && lengthPt / (n + 1) >= spacing * 0.55) n++;
    return n;
  };
  const markerPoints = [];
  const env = {...g, ...series, ...style, ...integ, getTheme: theme.getTheme, state, ctx,
    canvas: {clientWidth: w, clientHeight: h}, isImage: () => false, isGrid: () => view.kind === 'contour',
    cfg: a => view[a] ?? {}, displayedRecords: () => rows, Path2D: Path, initialWindow: ranges.initialWindow,
    // Print metrics, applied to the viewer's own styles.
    traceStyle: scaled(style.traceStyle, 0.85, PRINT.trace),
    contourStyle: scaled(style.contourStyle, 0.8, PRINT.contour),
    drawDiamondMarker(c, point, ...rest) {
      const dataset_id = rest.pop();
      markerPoints.push({...point, dataset_id, radius: px(PRINT.diamond)});
      c.save(); c.translate(point.x, point.y); c.scale(px(PRINT.diamond) / 5.5);
      g.drawDiamondMarker(c, {x: 0, y: 0}, ...rest); c.restore();
    },
    ticks: (lo, hi, count) => {const t = tickLengths.shift(); axis = t?.[0]; return g.ticks(lo, hi, t ? tickCount(lo, hi, t[1], t[2]) : count);},
    format: v => powers[axis] ? g.format(Number((v / 10 ** powers[axis]).toPrecision(6))) : g.format(v)};
  vm.createContext(env);
  vm.runInContext(setup + drawing + '\nlet integralLayout=null,integralSelection=null;', env);
  // The plot frame fills the figure width; tick labels and the x title keep the viewer's 44 px below it.
  const yLabel = vm.runInContext('axisLabel("y")', env);
  ctx.suppressed.add(yLabel);
  vm.runInContext(`for(const s of state.view.series)displays.set(s.dataset_id,s.display);
    state.windows.set(state.view.id,initialWindow(state.view,fullWindow()));`, env);
  // The frame fills the panel; y tick labels move outside it, to the left; the x axis keeps the viewer's 44 px.
  const inset = px(PRINT.frameInset), bottom = px(PRINT.axisSpace), height = h - bottom, win = vm.runInContext('win()', env);
  // The y-axis title runs up the left edge, rotated, beside the tick labels; a long one wraps before its parenthesis.
  const showY = vm.runInContext('isGrid()||(cfg("y").show_ticks??state.loaded[0].axes.y.unit!==null)', env);
  const tickValues = (a, lengthPt) => g.ticks(...win[a], tickCount(...win[a], lengthPt, preset.tickSpacing[a]));
  if (showY && view.y?.scale !== 'log') powers.y = axisPower(tickValues('y', height * UNIT));
  const yText = withPower(job.ylabel ?? nucleus(yLabel), powers.y), cut = yText.indexOf(' (');
  const yLines = !yText ? [] : textWidth(yText, T) <= height * 0.95 || cut < 0 ? [yText] : [yText.slice(0, cut), yText.slice(cut + 1)];
  let left = inset + (yLines.length ? yLines.length * ROW + px(PRINT.tickGap) : 0);
  if (showY) {
    const labels = tickValues('y', height * UNIT).map(v => {axis = 'y'; return env.format(g.inverse(v, view.y?.scale));});
    left += Math.max(...labels.map(s => textWidth(s, 11))) + px(PRINT.tickGap);
    ctx.yTicks = {from: left + 6, box: left + 3, to: left - px(PRINT.tickGap)};
  }
  env.rect = () => ({left, top: 0, width: w - left - inset, height});
  vm.runInContext(`projection=createPlotProjection(rect(),win(),{x:cfg('x'),y:cfg('y')});`, env);
  const r = env.rect(), logFactor = a => view[a]?.scale === 'log' ? 5 / 7 : 1;
  tickLengths.push(['x', r.width * UNIT, preset.tickSpacing.x / logFactor('x')], ['y', r.height * UNIT, preset.tickSpacing.y / logFactor('y')]);
  if (view.x?.scale !== 'log') powers.x = axisPower(tickValues('x', r.width * UNIT));
  const xLabel = vm.runInContext('axisLabel("x")', env);
  if (powers.x || job.xlabel) ctx.relabel.set(xLabel, withPower(job.xlabel ?? nucleus(xLabel), powers.x));
  vm.runInContext(`ctx.fillStyle=getTheme().background;ctx.fillRect(0,0,canvas.clientWidth,canvas.clientHeight);ctx.suppressedStroke=${job.grid_lines === true ? 'null' : 'getTheme().grid'};axes();ctx.suppressedStroke=null;
    ctx.save();ctx.beginPath();ctx.rect(rect().left,rect().top,rect().width,rect().height);ctx.clip();
    ctx.contourSegments=[];ctx.captureContours=isGrid();if(isGrid())grid(state.loaded[0]);else state.loaded.forEach(line);ctx.captureContours=false;ctx.restore();
    ctx.save();ctx.beginPath();ctx.rect(rect().left,rect().top,rect().width,rect().height);ctx.clip();${showIntegrals ? "drawIntegrals(()=>false);" : ""}
    const marker=createAnnotationMarkerLayout(state.loaded,project,rect(),createAnnotationSampleCache(state.loaded,project,projectFor),projectFor);
    for(const row of ${showObservations ? "displayedRecords()" : "[]"}){const point=marker(row.anchor,row.marker);if(Number.isFinite(point.x)&&Number.isFinite(point.y)&&point.x>=rect().left-7&&point.x<=rect().left+rect().width+7&&point.y>=rect().top-7&&point.y<=rect().top+rect().height+7)drawDiamondMarker(ctx,point,row.classification,false,undefined,row.anchor.dataset_id);}
    ctx.restore();`, env);
  // Legend: shown when the viewer would show it; stacked traces are listed top trace first.
  const showLegend = view.series.length > 1 || view.series.some(s => series.hasDisplayTransform(s.display));
  const order = view.series.map((s, i) => i);
  if (view.series.every(s => (s.display?.y_offset ?? 0) >= 0) && view.series.some(s => s.display?.y_offset)) order.sort((a, b) => (view.series[b].display?.y_offset ?? 0) - (view.series[a].display?.y_offset ?? 0));
  const legend = showLegend ? order.map(i => ({label: view.series[i].label || view.series[i].dataset_id, style: env.traceStyle(view, i)})) : [];
  const yTitle = yLines.map((line, i) => {
    const x = inset + ROW * (i + 0.5), y = height / 2;
    return text(line, x, y, T, theme.LIGHT_THEME.label, {anchor: 'middle'}).replace('<text ', `<text dominant-baseline="central" transform="rotate(-90 ${x} ${y})" `);
  }).join('');
  const labelLayer = assignmentLabels(job.labels, {view, loaded, markers: markerPoints, contourSegments: ctx.contourSegments, frame: r, project: vm.runInContext('project', env), projectFor: vm.runInContext('projectFor', env), text, textWidth, size: T, mm: v => px(mm(v))});
  const svg = `<defs>${ctx.defs.join('')}</defs>${ctx.out.join('')}${yTitle}${labelLayer.svg}`;
  if (/NaN|Infinity/.test(svg)) throw Error('Invalid SVG geometry in ' + job.view);
  return {svg, w, h, frameLeft: left, frame: r, legend, view, labels: labelLayer.labels, warnings: labelLayer.warnings, observations: showObservations ? rows.length : 0, grid_lines: job.grid_lines === true, observation_ids: showObservations ? rows.map(a => a.id) : [], integrals: showIntegrals ? state.integrals.size : 0};
}

// Print layer, in viewer px (UNIT pt each).
const T = px(PRINT.text), TITLE = px(PRINT.title), ROW = T * PRINT.rowGap, TROW = TITLE * PRINT.rowGap;
const L = {swatch: px(PRINT.legend.swatch), gap: px(PRINT.legend.swatchGap), item: px(PRINT.legend.itemGap)};
const ink = theme.LIGHT_THEME.ink, label = theme.LIGHT_THEME.label, muted = theme.LIGHT_THEME.muted;
const itemWidth = e => L.swatch + L.gap + textWidth(e.label, T);
// Lay legend items into right-aligned rows no wider than `width`; `first` is the width free on the first row.
function legendRows(items, width, first = width) {
  const rows = [[]]; let used = 0;
  for (const e of items) {
    const need = itemWidth(e) + (rows.at(-1).length ? L.item : 0);
    if (rows.at(-1).length && used + need > (rows.length === 1 ? first : width)) {rows.push([]); used = 0;}
    used += itemWidth(e) + (rows.at(-1).length ? L.item : 0); rows.at(-1).push(e);
  }
  return rows.filter(r => r.length);
}
function drawLegendRow(row, right, y) {
  const out = []; let x = right - row.reduce((s, e, i) => s + itemWidth(e) + (i ? L.item : 0), 0);
  for (const e of row) {
    out.push(`<path d="M${x},${y}h${L.swatch}" stroke="${e.style.color}" stroke-width="${e.style.width}"${e.style.dash.length ? ` stroke-dasharray="${e.style.dash.join(' ')}"` : ''} fill="none"/>`,
      text(e.label, x + L.swatch + L.gap, y, T, muted).replace('<text ', '<text dominant-baseline="central" '));
    x += itemWidth(e) + L.item;
  }
  return out.join('');
}
// Use the same font metrics and trace styles as the outside legend.
function insideLegend(p) {
  if (!p.legend.length) return '';
  const pad = px(4), width = Math.max(...p.legend.map(itemWidth)), height = p.legend.length * ROW;
  if (width + 2 * pad > p.frame.width || height + 2 * pad > p.frame.height) throw Error('Inside legend does not fit; use legend: "panel" or "shared"');
  const right = p.frame.left + p.frame.width - pad, top = p.frame.top + pad;
  return '<g data-pdf-legend="inside">' + '<rect x="' + (right-width-pad/2) + '" y="' + (top-pad/2) + '" width="' + (width+pad) + '" height="' + (height+pad) + '" fill="#ffffff"/>' +
    p.legend.map((e,i) => drawLegendRow([e], right, top + ROW*(i+.5))).join('') + '</g>';
}
// The band above one frame: an optional title on the left, the legend on the right, wrapping as needed.
// With nothing to show it still leaves room for the top y tick label, which is centred on the frame edge.
const rowWidth = row => row.reduce((s, e, i) => s + itemWidth(e) + (i ? L.item : 0), 0);
function band(title, width, legend) {
  const parts = [], tw = title ? title.width + L.item * 1.5 : 0, c0 = (title ? TROW : ROW) / 2;
  let rows = legend.length ? legendRows(legend, width, width - tw) : [];
  const skip = title && rows.length && rowWidth(rows[0]) > width - tw ? 1 : 0;
  if (skip) rows = legendRows(legend, width);
  if (title) parts.push(title.svg(c0));
  rows.forEach((row, i) => parts.push(drawLegendRow(row, width, c0 + (i + skip) * ROW)));
  const used = rows.length ? 2 * c0 + (rows.length + skip - 1) * ROW : title ? TROW : 0;
  return {svg: parts.join(''), height: used ? used + px(PRINT.bandGap) : T * 0.6};
}
// Panel titles. 'none' (the caption names the panel), 'letters' (a, b, … with the title), 'above' or 'inside' the frame.
function panelTitle(mode, p, i) {
  if (mode === 'none' || mode === 'inside' || !p.title) return null;
  const letter = mode === 'letters' ? String.fromCharCode(97 + i) : '';
  const width = (letter ? textWidth(letter, TITLE, 700) + TITLE * 0.6 : 0) + textWidth(p.title, TITLE, PRINT.titleWeight);
  return {width, svg: y => `<text x="0" y="${y}" font-family="Inter" font-size="${TITLE}" dominant-baseline="central" fill="${ink}">` +
    (letter ? `<tspan font-weight="700">${letter}</tspan><tspan dx="${TITLE * 0.6}" font-weight="${PRINT.titleWeight}">${esc(p.title)}</tspan>` : `<tspan font-weight="${PRINT.titleWeight}">${esc(p.title)}</tspan>`) + '</text>'};
}
function insideTitle(p) {
  const x = p.frameLeft + px(2.5), w = textWidth(p.title, TITLE, PRINT.titleWeight);
  return `<rect x="${x - px(1)}" y="${px(1)}" width="${w + px(2)}" height="${TITLE * 1.3}" fill="${theme.LIGHT_THEME.overlay}"/>` +
    text(p.title, x, px(1) + TITLE * 0.65, TITLE, ink, {weight: PRINT.titleWeight}).replace('<text ', '<text dominant-baseline="central" ');
}

// A figure: panels in a row or a column at the preset width. Panel heights are mm, frame + x axis.
function figure(spec, exportDir) {
  const preset = PRESETS[spec.size ?? 'column'];
  if (!preset) throw Error(`${spec.name}: size must be "column" or "full"`);
  const gap = preset.gap, W = preset.width;
  const panels = spec.panels.map(p => ({...p, job: {...p, export: p.export ?? exportDir}}));
  const shares = panels.map(p => p.share ?? 1), total = shares.reduce((a, b) => a + b, 0);
  const row = (spec.layout ?? 'row') === 'row';
  const sized = panels.map((p, i) => ({...p, width: row ? (W - gap * (panels.length - 1)) * shares[i] / total : W,
    height: mm(p.height ?? spec.height ?? preset.height * 25.4 / 72)}));
  const drawn = sized.map((p, i) => {
    const d = plot(p.job, p.width, p.height, preset, `${spec.name.replace(/\W/g, '')}${i}`);
    return {...p, ...d, title: p.title === undefined ? d.view.title : p.title};
  });
  const legendMode = spec.legend ?? 'inside';
  if (!['inside', 'panel', 'shared', 'none'].includes(legendMode)) throw Error('legend must be inside, panel, shared or none');
  const shared = legendMode === 'shared';
  const parts = []; let top = 0;
  if (shared) {
    const rows = legendRows(drawn[0].legend, px(W));
    rows.forEach((r, i) => parts.push(drawLegendRow(r, px(W), ROW / 2 + i * ROW)));
    top = rows.length * ROW + px(PRINT.bandGap);
  }
  const mode = spec.titles ?? (drawn.length > 1 ? 'letters' : 'above');
  const bands = drawn.map((p, i) => band(panelTitle(mode, p, i), p.w, legendMode === 'panel' ? p.legend : []));
  const bandHeight = Math.max(...bands.map(b => b.height));
  let x = 0, y = top;
  drawn.forEach((p, i) => {
    const b = row ? bandHeight : bands[i].height;
    parts.push(`<g transform="translate(${x} ${y})">${bands[i].svg}<g transform="translate(0 ${b})">${p.svg}${legendMode === 'inside' ? insideLegend(p) : ''}${mode === 'inside' && p.title ? insideTitle(p) : ''}</g></g>`);
    if (row) x += p.w + px(gap); else y += b + p.h + px(gap);
  });
  const height = row ? y + bandHeight + Math.max(...drawn.map(p => p.h)) : y - px(gap);
  for (const p of drawn) for (const warning of p.warnings) console.warn(`${spec.name}: ${warning}`);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${(px(W) * UNIT).toFixed(2)}pt" height="${(height * UNIT).toFixed(2)}pt" viewBox="0 0 ${px(W)} ${height}">${parts.join('')}</svg>`;
  return {svg, size: [W, height * UNIT], drawn};
}

function listViews(dir) {
  const p = report(dir);
  for (const v of p.views) if (PLOTTABLE.includes(v.kind)) {
    const d = p.datasets.find(d => d.id === v.series?.[0]?.dataset_id), ax = a => d?.axes?.[a]?.label ?? '?';
    console.log([v.id, v.kind, `${v.series.length} series`, `${ax('x')} / ${ax('y')}`, v.title].join('\t'));
  }
}

function render(listFile, only) {
  const list = JSON.parse(fs.readFileSync(listFile)), base = path.dirname(path.resolve(listFile));
  if (!Array.isArray(list.figures) || !list.figures.length) throw Error('figures must be a nonempty array');
  const names = new Set();
  for (const spec of list.figures) {
    if (typeof spec.name !== 'string' || !/^[A-Za-z0-9_.-]+$/.test(spec.name) || ['.', '..'].includes(spec.name) || names.has(spec.name)) throw Error('Invalid or duplicate figure name: ' + spec.name);
    names.add(spec.name);
    if (spec.height !== undefined && (!Number.isFinite(spec.height) || spec.height <= 0 || spec.height > 1000)) throw Error('Figure height must be between 0 and 1000 mm');
  }
  if (only && !names.has(only)) throw Error('Unknown figure: ' + only);
  const exportDir = path.resolve(base, list.export ?? 'export'), out = path.resolve(base, list.out ?? 'figs');
  fs.mkdirSync(out, {recursive: true});
  const manifest = [];
  for (const spec of list.figures.filter(f => !only || f.name === only)) {
    const {svg, size, drawn} = figure(spec, exportDir);
    const output = path.join(out, spec.name + '.svg');
    if (fs.existsSync(output) && fs.lstatSync(output).isSymbolicLink()) throw Error('Refusing to overwrite a symbolic link: ' + output);
    fs.writeFileSync(output, svg);
    const mmSize = size.map(v => +(v * 25.4 / 72).toFixed(1));
    manifest.push({figure: spec.name, size: spec.size ?? 'column', size_mm: mmSize, panels: drawn.map(p => ({
      export: path.relative(base, p.job.export), view: p.view.id, title: p.view.title, size_mm: [p.width, p.height].map(v => +(v * 25.4 / 72).toFixed(1)),
      window: {x: p.view.x?.range, y: p.view.y?.range}, datasets: p.view.series.map(s => s.dataset_id),
      display: p.view.series.map(s => s.display ?? null), observations: p.observations, grid_lines: p.grid_lines, observation_ids: p.observation_ids, integrals: p.integrals, legend: spec.legend ?? 'inside', labels: p.labels, warnings: p.warnings}))});
    console.log(`${path.relative(process.cwd(), path.join(out, spec.name + '.svg'))}\t${spec.size ?? 'column'}\t${mmSize.join(' × ')} mm`);
  }
  if (!only) fs.writeFileSync(path.join(out, 'figures.manifest.json'), JSON.stringify({
    viewer: crypto.createHash('sha256').update(app).digest('hex'), print: PRINT, sizes: PRESETS, figures: manifest}, null, 2) + '\n');
}

const [command, arg, only] = process.argv.slice(2);
if (command === 'views' && arg) listViews(path.resolve(arg));
else if (command?.endsWith('.json')) render(command, arg);
else {
  console.error('usage: node figure.mjs views EXPORT_DIR\n       node figure.mjs FIGURES.json [FIGURE_NAME]');
  process.exit(2);
}
