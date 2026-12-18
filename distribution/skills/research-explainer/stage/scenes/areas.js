// Scene packs for research areas: route, spectrum, tracks, lattice, panel.
// Each renderer is { build(def, key) -> node, frame?(live, layer, t), snapshot?(live) } and draws
// only DOM, SVG or Canvas 2D, every animated property a pure function of t.
(() => {
  'use strict';
  const S = window.SciStage;
  const NS = 'http://www.w3.org/2000/svg';
  const U = S.util;
  const { el, esc, ease, clamp01, lerp } = U;

  const svgEl = (tag, attrs) => {
    const node = document.createElementNS(NS, tag);
    for (const name of Object.keys(attrs || {})) node.setAttribute(name, attrs[name]);
    return node;
  };
  const svgText = (attrs, text) => {
    const node = svgEl('text', attrs);
    node.textContent = text;
    return node;
  };
  // cue times: the id carries the moment, so frame() never guesses
  const cueTimes = () => {
    const map = {};
    for (const cue of (S.state && S.state.cues) || []) map[cue.id] = cue.at;
    return map;
  };
  const progress = (t, at, seconds) => ease.out(clamp01((t - at) / Math.max(0.05, seconds)));

  const css = el('style', '', `
.layer.route, .layer.spectrum, .layer.tracks, .layer.lattice, .layer.panel { font-family: "Noto Sans", "Inter", system-ui, sans-serif; }
.route-svg, .spectrum-svg, .lattice-svg { width: 100%; height: auto; display: block; }
`);
  document.head.appendChild(css);

  /* ---------------------------------------------------------------- route */

  const routeCss = el('style', '', `
.route-svg text { font-family: "Noto Sans", "Inter", system-ui, sans-serif; }
.route-box { fill: rgba(255,255,255,.028); stroke: var(--hair); stroke-width: 1; }
.route-box.target { stroke: rgba(51,140,237,.85); fill: rgba(51,140,237,.06); }
.route-label { fill: var(--ink-2); font-size: 22px; }
.route-label.target { fill: var(--ink); font-weight: 600; }
.route-tag { fill: var(--ink-3); font-size: 20px; letter-spacing: .14em; font-weight: 600; }
.route-tag.rejected { fill: rgba(254,107,166,.75); }
.route-edge { stroke: rgba(233,238,246,.38); stroke-width: 1.5; }
.route-head { fill: rgba(233,238,246,.5); }
.route-cond { fill: var(--ink-3); font-size: 22px; }
.route-chip { fill: rgba(156,199,245,.1); stroke: rgba(156,199,245,.42); stroke-width: 1; }
.route-score { fill: var(--pop); font-size: 22px; font-variant-numeric: tabular-nums; }
.route-branch.rejected { opacity: .36; }
.route-branch.rejected .route-cond { text-decoration: line-through; }
.route-legend { fill: var(--ink-3); font-size: 20px; }
.route-legend .chip { fill: rgba(156,199,245,.5); }
.route-legend .dim { fill: rgba(233,238,246,.25); }
`);
  document.head.appendChild(routeCss);

  const routeCompound = (c) => {
    const w = 210, h = 150;
    const g = svgEl('g', { transform: `translate(${c.x - w / 2},${c.y - h / 2})` });
    const inner = svgEl('g', { 'data-cue': c.cue });
    inner.appendChild(svgEl('rect', { x: 0, y: 0, width: w, height: h, rx: 16, class: 'route-box' }));
    inner.appendChild(svgEl('image', { x: 4, y: 4, width: w - 8, height: h - 8, href: c.image, preserveAspectRatio: 'xMidYMid meet' }));
    inner.appendChild(svgText({ x: w / 2, y: h + 26, 'text-anchor': 'middle', class: 'route-label' }, esc(c.label)));
    g.appendChild(inner);
    return g;
  };

  const routeStep = (s) => {
    const group = svgEl('g', {});
    const mx = (s.x1 + s.x2) / 2, my = (s.y1 + s.y2) / 2;
    const dx = s.x2 - s.x1, dy = s.y2 - s.y1;
    const len = Math.hypot(dx, dy) || 1;
    const px = dy / len, py = -dx / len;                       // unit normal
    const slanted = Math.abs(dy) > 1;
    const line = svgEl('line', { x1: s.x1, y1: s.y1, x2: s.x1, y2: s.y1, class: 'route-edge',
      'data-edge': s.cue, 'data-x1': s.x1, 'data-x2': s.x2, 'data-y1': s.y1, 'data-y2': s.y2,
      'data-at': s.at, opacity: 0 });
    const head = svgEl('path', { class: 'route-head', 'data-head': s.cue, 'data-x1': s.x1,
      'data-x2': s.x2, 'data-y1': s.y1, 'data-y2': s.y2, 'data-at': s.at, opacity: 0 });
    group.appendChild(line);
    group.appendChild(head);
    const cond = svgText(slanted
      ? { x: s.x1 - 12, y: s.y1 - 18, 'text-anchor': 'end', class: 'route-cond', 'data-cue': s.cue }
      : { x: mx, y: s.y1 - 18, 'text-anchor': 'middle', class: 'route-cond', 'data-cue': s.cue }, esc(s.condition));
    group.appendChild(cond);
    const cx = mx + px * 26, cy = my + py * 26;
    const chip = svgEl('g', { transform: `translate(${cx.toFixed(1)},${cy.toFixed(1)})` });
    const inner = svgEl('g', { 'data-cue': s.cue });
    inner.appendChild(svgEl('rect', { x: -42, y: -16, width: 84, height: 32, rx: 16, class: 'route-chip' }));
    inner.appendChild(svgText({ x: 0, y: 6, 'text-anchor': 'middle', class: 'route-score' }, esc(s.score)));
    chip.appendChild(inner);
    group.appendChild(chip);
    return group;
  };

  /* ------------------------------------------------------------- spectrum */

  const spectrumCss = el('style', '', `
.spectrum-svg text { font-family: "Noto Sans", "Inter", system-ui, sans-serif; }
.spec-title { fill: var(--ink-2); font-size: 24px; }
.spec-axis { stroke: var(--hair); stroke-width: 1; }
.spec-tick { stroke: rgba(233,238,246,.22); }
.spec-ticklabel { fill: var(--ink-3); font-size: 22px; font-variant-numeric: tabular-nums; }
.spec-unit { fill: var(--ink-3); font-size: 22px; }
.spec-trace { stroke: var(--pop); stroke-width: 2; fill: none; }
.spec-peakline { stroke: rgba(233,238,246,.3); stroke-width: 1; stroke-dasharray: 2 5; }
.spec-peakdot { fill: var(--accent); }
.spec-peaklabel { fill: var(--pop); font-size: 22px; font-variant-numeric: tabular-nums; }
`);
  document.head.appendChild(spectrumCss);

  S.scenes.spectrum = {
    build(def) {
      const node = el('div', 'layer spectrum');
      const svg = svgEl('svg', { viewBox: '0 0 1544 610', class: 'spectrum-svg', preserveAspectRatio: 'xMidYMid meet' });
      const plot = def.plot, base = def.baseline;
      if (def.title) svg.appendChild(svgText({ x: plot.x - 82, y: 26, class: 'spec-title' }, esc(def.title)));
      svg.appendChild(svgEl('line', { x1: plot.x, y1: base, x2: plot.x + plot.w, y2: base, class: 'spec-axis' }));
      svg.appendChild(svgEl('line', { x1: plot.x, y1: plot.y - 30, x2: plot.x, y2: base, class: 'spec-axis' }));
      for (const [px, label] of def.ticks_x) {
        svg.appendChild(svgEl('line', { x1: px, y1: base, x2: px, y2: base + 7, class: 'spec-tick' }));
        svg.appendChild(svgText({ x: px, y: base + 32, 'text-anchor': 'middle', class: 'spec-ticklabel' }, esc(label)));
      }
      for (const [py, label] of def.ticks_y) {
        svg.appendChild(svgEl('line', { x1: plot.x - 7, y1: py, x2: plot.x, y2: py, class: 'spec-tick' }));
        svg.appendChild(svgText({ x: plot.x - 14, y: py + 8, 'text-anchor': 'end', class: 'spec-ticklabel' }, esc(label)));
      }
      if (def.x_unit) svg.appendChild(svgText({ x: plot.x + plot.w, y: base + 62, 'text-anchor': 'end', class: 'spec-unit' }, esc(def.x_unit)));
      if (def.y_unit) svg.appendChild(svgText({ x: plot.x - 20, y: plot.y - 14, 'text-anchor': 'end', class: 'spec-unit' }, esc(def.y_unit)));
      const d = def.points.map((p, i) => `${i ? 'L' : 'M'} ${p[0]} ${p[1]}`).join(' ');
      svg.appendChild(svgEl('path', { d, class: 'spec-trace', pathLength: 1, 'stroke-dasharray': '1 1',
        'stroke-dashoffset': 1, 'data-trace': def.trace.cue, 'data-at': def.trace.at, 'data-seconds': def.trace.seconds }));
      for (const peak of def.peaks) {
        const g = svgEl('g', {});
        const inner = svgEl('g', { 'data-cue': peak.cue });
        inner.appendChild(svgEl('line', { x1: peak.x, y1: base, x2: peak.x, y2: peak.y - 10, class: 'spec-peakline' }));
        inner.appendChild(svgEl('circle', { cx: peak.x, cy: peak.y, r: 3.5, class: 'spec-peakdot' }));
        const anchor = peak.side === 'left' ? 'end' : peak.side === 'right' ? 'start' : 'middle';
        const dx = peak.side === 'left' ? -10 : peak.side === 'right' ? 10 : 0;
        inner.appendChild(svgText({ x: peak.x + dx, y: peak.y - 18, 'text-anchor': anchor, class: 'spec-peaklabel' }, esc(peak.label)));
        g.appendChild(inner);
        svg.appendChild(g);
      }
      node.appendChild(svg);
      return node;
    },
    frame(live, layer, t) {
      const path = live.node.querySelector('[data-trace]');
      if (!path) return;
      const at = parseFloat(path.dataset.at) || 0;
      const seconds = parseFloat(path.dataset.seconds) || 2;
      const u = progress(t, at, seconds);
      path.setAttribute('stroke-dashoffset', String(1 - u));
    },
  };

  /* --------------------------------------------------------------- tracks */

  const tracksCss = el('style', '', `
.layer.tracks { height: 610px; font-family: "Noto Sans", "Inter", system-ui, sans-serif; }
.tracks-ruler { position: absolute; height: 30px; font-size: 22px; color: var(--ink-3); }
.tracks-ruler i { position: absolute; top: 0; height: 7px; border-left: 1px solid rgba(233,238,246,.25); font-style: normal; }
.tracks-ruler i b { position: absolute; top: 9px; left: 0; transform: translateX(-50%); font-weight: 400; font-style: normal; white-space: nowrap; }
.tracks-unit { position: absolute; font-size: 22px; color: var(--ink-3); text-align: right; }
.tracks-label { position: absolute; width: 224px; font-size: 22px; color: var(--ink-2); }
.tracks .segment { position: absolute; height: 42px; border-radius: 9px; border: 1px solid; box-sizing: border-box; overflow: hidden; }
.tracks .segment span { position: absolute; left: 12px; top: 8px; font-size: 22px; color: #e9eef6; white-space: nowrap; }
.tracks .segment.kind-gene { background: rgba(51,140,237,.3); border-color: rgba(51,140,237,.75); }
.tracks .segment.kind-exon { background: rgba(156,199,245,.2); border-color: rgba(156,199,245,.55); }
.tracks .segment.kind-repeat { background: rgba(143,160,184,.14); border-color: rgba(143,160,184,.45); border-style: dashed; }
.tracks .segment.kind-domain { background: rgba(99,179,146,.18); border-color: rgba(99,179,146,.55); }
.tracks .segment.kind-other { background: rgba(233,238,246,.1); border-color: rgba(233,238,246,.4); }
.tracks .segment.thin span { display: none; }
.tracks-seq { position: absolute; height: 30px; font-family: "Noto Sans Mono", ui-monospace, monospace; font-size: 21px; color: var(--ink-2); }
.tracks-seq i { position: absolute; top: 0; line-height: 30px; font-style: normal; }
.tracks-marker { position: absolute; }
.tracks-marker::before { content: ""; position: absolute; left: -7px; top: 0; border-left: 7px solid transparent; border-right: 7px solid transparent; border-bottom: 13px solid var(--accent); }
.tracks-marker .label { position: absolute; left: 0; top: 17px; transform: translateX(-50%); font-size: 22px; color: var(--ink-2); white-space: nowrap; }
`);
  document.head.appendChild(tracksCss);

  const kindClass = kind => ['gene', 'exon', 'repeat', 'domain'].includes(kind) ? `kind-${kind}` : 'kind-other';
  const niceStep = x => {
    const mag = 10 ** Math.floor(Math.log10(Math.max(1e-9, x)));
    for (const m of [1, 2, 5, 10]) if (x <= m * mag) return m * mag;
    return 10 * mag;
  };
  const tickText = (v, step) => {
    if (step >= 1e6) return `${Math.round(v / 1e6)}M`;
    if (step >= 1000) return `${Math.round(v / 1000)}k`;
    return `${Math.round(v * 10) / 10}`;
  };

  S.scenes.tracks = {
    build(def) {
      const node = el('div', 'layer tracks');
      const lane = def.lane;
      const parts = { segs: [], markers: [] };
      const ruler = el('div', 'tracks-ruler');
      ruler.style.left = `${lane.x}px`; ruler.style.top = '58px'; ruler.style.width = `${lane.w}px`;
      node.appendChild(ruler);
      parts.ruler = ruler;
      if (def.unit) {
        const unit = el('div', 'tracks-unit', esc(def.unit));
        unit.style.left = `${lane.x}px`; unit.style.width = `${lane.w}px`; unit.style.top = '26px';
        node.appendChild(unit);
      }
      for (const track of def.tracks) {
        const label = el('div', 'tracks-label', esc(track.label));
        label.style.left = '88px'; label.style.top = `${track.y + 9}px`;
        node.appendChild(label);
        for (const s of track.segments) {
          const seg = el('div', `segment ${kindClass(s.kind)}`, `<span>${esc(s.name)}</span>`);
          seg.setAttribute('data-cue', s.cue);
          seg.style.top = `${track.y}px`;
          node.appendChild(seg);
          parts.segs.push({ el: seg, start: s.start, end: s.end });
        }
      }
      if (def.sequence && def.sequence.pairs) {
        const seq = el('div', 'tracks-seq');
        seq.style.left = `${lane.x}px`; seq.style.top = `${def.sequence.y}px`; seq.style.width = `${lane.w}px`;
        seq.style.opacity = '0';
        node.appendChild(seq);
        parts.seq = seq;
      }
      for (const m of def.markers) {
        const mk = el('div', 'tracks-marker', `<span class="label">${esc(m.label)}</span>`);
        mk.setAttribute('data-cue', m.cue);
        mk.style.top = `${m.y}px`;
        node.appendChild(mk);
        parts.markers.push({ el: mk, pos: m.pos });
      }
      node._parts = parts;
      return node;
    },
    frame(live, layer, t) {
      const def = live.def, parts = live.node._parts;
      const zoomAt = def.zoom ? def.zoom.at : Infinity;
      const u = ease.inout(clamp01((t - zoomAt) / 0.9));
      const s = lerp(def.window.start, def.zoom ? def.zoom.start : def.window.start, u);
      const e = lerp(def.window.end, def.zoom ? def.zoom.end : def.window.end, u);
      const span = Math.max(1, e - s);
      const lane = def.lane;
      const X = pos => (pos - s) / span * lane.w;
      for (const seg of parts.segs) {
        const left = Math.max(X(seg.start), 0), right = Math.min(X(seg.end), lane.w);
        const visible = seg.end >= s && seg.start <= e && right > left;
        seg.el.style.display = visible ? '' : 'none';
        if (visible) {
          seg.el.style.left = `${(lane.x + left).toFixed(1)}px`;
          seg.el.style.width = `${(right - left).toFixed(1)}px`;
          seg.el.classList.toggle('thin', right - left < 80);
        }
      }
      const step = niceStep(span / 6);
      let html = '';
      for (let v = Math.ceil(s / step) * step; v <= e; v += step) {
        html += `<i style="left:${X(v).toFixed(1)}px"><b>${tickText(v, step)}</b></i>`;
      }
      parts.ruler.innerHTML = html;
      if (parts.seq && def.sequence && def.sequence.pairs) {
        const show = span <= def.sequence.limit;
        parts.seq.style.opacity = show ? String(clamp01((def.sequence.limit - span) / 40)) : '0';
        if (show) {
          let letters = '';
          for (const pair of def.sequence.pairs) {
            if (pair[0] >= s && pair[0] <= e) letters += `<i style="left:${X(pair[0]).toFixed(1)}px">${esc(pair[1])}</i>`;
          }
          parts.seq.innerHTML = letters;
        }
      }
      for (const mk of parts.markers) {
        mk.el.style.display = mk.pos >= s && mk.pos <= e ? '' : 'none';
        mk.el.style.left = `${(lane.x + X(mk.pos)).toFixed(1)}px`;
      }
    },
  };

  /* -------------------------------------------------------------- lattice */

  const latticeCss = el('style', '', `
.lattice-svg text { font-family: "Noto Sans", "Inter", system-ui, sans-serif; }
.lattice-edge { stroke: rgba(233,238,246,.55); stroke-width: 1.3; }
.lattice-legend { position: absolute; font-size: 22px; color: var(--ink-2); white-space: nowrap; }
.lattice-legend i { display: inline-block; width: 15px; height: 15px; border-radius: 50%; margin-right: 12px; vertical-align: -2px; }
.lattice-legend em { color: var(--ink-3); font-style: normal; margin-left: 8px; }
.lattice-info { position: absolute; font-size: 22px; color: var(--ink-3); font-variant-numeric: tabular-nums; white-space: nowrap; }
`);
  document.head.appendChild(latticeCss);

  S.scenes.lattice = {
    build(def) {
      const node = el('div', 'layer lattice');
      const svg = svgEl('svg', { viewBox: '0 0 1544 610', class: 'lattice-svg', preserveAspectRatio: 'xMidYMid meet' });
      const edgesG = svgEl('g', { 'data-cue': def.cell_cue });
      const lines = [];
      for (const pair of def.edges) {
        const line = svgEl('line', { class: 'lattice-edge', 'data-a': pair[0], 'data-b': pair[1] });
        edgesG.appendChild(line);
        lines.push(line);
      }
      svg.appendChild(edgesG);
      const atomsG = svgEl('g', {});
      const atoms = [];
      for (const atom of def.atoms) {
        const c = svgEl('circle', { r: atom.r, fill: atom.fill, 'data-cue': atom.cue,
          stroke: 'rgba(7,11,19,.6)', 'stroke-width': 1 });
        atomsG.appendChild(c);
        atoms.push({ el: c, p: atom.p, r: atom.r });
      }
      svg.appendChild(atomsG);
      node.appendChild(svg);
      node._lattice = { lines, atoms, atomsG };
      const lx = 1180;
      let ly = 250;
      for (const e of def.elements) {
        const row = el('div', 'lattice-legend',
          `<i style="background:${e.colour}"></i><span>${esc(e.symbol)}</span><em>${esc(e.name)}</em>`);
        row.setAttribute('data-cue', e.cue);
        row.style.left = `${lx}px`; row.style.top = `${ly}px`;
        node.appendChild(row);
        ly += 46;
      }
      let iy = ly + 24;
      if (def.info && def.info.length) {
        const block = el('div', 'lattice-info', def.info.map(i => `${esc(i.label)}`).join('<br>'));
        block.setAttribute('data-cue', def.info_cue);
        block.style.left = `${lx}px`; block.style.top = `${iy}px`;
        node.appendChild(block);
      }
      return node;
    },
    frame(live, layer, t) {
      const def = live.def, L = live.node._lattice;
      const theta = def.turn === false ? def.theta0 : def.theta0 + def.omega * t;
      const ct = Math.cos(theta), st = Math.sin(theta);
      const cx0 = def.centre[0], cy0 = def.centre[1], k = def.scale;
      // classic oblique: the cartesian XY plane turns in plane, cartesian Z stands up on screen
      const proj = p => {
        const rx = p[0] * ct - p[1] * st;
        const ry = p[0] * st + p[1] * ct;
        return { x: cx0 + k * rx, y: cy0 - k * (0.92 * p[2] - 0.45 * ry), z: ry };
      };
      for (const line of L.lines) {
        const a = proj(def.corners[+line.dataset.a]), b = proj(def.corners[+line.dataset.b]);
        line.setAttribute('x1', a.x.toFixed(1)); line.setAttribute('y1', a.y.toFixed(1));
        line.setAttribute('x2', b.x.toFixed(1)); line.setAttribute('y2', b.y.toFixed(1));
      }
      const span = 2 * (def.z_radius || 1);
      const order = L.atoms.map(a => ({ a, q: proj(a.p) })).sort((u, v) => u.q.z - v.q.z);
      for (const item of order) {
        const zn = clamp01(0.5 + item.q.z / span);
        item.a.el.setAttribute('cx', item.q.x.toFixed(1));
        item.a.el.setAttribute('cy', item.q.y.toFixed(1));
        item.a.el.setAttribute('r', (item.a.r * (0.78 + 0.28 * zn)).toFixed(1));
        item.a.el.setAttribute('fill-opacity', (0.42 + 0.58 * zn).toFixed(2));
        L.atomsG.appendChild(item.a.el);                       // painter's order: far atoms first
      }
    },
  };

  /* ---------------------------------------------------------------- panel */

  const panelCss = el('style', '', `
.panel-fig { position: absolute; border: 1px solid var(--hair); border-radius: 6px; overflow: hidden; background: #05080f; }
.panel-fig img { width: 100%; height: 100%; display: block; }
.panel-caption { position: absolute; font-size: 22px; color: var(--ink-2); text-align: center; white-space: nowrap; }
.panel-scale { position: absolute; }
.panel-scale i { display: block; height: 4px; background: rgba(255,255,255,.92); box-shadow: 0 1px 6px rgba(0,0,0,.75); }
.panel-scale span { display: block; margin-top: 7px; font-size: 22px; color: #fff; text-shadow: 0 1px 8px rgba(0,0,0,.85); }
.panel-rect { position: absolute; border: 1.5px solid var(--accent); border-radius: 2px; box-shadow: 0 0 0 1px rgba(7,11,19,.5); }
.panel-zoom { position: absolute; border: 1px solid rgba(233,238,246,.5); border-radius: 4px; background-repeat: no-repeat;
  box-shadow: 0 8px 30px rgba(0,0,0,.55); }
`);
  document.head.appendChild(panelCss);

  S.scenes.panel = {
    build(def) {
      const node = el('div', 'layer panel');
      for (const f of def.figures) {
        const fig = el('div', 'panel-fig', `<img src="${f.src}" alt="" draggable="false">`);
        fig.setAttribute('data-cue', f.cue);
        fig.style.left = `${f.display.x}px`; fig.style.top = `${f.display.y}px`;
        fig.style.width = `${f.display.w}px`; fig.style.height = `${f.display.h}px`;
        node.appendChild(fig);
        if (f.caption) {
          const cap = el('div', 'panel-caption', esc(f.caption));
          cap.setAttribute('data-cue', f.cue);
          cap.style.left = `${f.display.x - 60}px`; cap.style.top = `${f.display.y + f.display.h + 16}px`;
          cap.style.width = `${f.display.w + 120}px`;
          node.appendChild(cap);
        }
        if (f.scale) {
          const bar = el('div', 'panel-scale', `<i style="width:${f.scale.px}px"></i><span>${esc(f.scale.label)}</span>`);
          bar.setAttribute('data-cue', f.scale.cue);
          bar.style.left = `${f.display.x + 18}px`; bar.style.top = `${f.display.y + f.display.h - 52}px`;
          node.appendChild(bar);
        }
        if (f.zoom) {
          const rect = el('div', 'panel-rect');
          rect.setAttribute('data-cue', f.zoom.cue);
          rect.style.left = `${f.zoom.rect.x}px`; rect.style.top = `${f.zoom.rect.y}px`;
          rect.style.width = `${f.zoom.rect.w}px`; rect.style.height = `${f.zoom.rect.h}px`;
          node.appendChild(rect);
          const inset = el('div', 'panel-zoom');
          inset.setAttribute('data-cue', f.zoom.cue);
          inset.style.left = `${f.zoom.x}px`; inset.style.top = `${f.zoom.y}px`;
          inset.style.width = `${f.zoom.size}px`; inset.style.height = `${f.zoom.inset_h}px`;
          inset.style.backgroundImage = `url("${f.zoom.src}")`;
          inset.style.backgroundSize = f.zoom.bg_size;
          inset.style.backgroundPosition = f.zoom.bg_pos;
          node.appendChild(inset);
        }
      }
      return node;
    },
  };

  const routeLegend = (def) => {
    const g = svgEl('g', { transform: 'translate(50,600)' });
    g.appendChild(svgEl('rect', { x: 0, y: -14, width: 84, height: 22, rx: 11, class: 'route-chip' }));
    g.appendChild(svgText({ x: 96, y: 2, class: 'route-legend' }, esc(def.legend[0])));
    const x = 96 + def.legend[0].length * 10.4 + 44;
    g.appendChild(svgEl('line', { x1: x, y1: -3, x2: x + 56, y2: -3, class: 'route-edge' }));
    g.appendChild(svgEl('path', { d: `M ${x} -3 l 13 -5.5 l 0 11 Z`, class: 'route-head' }));
    g.appendChild(svgText({ x: x + 68, y: 2, class: 'route-legend' }, esc(def.legend[1])));
    return g;
  };

  S.scenes.route = {
    build(def) {
      const node = el('div', 'layer route');
      const svg = svgEl('svg', { viewBox: `0 0 1544 610`, class: 'route-svg', preserveAspectRatio: 'xMidYMid meet' });
      const target = def.target;
      const tg = svgEl('g', { transform: `translate(${target.x},${target.y})` });
      const inner = svgEl('g', { 'data-cue': target.cue });
      inner.appendChild(svgEl('rect', { x: 0, y: 0, width: 220, height: 170, rx: 18, class: 'route-box target' }));
      inner.appendChild(svgEl('image', { x: 10, y: 5, width: 200, height: 160, href: target.image, preserveAspectRatio: 'xMidYMid meet' }));
      inner.appendChild(svgText({ x: 110, y: 198, 'text-anchor': 'middle', class: 'route-label target' }, esc(target.label)));
      inner.appendChild(svgText({ x: 110, y: -14, 'text-anchor': 'middle', class: 'route-tag' }, 'TARGET'));
      tg.appendChild(inner);
      svg.appendChild(tg);
      for (const route of def.routes) {
        const branch = svgEl('g', { class: route.rejected ? 'route-branch rejected' : 'route-branch' });
        const first = route.compounds.length ? route.compounds[0] : null;
        branch.appendChild(svgText({ x: first ? first.x : 1330, y: route.y - 96, 'text-anchor': 'middle',
          class: `route-tag${route.rejected ? ' rejected' : ''}` },
          esc(route.label + (route.rejected ? '  ·  REJECTED' : ''))));
        for (const s of route.steps) branch.appendChild(routeStep(s));
        for (const c of route.compounds) branch.appendChild(routeCompound(c));
        svg.appendChild(branch);
      }
      svg.appendChild(routeLegend(def));
      node.appendChild(svg);
      return node;
    },
    frame(live, layer, t) {
      const at = cueTimes();
      for (const line of live.node.querySelectorAll('[data-edge]')) {
        const start = parseFloat(line.dataset.at) || at[line.dataset.edge] || 0;
        const u = progress(t, start, 0.55);
        const x1 = parseFloat(line.dataset.x1), x2 = parseFloat(line.dataset.x2);
        const y1 = parseFloat(line.dataset.y1), y2 = parseFloat(line.dataset.y2);
        line.setAttribute('x2', lerp(x1, x2, u).toFixed(1));
        line.setAttribute('y2', lerp(y1, y2, u).toFixed(1));
        line.setAttribute('opacity', u > 0 ? '1' : '0');
      }
      for (const head of live.node.querySelectorAll('[data-head]')) {
        const start = parseFloat(head.dataset.at) || at[head.dataset.head] || 0;
        const u = progress(t, start, 0.55);
        const x1 = parseFloat(head.dataset.x1), x2 = parseFloat(head.dataset.x2);
        const y1 = parseFloat(head.dataset.y1), y2 = parseFloat(head.dataset.y2);
        const tipX = lerp(x1, x2, u), tipY = lerp(y1, y2, u);
        const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy) || 1;
        const ux = dx / len, uy = dy / len;
        const bx = tipX - 15 * ux, by = tipY - 15 * uy;
        const px = -uy, py = ux;
        head.setAttribute('d', `M ${tipX.toFixed(1)} ${tipY.toFixed(1)} L ${(bx + 6.5 * px).toFixed(1)} ${(by + 6.5 * py).toFixed(1)} L ${(bx - 6.5 * px).toFixed(1)} ${(by - 6.5 * py).toFixed(1)} Z`);
        head.setAttribute('opacity', u > 0 ? '1' : '0');
      }
    },
  };
})();
