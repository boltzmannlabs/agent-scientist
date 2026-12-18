// Scene pack: data charts plotted from the run's own result files (the page half of scenes/data.py).
//
// Four kinds -- line, dot, scatter, matrix -- drawn on one canvas per layer. Everything is a pure
// function of t: the frame fades in just before the first series, traces draw on as their word is
// spoken, points and marks pop in sequence, end labels land when a trace completes. The Python
// side sends every number, the tick labels and the cue times; this file only lays them out.
(() => {
  'use strict';
  const S = window.SciStage;
  const U = S.util;
  const { esc, el, ease, clamp01, lerp } = U;
  const TAU = Math.PI * 2;
  const PANE_W = 1544, PANE_H = 610, SCALE = 2;         // canvas pixels are doubled for crisp hairlines
  const INK = '#e9eef6', INK2 = '#9fabbe', INK3 = '#6f7f99';
  const HAIR = 'rgba(233, 238, 246, 0.12)';
  const SPINE = 'rgba(233, 238, 246, 0.30)';
  const TICK_MARK = 'rgba(233, 238, 246, 0.35)';
  const SHADOW = 'rgba(7, 11, 19, 0.9)';
  const FAMILY = '"Noto Sans", "Inter", system-ui, sans-serif';

  document.head.appendChild(el('style', '', `
    .layer.line, .layer.dot, .layer.scatter, .layer.matrix { font-family: ${FAMILY}; }
    .layer .pane { display: block; width: ${PANE_W}px; height: ${PANE_H}px; }
    .layer .legend { position: absolute; left: 196px; top: 26px; display: flex; flex-direction: column; gap: 13px; }
    .layer .legend .lg { display: flex; align-items: center; gap: 15px; font-size: 24px; color: ${INK2};
      text-shadow: 0 1px 12px rgba(7, 11, 19, 0.9); will-change: transform, opacity; }
    .layer .legend .lg i { width: 30px; height: 3px; border-radius: 2px; flex: none; }
    .layer:is(.line, .dot, .scatter, .matrix) .note { position: absolute; left: 34px; bottom: 0; margin: 0; font-size: 21px; color: ${INK3};
      will-change: transform, opacity; }
    .layer.dot .legend, .layer.matrix .legend { display: none; }
  `));

  const font = (size, weight) => `${weight || 400} ${size}px ${FAMILY}`;

  // A series arrives on its cue the same way the core raises a [data-cue] element, so the drawn
  // trace and its legend label move together.
  function arrive(entry, t) {
    if (!entry || typeof entry.at !== 'number' || !isFinite(entry.at)) return 0;
    return ease.out(clamp01((t - entry.at) / (entry.within || 0.45)));
  }

  function axisAlpha(entries, t) {
    const times = entries.map(e => e.at).filter(a => typeof a === 'number' && isFinite(a));
    if (!times.length) return 0;
    return ease.out(clamp01((t - Math.min(...times) + 0.55) / 0.5));
  }

  const norm = (axis, v) => {
    const lo = axis.log ? Math.log(axis.min) : axis.min;
    const hi = axis.log ? Math.log(axis.max) : axis.max;
    const x = axis.log ? Math.log(Math.max(axis.min, Math.min(axis.max, v))) : v;
    return (x - lo) / Math.max(1e-9, hi - lo);
  };
  const xOf = (axis, rect, v) => rect.x + norm(axis, v) * rect.w;
  const yOf = (axis, rect, v) => rect.y + rect.h - norm(axis, v) * rect.h;

  function plotRect(ctx, def, entries) {
    ctx.font = font(21);
    const axes = def.axes || {};
    const first = entries[0] || {};
    const widest = list => list.reduce((w, s) => Math.max(w, ctx.measureText(String(s)).width), 0);
    let left;
    if (def.type === 'matrix') left = Math.min(260, 52 + widest(first.row_names || []));
    else if (def.type === 'dot') left = Math.min(260, 46 + widest(entries.map(e => e.name)));  // room for the lane labels
    else left = Math.min(260, 100 + widest((axes.y && axes.y.tick_text) || []));
    const top = def.type === 'matrix' ? 92 : (def.title ? 86 : 44);
    const bottom = def.type === 'matrix' ? 46 : 118;
    return { x: left, y: top, w: PANE_W - left - 52, h: PANE_H - top - bottom };
  }

  function pathRound(ctx, x, y, w, h, r) {
    const radius = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.arcTo(x + w, y, x + w, y + h, radius);
    ctx.arcTo(x + w, y + h, x, y + h, radius);
    ctx.arcTo(x, y + h, x, y, radius);
    ctx.arcTo(x, y, x + w, y, radius);
    ctx.closePath();
  }

  // The frame: spines, one or two faint guides, quiet ticks, the axis titles and the optional title.
  function drawFrame(ctx, def, rect, alpha) {
    if (alpha <= 0) return;
    const axes = def.axes || {};
    const x = axes.x, y = axes.y;
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.lineWidth = 1;
    if (y) {                                               // a faint guide just under the top of the frame
      const guides = (y.ticks || []).filter(tick => tick < y.max - 1e-9);
      if (guides.length) {
        ctx.strokeStyle = HAIR;
        ctx.beginPath();
        ctx.moveTo(rect.x, yOf(y, rect, guides[guides.length - 1]));
        ctx.lineTo(rect.x + rect.w, yOf(y, rect, guides[guides.length - 1]));
        ctx.stroke();
      }
    }
    if (x) {
      const guides = (x.ticks || []).filter(tick => tick < x.max - 1e-9 && tick > x.min + 1e-9);
      if (guides.length) {
        ctx.strokeStyle = HAIR;
        ctx.beginPath();
        ctx.moveTo(xOf(x, rect, guides[guides.length - 1]), rect.y);
        ctx.lineTo(xOf(x, rect, guides[guides.length - 1]), rect.y + rect.h);
        ctx.stroke();
      }
    }
    ctx.strokeStyle = SPINE;                               // the spines: left (when there is a y) and bottom
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    if (y) { ctx.moveTo(rect.x, rect.y - 5); ctx.lineTo(rect.x, rect.y + rect.h); }
    else ctx.moveTo(rect.x, rect.y + rect.h);
    ctx.lineTo(rect.x + rect.w + 5, rect.y + rect.h);
    ctx.stroke();
    ctx.font = font(21);
    ctx.fillStyle = INK3;
    ctx.strokeStyle = TICK_MARK;
    ctx.lineWidth = 1;
    for (const tick of (x && x.ticks) || []) {
      const px = xOf(x, rect, tick);
      ctx.beginPath();
      ctx.moveTo(px, rect.y + rect.h);
      ctx.lineTo(px, rect.y + rect.h + 7);
      ctx.stroke();
      ctx.textAlign = 'center';
      ctx.textBaseline = 'alphabetic';
      ctx.fillText(String((x.tick_text)[(x.ticks).indexOf(tick)] ?? tick), px, rect.y + rect.h + 32);
    }
    for (const tick of (y && y.ticks) || []) {
      const py = yOf(y, rect, tick);
      ctx.beginPath();
      ctx.moveTo(rect.x - 7, py);
      ctx.lineTo(rect.x, py);
      ctx.stroke();
      ctx.textAlign = 'right';
      ctx.textBaseline = 'middle';
      ctx.fillText(String((y.tick_text)[(y.ticks).indexOf(tick)] ?? tick), rect.x - 16, py);
    }
    if (x && x.label) {
      ctx.font = font(24);
      ctx.fillStyle = INK2;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'alphabetic';
      ctx.fillText(x.label, rect.x + rect.w / 2, rect.y + rect.h + 70);
    }
    if (y && y.label) {
      ctx.font = font(24);
      ctx.fillStyle = INK2;
      ctx.save();
      ctx.translate(rect.x - 80, rect.y + rect.h / 2);
      ctx.rotate(-Math.PI / 2);
      ctx.textAlign = 'center';
      ctx.textBaseline = 'alphabetic';
      ctx.fillText(y.label, 0, 0);
      ctx.restore();
    }
    if (def.title) {
      ctx.font = font(26);
      ctx.fillStyle = INK2;
      ctx.textAlign = 'left';
      ctx.textBaseline = 'alphabetic';
      ctx.fillText(def.title, rect.x, rect.y - 24);
    }
    ctx.restore();
  }

  // The visible part of a trace after `progress` of its length has been drawn.
  function trail(pixels, progress) {
    const count = pixels.length;
    if (count < 2 || progress >= 1) return pixels;
    let total = 0;
    const reach = [];
    for (let i = 1; i < count; i++) {
      total += Math.hypot(pixels[i][0] - pixels[i - 1][0], pixels[i][1] - pixels[i - 1][1]);
      reach.push(total);
    }
    const target = total * progress;
    for (let i = 0; i < reach.length; i++) {
      if (reach[i] >= target) {
        const before = i ? reach[i - 1] : 0;
        const frac = (target - before) / Math.max(1e-6, reach[i] - before);
        return pixels.slice(0, i + 1).concat([[lerp(pixels[i][0], pixels[i + 1][0], frac),
                                               lerp(pixels[i][1], pixels[i + 1][1], frac)]]);
      }
    }
    return pixels;
  }

  function strokePath(ctx, pixels, colour, width, alpha) {
    ctx.globalAlpha = alpha;
    ctx.strokeStyle = colour;
    ctx.lineWidth = width;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(pixels[0][0], pixels[0][1]);
    for (let i = 1; i < pixels.length; i++) ctx.lineTo(pixels[i][0], pixels[i][1]);
    ctx.stroke();
  }

  function glowDot(ctx, x, y, colour, radius, alpha) {
    ctx.globalAlpha = 0.18 * alpha;
    ctx.fillStyle = colour;
    ctx.beginPath(); ctx.arc(x, y, radius * 2.4, 0, TAU); ctx.fill();
    ctx.globalAlpha = 0.95 * alpha;
    ctx.beginPath(); ctx.arc(x, y, radius, 0, TAU); ctx.fill();
  }

  function drawLine(view) {
    const { ctx, def, entries, alpha, t } = view;
    const rect = plotRect(ctx, def, entries);
    drawFrame(ctx, def, rect, alpha);
    for (const entry of entries) {
      const progress = arrive(entry, t);
      if (!progress || !entry.points || !entry.points.length) continue;
      const pixels = entry.points.map(p => [xOf(def.axes.x, rect, p[0]), yOf(def.axes.y, rect, p[1])]);
      const drawn = trail(pixels, progress);
      strokePath(ctx, drawn, entry.colour, 7, 0.16 * progress);       // the quiet glow under the line
      strokePath(ctx, drawn, entry.colour, 2.2, 0.95);
      const [hx, hy] = drawn[drawn.length - 1];
      if (progress < 1) glowDot(ctx, hx, hy, entry.colour, 4.4, 1);
      else {
        glowDot(ctx, hx, hy, entry.colour, 4.2, 1);
        ctx.globalAlpha = 0.5;
        ctx.strokeStyle = entry.colour;
        ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.arc(hx, hy, 9, 0, TAU); ctx.stroke();
        const fade = clamp01((t - (entry.at + (entry.within || 1.6))) / 0.35);
        if (entry.end_text && fade > 0) {
          ctx.globalAlpha = fade;
          ctx.font = font(22, 600);
          const right = hx > rect.x + rect.w - 96;
          ctx.textAlign = right ? 'right' : 'left';
          ctx.textBaseline = 'middle';
          ctx.shadowColor = SHADOW;
          ctx.shadowBlur = 6;
          ctx.fillStyle = entry.colour;
          ctx.fillText(entry.end_text, hx + (right ? -18 : 18), Math.max(rect.y + 14, hy - 20));
          ctx.shadowBlur = 0;
        }
      }
    }
  }

  function drawScatter(view) {
    const { ctx, def, entries, alpha, t } = view;
    const rect = plotRect(ctx, def, entries);
    drawFrame(ctx, def, rect, alpha);
    if (def.identity && alpha > 0) {                       // the identity line: predicted right on true
      const lo = Math.max(def.axes.x.min, def.axes.y.min), hi = Math.min(def.axes.x.max, def.axes.y.max);
      if (lo < hi) {
        ctx.save();
        ctx.globalAlpha = alpha * 0.75;
        ctx.setLineDash([12, 9]);
        ctx.strokeStyle = 'rgba(233, 238, 246, 0.55)';
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(xOf(def.axes.x, rect, lo), yOf(def.axes.y, rect, lo));
        ctx.lineTo(xOf(def.axes.x, rect, hi), yOf(def.axes.y, rect, hi));
        ctx.stroke();
        ctx.restore();
      }
    }
    for (const entry of entries) {
      if (!arrive(entry, t) || !entry.points) continue;
      const step = Math.min(0.12, (entry.within || 1.3) / (entry.points.length + 1));
      entry.points.forEach((point, i) => {
        const u = ease.out(clamp01((t - (entry.at + i * step)) / 0.3));
        if (u <= 0) return;
        glowDot(ctx, xOf(def.axes.x, rect, point[0]), yOf(def.axes.y, rect, point[1]), entry.colour, 3.2 * u, u);
      });
    }
  }

  function drawDot(view) {
    const { ctx, def, entries, alpha, t } = view;
    const rect = plotRect(ctx, def, entries);
    drawFrame(ctx, { ...def, axes: { x: def.axis, y: null } }, rect, alpha);   // one axis: the bottom one
    const lanes = entries.length || 1;
    entries.forEach((entry, lane) => {
      const shown = arrive(entry, t);
      const y = rect.y + (lane + 0.5) * rect.h / lanes;
      ctx.globalAlpha = 0.6 * alpha;
      ctx.strokeStyle = 'rgba(233, 238, 246, 0.10)';
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(rect.x, y); ctx.lineTo(rect.x + rect.w, y); ctx.stroke();
      if (!shown) return;
      ctx.globalAlpha = shown;
      ctx.font = font(23, 500);
      ctx.fillStyle = INK2;
      ctx.textAlign = 'right';
      ctx.textBaseline = 'middle';
      ctx.fillText(entry.name, rect.x - 22, y);
      const values = entry.values || [];
      const step = Math.min(0.12, (entry.within || 0.9) / (values.length + 1));
      let bestPixel = null;
      values.forEach((value, i) => {
        const u = ease.out(clamp01((t - (entry.at + i * step)) / 0.3));
        if (u <= 0) return;
        const px = xOf(def.axis, rect, value);
        if (entry.best != null && value === entry.best) bestPixel = [px, u];
        glowDot(ctx, px, y, entry.colour, 4.6 * u, u);
      });
      if (bestPixel && shown >= 1) {                       // the best point of the group, ringed and named
        const fade = clamp01((t - (entry.at + values.length * step + 0.1)) / 0.35);
        const [bx] = bestPixel;
        ctx.globalAlpha = fade;
        ctx.strokeStyle = entry.colour;
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(bx, y, 10.5, 0, TAU); ctx.stroke();
        if (entry.best_text) {
          ctx.font = font(22, 600);
          ctx.textAlign = bx > rect.x + rect.w - 96 ? 'right' : 'left';
          ctx.shadowColor = SHADOW;
          ctx.shadowBlur = 6;
          ctx.fillStyle = entry.colour;
          ctx.fillText(entry.best_text, bx + (bx > rect.x + rect.w - 96 ? -22 : 22), y - 22);
          ctx.shadowBlur = 0;
        }
      }
    });
  }

  function drawMatrix(view) {
    const { ctx, def, entries, alpha, t } = view;
    const entry = entries[0] || {};
    const rows = def.row_names || [], columns = def.column_names || [];
    if (!rows.length || !columns.length) return;
    const rect = plotRect(ctx, def, entries);
    const colW = rect.w / columns.length, rowH = rect.h / rows.length;
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.font = font(20);
    ctx.fillStyle = INK3;
    columns.forEach((name, c) => {
      ctx.save();
      ctx.translate(rect.x + (c + 0.5) * colW + 4, rect.y - 12);
      ctx.rotate(-Math.PI / 2);
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(String(name), 0, 0);
      ctx.restore();
    });
    ctx.font = font(21, 500);
    ctx.fillStyle = INK2;
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    rows.forEach((name, r) => ctx.fillText(String(name), rect.x - 20, rect.y + (r + 0.5) * rowH));
    ctx.globalAlpha = alpha * 0.55;                        // the empty slots, as quiet outlines
    ctx.strokeStyle = 'rgba(233, 238, 246, 0.10)';
    ctx.lineWidth = 1;
    const slot = Math.min(Math.min(colW, rowH) - 16, 34);
    for (let r = 0; r < rows.length; r++) {
      for (let c = 0; c < columns.length; c++) {
        pathRound(ctx, rect.x + (c + 0.5) * colW - slot / 2, rect.y + (r + 0.5) * rowH - slot / 2, slot, slot, 5);
        ctx.stroke();
      }
    }
    ctx.restore();
    const marks = entry.marks || [];
    if (!marks.length || !arrive(entry, t)) return;
    const step = (entry.within || 1.2) / marks.length;
    const number = def.scale === 'number';
    const top = number ? Math.max(...marks.map(m => Math.abs(m[2])), 1e-9) : 1;
    marks.forEach((mark, k) => {
      const u = ease.out(clamp01((t - (entry.at + k * step)) / 0.3));
      if (u <= 0) return;
      const [r, c, value] = mark;
      const strength = number ? 0.18 + 0.74 * clamp01(Math.abs(value) / top) : (value > 0 ? 0.9 : 0);
      if (strength <= 0) return;
      const size = slot * (0.7 + 0.3 * u);
      ctx.globalAlpha = u * strength;
      ctx.fillStyle = entry.colour;
      pathRound(ctx, rect.x + (c + 0.5) * colW - size / 2, rect.y + (r + 0.5) * rowH - size / 2, size, size, 5);
      ctx.fill();
    });
  }

  const DRAW = { line: drawLine, scatter: drawScatter, dot: drawDot, matrix: drawMatrix };

  function paint(live, layer, t) {
    const def = live.def || {};
    const canvas = live.node.querySelector('canvas');
    if (!canvas || !DRAW[def.type]) return;
    const ctx = canvas.getContext('2d');
    ctx.setTransform(SCALE, 0, 0, SCALE, 0, 0);
    ctx.clearRect(0, 0, PANE_W, PANE_H);
    const entries = def.series || def.groups || [];
    DRAW[def.type]({ ctx, def, entries, alpha: axisAlpha(entries, t), t });
    ctx.setTransform(1, 0, 0, 1, 0, 0);
  }

  function build(def, key) {
    const node = el('div', `layer ${def.type}`);
    node.dataset.key = key;
    const canvas = document.createElement('canvas');
    canvas.width = PANE_W * SCALE;
    canvas.height = PANE_H * SCALE;
    canvas.className = 'pane';
    node.appendChild(canvas);
    const entries = def.series || def.groups || [];
    if ((def.type === 'line' || def.type === 'scatter') && entries.length) {
      node.appendChild(el('div', 'legend', entries.filter(e => e.name).map(e =>
        `<span class="lg"${e.cue ? ` data-cue="${esc(e.cue)}"` : ''}>` +
        `<i style="background:${esc(e.colour)}"></i>${esc(e.name)}</span>`).join('')));
    }
    if (def.note) {
      const note = el('p', 'note', esc(def.note));
      const last = entries.length && entries[entries.length - 1].cue;
      if (last) note.setAttribute('data-cue', last);
      node.appendChild(note);
    }
    return node;
  }

  // A canvas clone carries no pixels, so a dissolve keeps a drawn copy of the current picture.
  function snapshot(live) {
    const node = el('div', live.node.className);
    node.dataset.key = live.key;
    const canvas = live.node.querySelector('canvas');
    if (canvas) {
      const copy = document.createElement('canvas');
      copy.width = canvas.width;
      copy.height = canvas.height;
      copy.className = 'pane';
      copy.getContext('2d').drawImage(canvas, 0, 0);
      node.appendChild(copy);
    }
    for (const child of live.node.children) {
      if (child.tagName !== 'CANVAS') node.appendChild(child.cloneNode(true));
    }
    return node;
  }

  for (const kind of Object.keys(DRAW)) {
    S.scenes[kind] = { build, frame: paint, snapshot };
  }
})();
