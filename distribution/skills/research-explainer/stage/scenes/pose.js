// Pose scene pack: the contact picture of a ligand in its pocket, drawn over the live Mol* view.
// The pack's structure layer carries the 3D (receptor cartoon, ligand ball-and-stick); this
// transparent full-frame canvas projects the contacts through the live Mol* camera and draws a
// line from the ligand to each residue it touches, with a small label at the residue. The residue
// itself is recoloured in Mol* through the palette cue the pack adds on the same word, so the lit
// side chain and the drawn line arrive together. Everything is a pure function of t: no timers,
// no randomness, and labels are kept apart by a deterministic push, never drifting into the
// molecule or off the frame.
(() => {
  'use strict';
  const S = window.SciStage;
  const W = S.util.W, H = S.util.H;
  const INK = '#e9eef6';
  const DIM = 'rgba(158,176,200,.95)';
  const LINE = 'rgba(226,193,134,.72)';       // the contact line, warm like the docking fans
  const DOT = 'rgba(226,193,134,.9)';
  const HALO = 'rgba(7, 11, 19, .92)';
  const FONT = '600 25px "Noto Sans", Inter, system-ui, "Segoe UI", sans-serif';
  const FONT_SMALL = '500 20px "Noto Sans", Inter, system-ui, "Segoe UI", sans-serif';
  const MARGIN = 26;                          // labels stay inside the frame
  const LIFT = 16;                            // how far a label rises as it comes in

  if (!document.getElementById('sci-pose-style')) {
    const style = S.util.el('style', '', `
      .layer.pose { transform-origin: 0 0; pointer-events: none; }
    `);
    style.id = 'sci-pose-style';
    document.head.appendChild(style);
  }

  const cueAt = (cues, id) => (id ? cues.find(c => c.id === id) || null : null);
  const progress = (cues, id, t, within) => {
    const cue = cueAt(cues, id);
    if (!cue) return 0;                       // a contact another beat has not named yet stays hidden
    return S.util.ease.out(S.util.clamp01((t - cue.at) / (cue.within || within || 0.45)));
  };

  // The transform place() put on the structure's canvas this frame: its offset and scale are the
  // same ones the 3D picture is drawn with, so the overlay lands exactly on the atoms.
  function placement(ref) {
    const live = S.state.live[ref];
    const css = live && live.node ? live.node.style.transform : '';
    const m = /translate\((-?[\d.]+)px, ?(-?[\d.]+)px\) scale\(([\d.]+)\)/.exec(css || '');
    if (m) return { x: parseFloat(m[1]), y: parseFloat(m[2]), s: parseFloat(m[3]) };
    const placed = S.state.placed[ref];
    return placed ? { x: placed.x, y: placed.y, s: placed.s } : null;
  }

  // A 3D point to the page, through the live camera and the structure's own placement.
  function project(camera, placement, vscale, point) {
    if (!camera || !placement) return null;
    const v = camera.view, pr = camera.projection, vp = camera.viewport;
    if (!v || !pr || !vp) return null;
    const [x, y, z] = point;
    const vx = v[0] * x + v[4] * y + v[8] * z + v[12];
    const vy = v[1] * x + v[5] * y + v[9] * z + v[13];
    const vz = v[2] * x + v[6] * y + v[10] * z + v[14];
    const w = pr[3] * vx + pr[7] * vy + pr[11] * vz + pr[15];
    if (!(w > 1e-6)) return null;             // behind the camera
    const cx = pr[0] * vx + pr[4] * vy + pr[8] * vz + pr[12];
    const cy = pr[1] * vx + pr[5] * vy + pr[9] * vz + pr[13];
    return { x: placement.x + (((cx / w) * 0.5 + 0.5) * vp.width / vscale) * placement.s,
             y: placement.y + ((0.5 - (cy / w) * 0.5) * vp.height / vscale) * placement.s };
  }

  function labelOf(contact) {
    return { text: contact.name, chain: contact.chain };
  }

  // Labels are pushed apart, and off the frame, by a fixed number of deterministic passes.
  function separate(items) {
    const width = item => 20 + item.text.length * 15;
    for (let pass = 0; pass < 60; pass++) {
      let moved = false;
      for (let i = 0; i < items.length; i++) {
        for (let j = i + 1; j < items.length; j++) {
          const a = items[i], b = items[j];
          const dx = b.x - a.x, dy = (b.y - a.y) * 2.2;         // labels stack vertically more easily
          const need = (width(a) + width(b)) / 2;
          const dist = Math.hypot(dx, dy);
          if (dist > need || dist === 0) continue;
          const push = (need - dist) / 2 / dist;
          a.x -= dx * push; a.y -= (dy * push) / 2.2;
          b.x += dx * push; b.y += (dy * push) / 2.2;
          moved = true;
        }
      }
      if (!moved) break;
    }
    for (const item of items) {
      item.x = Math.max(MARGIN + width(item) / 2, Math.min(W - MARGIN - width(item) / 2, item.x));
      item.y = Math.max(170, Math.min(H - 170, item.y));
    }
    return items;
  }

  function drawLabel(ctx, item, alpha, lift) {
    if (alpha <= 0.01) return;
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.font = FONT;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.shadowColor = HALO;
    ctx.shadowBlur = 12;
    const y = item.y - lift;
    ctx.fillStyle = INK;
    ctx.fillText(item.text, item.x, y);
    if (item.chain) {
      ctx.font = FONT_SMALL;
      ctx.fillStyle = DIM;
      ctx.fillText(`.${item.chain}`, item.x, y + 24);
    }
    ctx.restore();
  }

  function frame(live, layer, t) {
    const def = live.def || layer;
    const st = S.state.hosts[def.ref] || S.state.hosts[layer.ref];
    const ctx = live.node.getContext('2d');
    ctx.clearRect(0, 0, W, H);
    if (!st || !st.canvas || !st.canvas.camera) return;
    const where = placement(def.ref || layer.ref);
    if (!where) return;
    const gl = st.host && st.host.querySelector('canvas');
    const vscale = gl && gl.width ? gl.width / W : 1;
    const camera = st.canvas.camera;
    const cues = S.state.cues;
    const at = point => project(camera, where, vscale, point);

    const centre = def.ligand && at(def.ligand.point);
    const labels = [];
    for (const contact of def.contacts || []) {
      const p = progress(cues, contact.cue, t);
      if (p <= 0.01) continue;
      const from = at(contact.from), to = at(contact.to);
      if (!from || !to) continue;
      const dx = to.x - from.x, dy = to.y - from.y;
      ctx.save();
      ctx.strokeStyle = LINE;
      ctx.lineWidth = 1.7;
      ctx.lineCap = 'round';
      ctx.setLineDash([8, 9]);
      ctx.beginPath();
      ctx.moveTo(from.x, from.y);
      ctx.lineTo(from.x + dx * p, from.y + dy * p);
      ctx.stroke();
      ctx.restore();
      const ring = S.util.clamp01((p - 0.55) / 0.45);
      if (ring > 0.01) {
        ctx.save();
        ctx.globalAlpha = ring;
        ctx.strokeStyle = DOT;
        ctx.lineWidth = 1.4;
        ctx.beginPath();
        ctx.arc(to.x, to.y, 5.5, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }
      if (centre) {                             // the label sits just past the residue, away from the ligand
        const away = Math.hypot(to.x - centre.x, to.y - centre.y) || 1;
        labels.push({ x: to.x + ((to.x - centre.x) / away) * 30, y: to.y + ((to.y - centre.y) / away) * 30,
          alpha: S.util.clamp01((p - 0.35) / 0.5), ...labelOf(contact) });
      } else {
        labels.push({ x: to.x, y: to.y - 30, alpha: S.util.clamp01((p - 0.35) / 0.5), ...labelOf(contact) });
      }
    }
    separate(labels);
    for (const item of labels) drawLabel(ctx, item, item.alpha, LIFT * (1 - item.alpha));

    if (def.ligand && def.ligand.cue) {
      const p = progress(cues, def.ligand.cue, t);
      if (p > 0.01 && centre) {
        ctx.save();
        ctx.globalAlpha = p * 0.85;
        ctx.strokeStyle = 'rgba(233,238,246,.5)';
        ctx.lineWidth = 1.1;
        ctx.setLineDash([3, 6]);
        ctx.beginPath();
        ctx.arc(centre.x, centre.y, 17, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
        drawLabel(ctx, { x: centre.x, y: centre.y - 40, text: def.ligand.label, chain: '' },
          S.util.clamp01(p / 0.6), LIFT * (1 - S.util.clamp01(p / 0.6)));
      }
    }
    if (def.note) {
      ctx.save();
      ctx.globalAlpha = 0.8;
      ctx.font = FONT_SMALL;
      ctx.fillStyle = DIM;
      ctx.textAlign = 'right';
      ctx.shadowColor = HALO;
      ctx.shadowBlur = 8;
      ctx.fillText(def.note, W - 44, H - 52);
      ctx.restore();
    }
    live._poseSig = (def.contacts || []).map(c => progress(cues, c.cue, t).toFixed(3)).join(',') +
      '|' + (def.ligand ? progress(cues, def.ligand.cue, t).toFixed(3) : '1');
  }

  // A dissolve ghost needs its own pixels, not a clone of the live canvas.
  function snapshot(live) {
    const copy = S.util.canvas(W, H);
    copy.className = live.node.className;
    copy.dataset.key = live.node.dataset.key;
    copy.getContext('2d').drawImage(live.node, 0, 0, W, H);
    return copy;
  }

  S.scenes.pose = {
    build(def, key) {
      const canvas = S.util.canvas(W, H);
      canvas.className = 'layer pose';
      canvas.dataset.key = key;
      return canvas;
    },
    frame(live, layer, t) { frame(live, layer, t); },
    snapshot(live) { return snapshot(live); },
    signature(live) { return live._poseSig || '0'; },
  };
})();
