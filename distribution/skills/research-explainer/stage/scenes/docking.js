// Docking scene pack: the 2D contact picture of a ligand in a protein pocket, in the style of
// the interaction diagrams papers use (LigPlot+ / Discovery Studio), drawn by code on the dark
// stage. One SVG per ligand panel: the ligand's 2D structure at the centre, residues as labelled
// nodes around it, dashed lines for polar contacts, an arc with spokes (a "hydrophobic fan") for
// hydrophobic ones, a plain thin line when the result did not state a kind, and a dimmed node
// with no contact for a residue the ligand misses. Residues rise in on their cue word; contact
// lines sweep out from the ligand through a clip that grows. Everything is a pure function of t.
//
// pose_scores: every docked pose of each ligand as one dot on a single score axis, best pose
// ringed and labelled, range written under the ligand's name.
(() => {
  'use strict';
  const S = window.SciStage;
  const MINUS = '\u2212';
  const COL = { polar: '#9cc7f5', fan: '#e2c186', plain: 'rgba(233,238,246,.32)', none: 'rgba(143,160,184,.5)' };
  const SERIES = ['#9cc7f5', '#e2c186', '#9fd8b4', '#d9a7c7'];

  if (!document.getElementById('sci-docking-style')) {
    const style = S.util.el('style', '', `
      .layer.interaction_map, .layer.pose_scores { display: flex; flex-direction: column; justify-content: center;
        --imap-node: #dfe7f2; --imap-ink: #c9d4e4; --imap-dim: #8fa0b8; }
      .imap-panels { display: flex; align-items: stretch; justify-content: center; }
      .imap-panel { margin: 0; flex: 1 1 0; min-width: 0; }
      .imap-panel svg { display: block; width: 100%; height: auto; }
      .imap-panel figcaption { margin-top: 2px; text-align: center; font-size: 25px; letter-spacing: .1em;
        color: var(--imap-dim); }
      .imap-div { flex: none; width: 1px; margin: 60px 0; background: var(--hair); }
      .imap-foot { display: flex; justify-content: space-between; align-items: baseline; padding: 6px 44px 0; }
      .imap-legend { display: flex; gap: 34px; font-size: 19px; color: var(--imap-dim); }
      .imap-legend span { display: inline-flex; align-items: center; gap: 11px; }
      .imap-note { font-size: 19px; color: var(--imap-dim); margin: 0; }
      .imap-molgroup image { opacity: .92; }
      .imap-liglabel { fill: var(--imap-dim); font-size: 25px; letter-spacing: .1em; }
      .imap-reslabel { fill: var(--imap-ink); font-size: 23px; font-weight: 500; }
      .imap-chain { fill: var(--imap-dim); font-size: 19px; font-weight: 400; }
      .imap-line { fill: none; stroke-linecap: round; }
      .imap-hbond .imap-line { stroke: ${COL.polar}; stroke-width: 1.6; stroke-dasharray: 10 9; }
      .imap-plain .imap-line { stroke: ${COL.plain}; stroke-width: 1.3; }
      .imap-fanline { stroke: ${COL.plain}; stroke-width: 1.1; }
      .imap-fan { stroke: ${COL.fan}; stroke-width: 2; fill: none; stroke-linecap: round; }
      .imap-spoke { stroke: ${COL.fan}; stroke-width: 1.7; stroke-linecap: round; }
      .imap-dot { fill: var(--imap-node); }
      .imap-ghost .imap-dot { fill: none; stroke: ${COL.none}; stroke-width: 1.3; }
      .imap-ghost .imap-reslabel, .imap-ghost .imap-chain { opacity: .42; }
      .imap-legendline { stroke-linecap: round; }
      .layer.pose_scores svg { display: block; width: 100%; height: auto; }
      .imap-rowlabel { fill: var(--imap-ink); font-size: 28px; font-weight: 600; }
      .imap-range { fill: var(--imap-dim); font-size: 20px; }
      .imap-tick { stroke: rgba(255,255,255,.10); }
      .imap-ticklabel { fill: var(--imap-dim); font-size: 19px; font-variant-numeric: tabular-nums; }
      .imap-bestlabel { fill: var(--imap-ink); font-size: 21px; font-weight: 600; font-variant-numeric: tabular-nums; }
      .imap-axisnote { fill: var(--imap-dim); font-size: 20px; }
      .imap-psdot circle.p { fill-opacity: .85; }
    `);
    style.id = 'sci-docking-style';
    document.head.appendChild(style);
  }

  const fmt = (value, decimals = 2) => S.util.num(value, decimals).replace('-', MINUS);
  const P = (n) => Math.round(n * 100) / 100;
  const cueAt = (cues, id) => cues.find(c => c.id === id) || null;

  /* ------------------------------------------------------------ geometry */

  // Where the segment node->ligand-centre first enters the box kept clear around the drawing.
  function entryPoint(tx, ty, sx, sy, box) {
    const inside = u => {
      const x = tx + (sx - tx) * u, y = ty + (sy - ty) * u;
      return x >= box.x0 && x <= box.x1 && y >= box.y0 && y <= box.y1;
    };
    if (!inside(0.999)) return null;
    let lo = 0, hi = 1;
    for (let i = 0; i < 18; i++) { const m = (lo + hi) / 2; if (inside(m)) hi = m; else lo = m; }
    return { x: tx + (sx - tx) * hi, y: ty + (sy - ty) * hi };
  }

  // A hydrophobic fan: an arc straddling the contact, with spokes leaning back to the ligand.
  // The arc is sized to the contact and held clear of the residue node on short lines.
  function fan(sx, sy, tx, ty) {
    const len = Math.max(1, Math.hypot(tx - sx, ty - sy));
    const R = Math.max(17, Math.min(32, len * 0.34));
    const a = 0.95;
    const u = Math.max(0.12, Math.min(0.7, 1 - (R + 11) / len));
    const centre = { x: sx + (tx - sx) * u, y: sy + (ty - sy) * u };
    const point = (ang, r) => `${P(centre.x + Math.cos(ang) * r)} ${P(centre.y + Math.sin(ang) * r)}`;
    const phi = Math.atan2(ty - sy, tx - sx);
    const arc = `M ${point(phi - a, R)} A ${R} ${R} 0 0 1 ${point(phi + a, R)}`;
    const spokes = [];
    for (let i = 0; i <= 6; i++) {
      const ang = phi - a * 0.82 + (1.64 * a * i) / 6;
      const [x1, y1] = point(ang, R).split(' ');
      const [x2, y2] = point(ang, R * 0.5).split(' ');
      spokes.push(`<line class="imap-spoke" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`);
    }
    return `<path class="imap-fan" d="${arc}"/>${spokes.join('')}`;
  }

  function residueNode(res, x, y, cos, sin, cue) {
    const lx = x + 24 * cos, ly = y + 24 * sin;
    const anchor = Math.abs(cos) < 0.35 ? 'middle' : cos > 0 ? 'start' : 'end';
    const dy = sin > 0.5 ? 32 : sin < -0.5 ? -18 : 8;
    const ghost = res.kind === 'none' ? ' imap-ghost' : '';
    return `<g class="imap-residue${ghost}" data-cue="${S.util.esc(cue)}">` +
      `<circle class="imap-dot" cx="${P(x)}" cy="${P(y)}" r="4.2"/>` +
      `<text class="imap-reslabel" x="${P(lx)}" y="${P(ly + dy)}" text-anchor="${anchor}">` +
      `${S.util.esc(res.name)}<tspan class="imap-chain" dx="3">.${S.util.esc(res.chain)}</tspan></text></g>`;
  }

  function panel(key, lig, index) {
    const W = 760, H = 580, cx = 380, cy = 275, rx = 240, ry = 200;
    const box = { x0: 210, x1: 550, y0: 124, y1: 396 };   // the drawing plus a 10px gap
    const count = Math.max(1, lig.residues.length);
    const parts = [];
    lig.residues.forEach((res, i) => {
      const ang = (-90 + (i * 360) / count) * Math.PI / 180;
      const cos = Math.cos(ang), sin = Math.sin(ang);
      const x = cx + rx * cos, y = cy + ry * sin;
      const enter = entryPoint(x, y, cx, cy, box);
      parts.push(residueNode(res, x, y, cos, sin, res.cue));
      if (!enter || res.kind === 'none') return;
      const len = Math.hypot(x - enter.x, y - enter.y);
      const deg = P((Math.atan2(y - enter.y, x - enter.x) * 180) / Math.PI);
      const clip = `imap${S.util.esc(String(key)).replace(/[^a-z0-9]/gi, '')}-${index}-${i}`;
      const fanArt = res.kind === 'hydrophobic' ? fan(enter.x, enter.y, x, y) : '';
      const start = `M ${P(enter.x)} ${P(enter.y)} L ${P(x)} ${P(y)}`;
      parts.push(`<g class="imap-contact imap-${S.util.esc(res.kind)}" data-cue="${S.util.esc(res.cue)}" data-len="${P(len)}">` +
        `<clipPath id="${clip}"><rect class="imap-clip" x="0" y="-32" width="0" height="64" transform="translate(${P(enter.x)} ${P(enter.y)}) rotate(${deg})"/></clipPath>` +
        `<g clip-path="url(#${clip})">` +
        `<path class="${res.kind === 'hydrophobic' ? 'imap-fanline' : 'imap-line'}" d="${start}"/>${fanArt}</g></g>`);
    });
    const mol = `<g class="imap-molgroup" data-cue="${S.util.esc(lig.cue)}">` +
      `<image x="220" y="134" width="320" height="252" preserveAspectRatio="xMidYMid meet" ` +
      `href="${lig.image}"></image></g>`;
    return `<figure class="imap-panel">` +
      `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${S.util.esc(lig.label)} contacts">${mol}${parts.join('')}</svg>` +
      `<figcaption>${S.util.esc(lig.label)}</figcaption></figure>`;
  }

  function legendSample(kind) {
    if (kind === 'hydrophobic') {
      return `<svg width="54" height="20" viewBox="0 0 54 20"><path class="imap-fan" d="M 12 4 A 14 14 0 0 1 12 16"/>` +
        `<line class="imap-spoke" x1="12" y1="4" x2="24" y2="8"/><line class="imap-spoke" x1="11" y1="10" x2="24" y2="10"/>` +
        `<line class="imap-spoke" x1="12" y1="16" x2="24" y2="12"/><line class="imap-fanline" x1="26" y1="10" x2="52" y2="10"/></svg>`;
    }
    if (kind === 'none') {
      return `<svg width="54" height="20" viewBox="0 0 54 20"><g class="imap-ghost"><circle class="imap-dot" cx="27" cy="10" r="4"/></g></svg>`;
    }
    const cls = kind === 'plain' ? 'imap-plain' : 'imap-hbond';
    return `<svg width="54" height="20" viewBox="0 0 54 20"><line class="imap-line imap-${S.util.esc(kind)}" x1="2" y1="10" x2="52" y2="10"/></svg>`;
  }

  const LEGEND = { hbond: 'polar', polar: 'polar', salt_bridge: 'polar', hydrophobic: 'hydrophobic', plain: 'contact', none: 'no contact' };

  /* ----------------------------------------------------------- interaction map */

  function buildMap(def, key) {
    const kinds = [];
    for (const lig of def.ligands || []) {
      for (const res of lig.residues || []) {
        const name = LEGEND[res.kind] || 'contact';
        if (!kinds.includes(res.kind)) kinds.push(res.kind);
      }
    }
    const order = ['hbond', 'polar', 'salt_bridge', 'hydrophobic', 'plain', 'none'];
    kinds.sort((a, b) => order.indexOf(a) - order.indexOf(b));
    const panels = (def.ligands || []).map((lig, i) =>
      `${i ? '<span class="imap-div"></span>' : ''}${panel(key, lig, i)}`).join('');
    const legend = kinds.map(kind =>
      `<span>${legendSample(kind)}${S.util.esc(LEGEND[kind] || 'contact')}</span>`).join('');
    return S.util.el('div', 'layer interaction_map',
      `<div class="imap-panels">${panels}</div>` +
      `<div class="imap-foot"><span class="imap-legend">${legend}</span>` +
      `<p class="imap-note">${S.util.esc(def.note || '')}</p></div>`);
  }

  function frameMap(live, layer, t) {
    if (!live._imapClip) {
      live._imapClip = [...live.node.querySelectorAll('.imap-contact[data-cue]')].map(g =>
        ({ rect: g.querySelector('.imap-clip'), id: g.dataset.cue, len: parseFloat(g.dataset.len) }));
    }
    for (const c of live._imapClip) {
      if (!c.rect) continue;
      const cue = cueAt(S.state.cues, c.id);
      const p = cue ? S.util.ease.out(S.util.clamp01((t - cue.at) / (cue.within || 0.45))) : 1;
      c.rect.setAttribute('width', P(c.len * p));
    }
  }

  /* ------------------------------------------------------------- pose scores */

  function buildScores(def, key) {
    const W = 1544, X0 = 340, X1 = 1516;
    const axis = def.axis || { min: 0, max: 1, ticks: [0, 1] };
    const rows = def.series || [];
    const bandH = Math.min(210, 400 / Math.max(1, rows.length));
    const top = 26, axisY = top + rows.length * bandH + 14;
    const x = v => X0 + ((v - axis.min) / Math.max(1e-9, axis.max - axis.min)) * (X1 - X0);
    const parts = [];
    rows.forEach((row, i) => {
      const y = top + i * bandH + bandH * 0.58;
      const colour = SERIES[i % SERIES.length];
      const low = Math.min(...row.values), high = Math.max(...row.values);
      parts.push(`<line class="imap-tick" x1="${X0}" y1="${P(y)}" x2="${X1}" y2="${P(y)}" stroke="rgba(255,255,255,.05)"/>`);
      parts.push(`<text class="imap-rowlabel" x="24" y="${P(y - 6)}">${S.util.esc(row.label)}</text>`);
      parts.push(`<text class="imap-range" x="24" y="${P(y + 26)}">${fmt(low)} \u2192 ${fmt(high)}</text>`);
      row.values.forEach((v, j) => {
        parts.push(`<g class="imap-psdot" data-cue="${S.util.esc((row.cues || [])[j] || '')}">` +
          `<title>pose ${j} \u00b7 ${fmt(v)}</title>` +
          `<circle class="p" cx="${P(x(v))}" cy="${P(y)}" r="5" fill="${colour}"/></g>`);
      });
      const best = row.values[row.best];
      parts.push(`<g data-cue="${S.util.esc(row.ringCue || '')}">` +
        `<circle cx="${P(x(best))}" cy="${P(y)}" r="11.5" fill="none" stroke="${colour}" stroke-width="1.8"/>` +
        `<text class="imap-bestlabel" x="${P(x(best))}" y="${P(y - 22)}" text-anchor="middle">best ${fmt(best)}</text></g>`);
    });
    for (const tick of axis.ticks || []) {
      parts.push(`<line class="imap-tick" x1="${P(x(tick))}" y1="${top}" x2="${P(x(tick))}" y2="${axisY}"/>`);
      parts.push(`<text class="imap-ticklabel" x="${P(x(tick))}" y="${axisY + 32}" text-anchor="middle">${fmt(tick, tick % 1 ? 2 : 1)}</text>`);
    }
    parts.push(`<line x1="${X0}" y1="${axisY}" x2="${X1}" y2="${axisY}" stroke="rgba(255,255,255,.18)"/>`);
    parts.push(`<text class="imap-axisnote" x="${P((X0 + X1) / 2)}" y="${axisY + 72}" text-anchor="middle">${S.util.esc(def.axis_note || '')}</text>`);
    if (def.note) parts.push(`<text class="imap-axisnote" x="24" y="${axisY + 72}">${S.util.esc(def.note)}</text>`);
    return S.util.el('div', 'layer pose_scores', `<svg viewBox="0 0 ${W} ${P(axisY + 96)}" role="img" aria-label="pose scores">${parts.join('')}</svg>`);
  }

  /* ---------------------------------------------------------------- register */

  S.scenes.interaction_map = {
    build(def, key) { return buildMap(def, key); },
    frame(live, layer, t) { frameMap(live, layer, t); },
  };
  S.scenes.pose_scores = {
    build(def, key) { return buildScores(def, key); },
  };
})();
