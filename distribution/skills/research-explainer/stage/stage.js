/* Stage engine for SCI research explainers (page side).
 *
 * window.SciStage.init(config) builds the page and returns when every structure is loaded.
 * window.SciStage.seek(t) puts the stage at time t (seconds). Nothing animates on its own:
 * every property is a pure function of t, so frames can be captured in any order at a fixed rate.
 */
(() => {
  'use strict';

  const W = 1920, H = 1080;
  const S = { ready: false, atomColours: new WeakMap() };
  const stage = (window.SciStage = { init, seek, state: S });

  const SLOTS = {
    top: {
      headline: { x: 88, y: 132, w: 1500, h: 112 },
      hero: { x: 88, y: 250, w: 1744, h: 600 },
      left: { x: 88, y: 250, w: 980, h: 560 },
      under_left: { x: 88, y: 822, w: 980, h: 34 },
      right: { x: 1150, y: 272, w: 682, h: 540 },
      full: { x: 188, y: 250, w: 1544, h: 610 },
    },
    lower: {
      headline: { x: 88, y: 700, w: 1000, h: 180 },
      full: { x: 188, y: 230, w: 1544, h: 400 },
      hero: { x: 480, y: 96, w: 1352, h: 836 },
    },
  };

  const VIEWER_OPTIONS = {
    layoutIsExpanded: false, layoutShowControls: false, viewportShowControls: false,
    viewportShowExpand: false, viewportShowSelectionMode: false, viewportShowAnimation: false,
    viewportShowReset: false, viewportShowSettings: false, viewportShowScreenshotControls: false,
    viewportShowToggleFullscreen: false, viewportShowTrajectoryControls: false, volumeStreamingDisabled: true,
  };
  // Complete parameters: Mol* replaces a settings object wholesale and crashes on missing fields.
  const STAGE_COLOUR = 0x0b111e;
  const DRIFT = 0.12;            // radians per second when a camera's keys do not move
  const AMBIENT_PUSH = 0.02;     // panels push in slowly so no panel is ever a still frame
  const OCCLUSION = { multiScale: { name: 'off', params: {} }, radius: 5, bias: 0.8, blurKernelSize: 15,
    blurDepthBias: 0.5, samples: 32, resolutionScale: 1, color: 0, transparentThreshold: 0.4 };
  const OUTLINE = { scale: 1, color: 0x05080f, threshold: 0.33, includeTransparent: true };

  const ease = {
    linear: p => p,
    in: p => p * p * p,
    out: p => 1 - Math.pow(1 - p, 3),
    inout: p => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2),
  };
  const clamp01 = v => Math.max(0, Math.min(1, v));
  const lerp = (a, b, p) => a + (b - a) * p;
  const raf2 = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  const esc = text => String(text).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const num = (value, decimals) => Number(value).toFixed(decimals);
  function el(tag, cls, html) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (html != null) node.innerHTML = html;
    return node;
  }

  /* ------------------------------------------------------------------ init */

  async function init(config) {
    S.cfg = config;
    S.byId = {};
    S.live = {};
    S.hosts = {};
    S.anchors = {};
    S.placed = {};
    S.ghosts = null;
    S.cues = (config.cues || []).slice().sort((a, b) => a.at - b.at);

    const root = document.getElementById('stage');
    root.innerHTML = '';
    root.appendChild(el('div', '', '')).id = 'mol';
    root.appendChild(el('div', '', '')).id = 'backdrop';
    root.appendChild(el('div', '', '')).id = 'ghosts';
    root.appendChild(el('div', '', '')).id = 'live';
    root.appendChild(el('div', '', '')).id = 'traveller';
    root.appendChild(el('div', '', '')).id = 'sweep';
    S.mol = document.getElementById('mol');
    S.ghostBox = document.getElementById('ghosts');
    S.liveBox = document.getElementById('live');
    S.sweep = document.getElementById('sweep');
    S.traveller = el('div', 'trav');
    document.getElementById('traveller').appendChild(S.traveller);

    const chrome = config.chrome || {};
    const top = el('div', '', `<span class="kicker">${esc(chrome.kicker || 'AGENT SCIENTIST')}</span>` +
      `<span class="pill">${esc(chrome.status || 'Research explainer')}</span>`);
    top.id = 'chrome-top';
    root.appendChild(top);
    const bottom = el('div', '', `<span>${esc((chrome.provenance || []).join(' · '))}</span>` +
      `<span class="status">${esc(chrome.credit || '')}</span>`);
    bottom.id = 'chrome-bottom';
    root.appendChild(bottom);
    S.captionBox = el('div', '', '');
    S.captionBox.id = 'captions';
    root.appendChild(S.captionBox);
    S.captionLine = null;

    for (const font of (config.theme && config.theme.fonts) || []) {
      const face = new FontFace(font.family, `url(${font.url})`, { weight: String(font.weight || 400) });
      await face.load();
      document.fonts.add(face);
    }
    await document.fonts.ready;

    S.beats = {};
    for (const beat of config.beats || []) S.beats[beat.id] = beat;
    S.shots = [];
    for (const shot of config.shots || []) {
      const entry = { ...shot, keyMap: {} };
      for (const layer of shot.layers) entry.keyMap[layer.key] = layer;
      entry.beatData = S.beats[shot.beat] || { words: [], captions: [], layout: 'top' };
      S.shots.push(entry);
      S.byId[shot.id] = entry;
    }
    S.shots.sort((a, b) => a.start - b.start);
    S.transitions = (config.transitions || []).slice().sort((a, b) => a.at - b.at);
    S.fx = (config.fx && config.fx.sweep) || [];

    // Build one node per non-structure layer key.
    for (const shot of S.shots) {
      for (const layer of shot.layers) {
        if (layer.type === 'structure' || S.live[layer.key]) continue;
        const def = (config.layers || {})[layer.key] || {};
        const node = buildLayer(layer.type, def, layer.key);
        S.liveBox.appendChild(node);
        S.live[layer.key] = { key: layer.key, type: layer.type, node, def, cues: [...node.querySelectorAll('[data-cue]')] };
      }
    }
    measureAnchors();

    for (const def of config.structures || []) S.hosts[def.ref] = await createStructure(def);
    S.ready = true;
    return { shots: S.shots.length, structures: Object.keys(S.hosts).length, duration: config.duration };
  }

  function buildLayer(type, def, key) {
    const node = el('div', `layer ${type}`);
    node.dataset.key = key;
    if (type === 'headline') {
      const words = String(def.text || '').split(/\s+/).filter(Boolean);
      const h = el('h1', 'headline', words.map(w => `<span class="w">${esc(w)}</span>`).join(' '));
      h.style.margin = '0';
      h.style.position = 'relative';
      const u = el('span', 'u');
      u.dataset.anchor = 'underline';
      h.appendChild(u);
      node.appendChild(h);
      node.dataset.words = words.length;
    } else if (type === 'legend') {
      node.appendChild(el('div', 'legend', (def.items || []).map(i => `<span><i style="background:${i.colour}"></i>${esc(i.label)}</span>`).join('')));
    } else if (type === 'chart') {
      const chart = def.chart || {};
      const rows = (chart.rows || []).map(row => `
        <div class="row${row.lead ? ' lead' : ''}">
          <span class="name">${row.image ? `<img class="thumb" alt="" src="${row.image}">` : ''}<span>${esc(row.label)}</span></span>
          <span class="track"><span class="grid" style="left:50%"></span><span class="grid" style="right:0"></span>
            <span class="bar" data-cue="${esc(row.cue)}" data-anchor="bar:${esc(row.label)}" data-final="${(row.value / (chart.max || 1) * 100).toFixed(2)}"></span></span>
          <span class="value" data-cue="${esc(row.valueCue)}" data-count="${row.value}" data-decimals="${row.decimals || 0}">${num(row.value, row.decimals || 0)}</span>
        </div>`).join('');
      if (chart.rows && chart.rows.some(row => row.image)) node.classList.add('thumbs');
      node.innerHTML = `<p class="chart-title">${esc(chart.title || '')}</p>${rows}
        <div class="axis"><span>${(chart.ticks || []).map(t => `<i>${esc(t)}</i>`).join('')}</span></div>
        ${(chart.callouts || []).map(c => `<p class="callout" data-cue="${esc(c.cue)}">${c.html || esc(c.text || '')}</p>`).join('')}
        ${chart.note ? `<p class="note">${esc(chart.note)}</p>` : ''}`;
    } else if (type === 'number') {
      node.innerHTML = `<div class="figure"><span class="value" data-cue="${esc(def.cue)}" data-count="${def.value}" data-decimals="${def.decimals || 0}">${num(0, def.decimals || 0)}</span>` +
        `<span class="unit">${esc(def.unit || '')}</span></div><div class="label">${esc(def.label || '')}</div>`;
    } else if (type === 'cards') {
      node.appendChild(el('div', 'cards', (def.cards || []).map(c => `<div class="card" data-cue="${esc(c.cue)}"><i></i><span>${esc(c.title)}</span>${c.text ? `<small>${esc(c.text)}</small>` : ''}</div>`).join('')));
    } else if (type === 'pipeline') {
      node.appendChild(el('div', 'pipeline', (def.steps || []).map((s, i) => `${i ? '<span class="link"></span>' : ''}<div class="step" data-cue="${esc(s.cue)}">${esc(s.name)}${s.sub ? `<small>${esc(s.sub)}</small>` : ''}</div>`).join('')));
    } else if (type === 'end') {
      node.innerHTML = `<div class="rule"></div><div class="big">${esc(def.text || '')}</div>` +
        `<div class="sign"><b>${esc(def.sign || 'AGENT SCIENTIST')}</b>${def.note ? ` · ${esc(def.note)}` : ''}</div>`;
    } else if (type === 'scheme') {
      node.appendChild(el('div', 'scheme', (def.compounds || []).map((compound, index) => {
        // An operator arrives together with the compound that follows it, never on its own.
        const operator = index === 0 ? '' : `<span class="op" data-cue="${esc(compound.cue)}">${compound.role === 'product' ? '\u2192' : '+'}</span>`;
        return `${operator}<figure class="compound ${compound.role || ''}" data-cue="${esc(compound.cue)}"><img alt="" src="${compound.image}">` +
          `<figcaption>${esc(compound.label || '')}${compound.note ? `<small>${esc(compound.note)}</small>` : ''}</figcaption></figure>`;
      }).join('')));
    } else if (type === 'table') {
      node.innerHTML = `<table><thead><tr>${(def.columns || []).map(column => `<th>${esc(column)}</th>`).join('')}</tr></thead><tbody>` +
        (def.rows || []).map(row => `<tr class="${row.lead ? 'lead' : ''}${row.struck ? ' struck' : ''}" data-cue="${esc(row.cue)}">` +
          row.cells.map(cell => `<td>${esc(cell)}</td>`).join('') + '</tr>').join('') +
        `</tbody></table>${def.caption ? `<p class="table-caption">${esc(def.caption)}</p>` : ''}`;
    } else if (type === 'scrim') {
      node.className = 'layer scrim';
    }
    return node;
  }

  // Anchor rectangles are measured once, with every cue-driven element in its final state.
  function measureAnchors() {
    S.measuring = true;
    for (const key of Object.keys(S.live)) {
      const L = S.live[key];
      if (L.type === 'structure') continue;
      const rect = firstRect(key);
      L.node.style.visibility = 'visible';
      L.node.style.left = `${rect.x}px`;
      L.node.style.top = `${rect.y}px`;
      L.node.style.width = `${rect.w}px`;
      L.node.style.transform = 'none';
      applyCues(L, Infinity);
      if (L.type === 'headline') revealWords(L, Infinity, { beatData: { start: 0 } }, null);
      for (const a of L.node.querySelectorAll('[data-anchor]')) {
        const r = a.getBoundingClientRect();
        const cs = getComputedStyle(a);
        S.anchors[`${key}#${a.dataset.anchor}`] = { x: r.x, y: r.y, w: r.width, h: r.height,
          colour: cs.backgroundColor, radius: cs.borderRadius };
      }
      L.node.style.visibility = 'hidden';
    }
    S.measuring = false;
  }

  function firstRect(key) {
    for (const shot of S.shots) {
      const layer = shot.keyMap[key];
      if (layer) return slotRect(shot, layer);
    }
    return SLOTS.top.hero;
  }

  const slotRect = (shot, layer) => SLOTS[shot.beatData.layout || 'top'][layer.slot] || SLOTS.top.hero;

  /* --------------------------------------------------------------- Mol* */

  async function createStructure(def) {
    const host = el('div', 'molstar-host');
    const id = 'mol-' + def.ref;
    host.id = id;
    S.mol.appendChild(host);
    const viewer = await window.molstar.Viewer.create(id, VIEWER_OPTIONS);
    const plugin = viewer.plugin;
    if (!plugin.canvas3d) throw new Error('Mol* could not start WebGL for ' + def.ref);
    if (def.style === 'ball_and_stick') ensureAtomTheme(plugin);
    await viewer.loadStructureFromData(def.data, def.format || 'pdb');
    const structure = plugin.managers.structure.hierarchy.current.structures[0];
    if (!structure) throw new Error('Mol* loaded no structure for ' + def.ref);
    const canvas = plugin.canvas3d;
    const props = { ...canvas.props };
    canvas.setProps({
      postprocessing: { ...props.postprocessing, occlusion: { name: 'on', params: OCCLUSION }, outline: { name: 'on', params: OUTLINE } },
      renderer: { ...props.renderer, transparentBackground: false, backgroundColor: STAGE_COLOUR },
      camera: { ...props.camera, helper: { ...props.camera.helper, axes: { name: 'off', params: {} } } },
    });
    canvas.commit(true);
    canvas.requestCameraReset({ durationMs: 0 });
    await raf2();
    const base = canvas.camera.getSnapshot();
    const view = document.createElement('canvas');
    view.width = W; view.height = H;
    view.className = 'layer structure-view';
    S.liveBox.prepend(view);
    const st = { def, host, view, plugin, canvas, structure, base, palette: null, cam: '', keyed: null, offset: [0, 0, 0], focus: [0, 0, 0] };
    const centre = def.centre || base.target;
    st.offset = base.target.map((n, i) => n - centre[i]);
    st.focus = (def.focus && def.focus.interface) || centre;
    if (def.style === 'ball_and_stick') S.atomColours.set(structure.cell.obj.data.model, def.palettes[def.defaultPalette]);
    await applyPalette(st, def.defaultPalette || Object.keys(def.palettes || {})[0]);
    S.live[def.ref] = { key: def.ref, type: 'structure', node: view, cues: [] };
    return st;
  }

  // Mol* always paints its background, so it paints the stage colour and that colour is keyed out
  // of a 2D copy. Only the keyed copy is shown; the backdrop hides the original.
  function keyStructure(st) {
    if (st.keyed === st.cam) return;
    const ctx = st.view.getContext('2d');
    ctx.clearRect(0, 0, W, H);
    ctx.drawImage(st.host.querySelector('canvas'), 0, 0, W, H);
    const image = ctx.getImageData(0, 0, W, H), data = image.data;
    for (let i = 0; i < data.length; i += 4) {
      const distance = Math.max(Math.abs(data[i] - 11), Math.abs(data[i + 1] - 17), Math.abs(data[i + 2] - 30));
      if (distance < 14) data[i + 3] = distance <= 2 ? 0 : ((distance - 2) * 255 / 12) | 0;
    }
    ctx.putImageData(image, 0, 0);
    st.keyed = st.cam;
  }

  // The atom's index inside its model, whichever of Mol*'s location shapes arrives.
  function atomIndex(location) {
    if (location.unit) return location.unit.elements[location.element];
    if (location.aUnit) return location.aUnit.elements[location.aIndex];
    return 0;
  }

  // Small molecules take a colour per atom, prepared by the pipeline for each named highlight.
  // Mol* only refreshes a representation when the theme's props or context hash change, so every
  // palette change bumps a version that the theme reports back.
  function ensureAtomTheme(plugin) {
    const registry = plugin.representation.structure.themes.colorThemeRegistry;
    try {
      registry.add({
        name: 'video-atoms', label: 'Video atoms', category: 'Misc',
        factory: ctx => {
          const colours = S.atomColours.get(ctx.structure.model);
          const version = S.atomVersion;
          return {
            factory: () => null,
            granularity: 'group',                 // in a ball-and-stick unit every atom is its own group
            preferSmoothing: false,
            props: { version }, contextHash: String(version), description: 'Video atoms',
            color: location => {
              if (!colours) return 0xaaaaaa;
              const [r, g, b] = colours[Math.min(atomIndex(location), colours.length - 1)];
              return (Math.round(r * 255) << 16) | (Math.round(g * 255) << 8) | Math.round(b * 255);
            },
          };
        },
        getParams: () => ({}), defaultValues: {}, isApplicable: () => true,
      });
    } catch (error) {
      // The viewer rebuilds its registries as it starts; registering once per viewer is enough.
      if (!/already registered/.test(String(error))) throw error;
    }
  }

  async function applyPalette(st, name) {
    if (!name || st.palette === name || !st.def.palettes || !st.def.palettes[name]) return;
    if (st.def.style === 'ball_and_stick') {
      ensureAtomTheme(st.plugin);
      S.atomColours.set(st.structure.cell.obj.data.model, st.def.palettes[name]);
      S.atomVersion = (S.atomVersion || 0) + 1;
      const components = st.plugin.managers.structure.hierarchy.current.structures[0].components;
      await st.plugin.managers.structure.component.updateRepresentationsTheme(components, { color: 'video-atoms' });
      st.palette = name;
      st.cam = '';
      return;
    }
    const palette = st.def.palettes[name];
    const colors = (st.def.chains || []).map(c => palette[c] ?? palette['*'] ?? 0x7f8da6);
    await st.plugin.builders.structure.representation.applyPreset(st.structure.cell, 'preset-structure-representation-polymer-cartoon', {
      theme: { globalName: 'chain-id', globalColorParams: {
        asymId: 'label', palette: { name: 'colors', params: { list: { kind: 'set', colors } } } } },
    });
    st.palette = name;
    st.cam = '';
  }

  function renderCamera(st, k) {
    const zoom = (k.zoom || 1) * (st.def.zoomFit || 1);
    const signature = [k.angle, zoom, k.slide].map(v => v.toFixed(4)).join(',');
    if (signature === st.cam) return false;
    const b = st.base;
    const f = Array.isArray(k.focusPoint) ? k.focusPoint : st.focus;
    const target = b.target.map((n, i) => n + (f[i] + st.offset[i] - n) * k.slide);
    const sin = Math.sin(k.angle), cos = Math.cos(k.angle);
    const [x, y, z] = b.position.map((n, i) => n - b.target[i]);
    st.canvas.camera.setState({ ...b, target, position: [
      target[0] + (x * cos + z * sin) / zoom, target[1] + y / zoom, target[2] + (-x * sin + z * cos) / zoom] }, 0);
    st.canvas.commit(true);
    st.cam = signature;
    return true;
  }

  // Camera keys: [[time, {angle, zoom, slide}], ...] relative to the shot start; hold outside the range.
  function cameraAt(st, layer, tau) {
    const keys = (layer.camera && layer.camera.keys) || [[0, { angle: 0, zoom: 1, slide: 0 }]];
    const first = keys[0], last = keys[keys.length - 1];
    const motionless = Math.abs(last[1].angle - first[1].angle) < 0.02 && Math.abs((last[1].zoom || 1) - (first[1].zoom || 1)) < 0.01;
    const drift = motionless ? DRIFT * Math.max(0, tau - first[0]) : 0;
    const focusPoint = layer.focus && st.def.focus ? st.def.focus[layer.focus] : undefined;
    if (tau <= first[0]) return { ...first[1], angle: first[1].angle + drift, focusPoint };
    if (tau >= last[0]) return { ...last[1], angle: last[1].angle + drift, focusPoint };
    for (let i = 0; i < keys.length - 1; i++) {
      const [t0, k0] = keys[i], [t1, k1] = keys[i + 1];
      if (tau >= t0 && tau <= t1) {
        const p = (tau - t0) / Math.max(1e-6, t1 - t0);
        return { angle: lerp(k0.angle, k1.angle, p) + drift, zoom: lerp(k0.zoom, k1.zoom, p), slide: lerp(k0.slide, k1.slide, p),
          focusPoint };
      }
    }
    return { ...last[1], angle: last[1].angle + drift, focusPoint };
  }

  /* --------------------------------------------------------------- frame */

  function shotAt(t) {
    let found = null;
    for (const shot of S.shots) {
      if (shot.start <= t + 1e-6) found = shot;
      else break;
    }
    return found;
  }

  async function seek(t) {
    if (!S.ready) return false;
    const cur = shotAt(t);
    if (!cur) return false;
    const tr = S.transitions.find(x => t >= x.at - 1e-6 && t < x.at + x.duration - 1e-6 && x.to === cur.id) || null;
    const prev = tr ? S.byId[tr.from] : null;
    const p = tr ? clamp01((t - tr.at) / Math.max(1e-6, tr.duration)) : 1;
    const e = ease.inout(p);

    if (tr && prev && tr.type !== 're_layout') await ensureGhosts(tr, prev);
    else clearGhosts();

    const shown = new Set();
    for (const layer of cur.layers) {
      shown.add(layer.key);
      const st = { opacity: 1, blur: 0, dx: 0, dy: 0, s: 1, from: null, p: 1 };
      if (tr && p < 1) {
        const persistent = Boolean(prev.keyMap[layer.key]);
        if (tr.type === 're_layout' && persistent) {
          const before = stateFor(prev, prev.keyMap[layer.key]);
          const after = stateFor(cur, layer);
          st.from = before; st.rect = after; st.p = e;
          st.opacity = lerp(before.opacity ?? 1, 1, e);
        } else if (tr.type === 're_layout') {
          st.opacity = e;
          st.dx = (layer.enter === 'left' ? -1 : 1) * 90 * (1 - e);
          st.dy = layer.enter === 'up' ? 30 * (1 - e) : 0;
        } else if (tr.type === 'cross_dissolve') {
          st.opacity = e; st.s = lerp(1.03, 1, e);
        } else if (tr.type === 'push_through') {
          st.opacity = clamp01(p / 0.45); st.s = lerp(1.4, 1, ease.out(p));
        } else if (tr.type === 'whip_pan') {
          st.blur = 18 * (1 - e); st.dx = (1 - e) * W * 0.55;
        } else if (tr.type === 'rack_focus') {
          st.opacity = clamp01(0.5 + p); st.blur = 12 * (1 - e);
        } else if (tr.type === 'split_slide') {
          st.dx = (layer.enter === 'left' ? -1 : 1) * (1 - e) * W * 0.5;
        } else if (tr.type === 'match_cut') {
          st.opacity = 1;
        }
      }
      const tau = t - cur.start, length = Math.max(0.4, cur.end - cur.start);
      if (!['structure', 'scrim', 'headline'].includes(layer.type)) st.s *= 1 + AMBIENT_PUSH * Math.min(1, tau / length);
      place(layer, st, cur);
    }

    if (S.ghosts) {
      for (const g of S.ghosts) {
        const gs = ghostState(tr.type, p, e);
        if (g.type === 'headline' && !gs.dx) Object.assign(gs, { opacity: 1 - clamp01(p / 0.35), s: 1, blur: 0 });
        applyGhost(g, gs);
      }
    }
    for (const key of Object.keys(S.live)) {
      if (!shown.has(key)) { S.live[key].node.style.visibility = 'hidden'; S.live[key].node.style.opacity = '0'; }
    }

    // Keep the live rectangle of a shape that the next cut carries away (panels push in slowly).
    const outgoing = S.transitions.find(x => x.from === cur.id && x.type === 'match_cut');
    if (outgoing && outgoing.match) {
      const [key, name] = outgoing.match.from.split('#');
      const shape = S.live[key] && S.live[key].node.querySelector(`[data-anchor="${name}"]`);
      if (shape) {
        const r = shape.getBoundingClientRect();
        S.anchors[outgoing.match.from] = { ...S.anchors[outgoing.match.from], x: r.x, y: r.y, w: r.width, h: r.height };
      }
    }
    // Match cut: a shape travels from the old anchor to the new one.
    if (tr && tr.type === 'match_cut' && tr.match) {
      const a = S.anchors[tr.match.from], b = S.anchors[tr.match.to];
      const target = S.liveBox.querySelector(`[data-anchor="${tr.match.to.split('#')[1]}"]`);
      if (a && b) {
        const m = ease.inout(p);
        const x = lerp(a.x, b.x, m), y = lerp(a.y, b.y, m), w = lerp(a.w, b.w, m), h = lerp(a.h, b.h, m);
        Object.assign(S.traveller.style, { visibility: 'visible', left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px`,
          background: a.colour, borderRadius: p < 0.5 ? a.radius : b.radius, opacity: String(1 - clamp01((p - 0.85) / 0.15)) });
        if (target) target.style.visibility = p >= 1 ? '' : 'hidden';
      }
    } else {
      S.traveller.style.visibility = 'hidden';
    }

    // Cue-driven state inside visible layers.
    for (const key of shown) {
      const L = S.live[key];
      if (!L) continue;
      applyCues(L, t);
      if (L.type === 'headline') revealWords(L, t, cur, tr);
    }
    for (const layer of cur.layers) {
      if (layer.type !== 'structure') continue;
      const st = S.hosts[layer.ref];
      if (!st) continue;
      const wanted = paletteAt(layer.ref, t);
      if (wanted !== st.palette) await applyPalette(st, wanted);
      const changed = renderCamera(st, cameraAt(st, layer, t - cur.start));
      if (changed || st.keyed !== st.cam) {
        await raf2();
        keyStructure(st);
      }
    }

    renderCaption(t);
    renderSweep(t);
    return true;
  }

  // Placement of a layer: top-left and a uniform scale relative to its natural size.
  function stateFor(shot, layer) {
    const rect = slotRect(shot, layer);
    if (layer.type === 'structure') {
      const s = Math.max(rect.w / W, rect.h / H) * (layer.slot === 'left' ? 1.4 : 1);
      return { x: rect.x + rect.w / 2 - (W / 2) * s, y: rect.y + rect.h / 2 - (H / 2) * s, s, rect };
    }
    return { x: rect.x, y: rect.y, s: 1, rect };
  }

  function place(layer, st, shot) {
    const target = stateFor(shot, layer);
    let x = target.x, y = target.y, s = target.s;
    if (st.from) {
      x = lerp(st.from.x, target.x, st.p); y = lerp(st.from.y, target.y, st.p); s = lerp(st.from.s, target.s, st.p);
    }
    const L = S.live[layer.key];
    if (!L) return;
    const n = L.node;
    if (layer.type === 'scrim') {
      n.style.left = '0px'; n.style.top = '0px'; n.style.width = `${W}px`; n.style.height = `${H}px`;
      n.style.transform = 'none';
      n.style.visibility = st.opacity <= 0.001 ? 'hidden' : 'visible';
      n.style.opacity = String(st.opacity);
      n.style.filter = st.blur > 0.2 ? `blur(${st.blur}px)` : 'none';
      return;
    }
    if (layer.type === 'structure') {
      n.style.left = '0px'; n.style.top = '0px'; n.style.width = `${W}px`; n.style.height = `${H}px`;
      n.style.transformOrigin = '0 0';
      n.style.transform = `translate(${x + st.dx}px, ${y + st.dy}px) scale(${s * st.s})`;
      S.placed[layer.key] = { x, y, s, w: W * s, rect: target.rect };
    } else {
      n.style.left = `${target.rect.x}px`;
      n.style.top = `${target.rect.y}px`;
      n.style.width = `${target.rect.w}px`;
      n.style.height = ['scrim', 'pipeline', 'cards', 'end', 'number'].includes(layer.type) ? `${target.rect.h}px` : 'auto';
      if (layer.type === 'chart') n.classList.toggle('hero', layer.slot === 'full');
      n.style.transformOrigin = layer.type === 'scrim' ? '0 0' : '50% 50%';
      n.style.transform = `translate(${x - target.rect.x + st.dx}px, ${y - target.rect.y + st.dy}px) scale(${s * st.s})`;
      S.placed[layer.key] = { x, y, s, w: target.rect.w, rect: target.rect };
    }
    n.style.visibility = st.opacity <= 0.001 ? 'hidden' : 'visible';
    n.style.opacity = String(st.opacity);
    n.style.filter = st.blur > 0.2 ? `blur(${st.blur}px)` : 'none';
  }

  function ghostState(type, p, e) {
    if (type === 'cross_dissolve') return { opacity: 1 - e, s: lerp(1, 0.97, e), blur: 6 * e, dx: 0 };
    if (type === 'push_through') return { opacity: 1 - clamp01((p - 0.4) / 0.6), s: lerp(1, 2.4, ease.in(p)), blur: 18 * p, dx: 0 };
    if (type === 'whip_pan') return { opacity: 1, s: 1, blur: 18 * p, dx: -ease.in(p) * W * 0.55 };
    if (type === 'rack_focus') return { opacity: 1 - e, s: 1, blur: 12 * e, dx: 0 };
    if (type === 'split_slide') return { opacity: 1 - e, s: 1, blur: 0, dx: 0 };
    return { opacity: 0, s: 1, blur: 0, dx: 0 };
  }

  async function ensureGhosts(tr, prev) {
    if (S.ghosts) return;
    const made = [];
    for (const layer of prev.layers) {
      if (layer.type === 'structure') {
        const st = S.hosts[layer.ref];
        if (!st) continue;
        // The live canvas is about to serve the incoming shot, so keep the outgoing image.
        renderCamera(st, cameraAt(st, layer, Math.max(0, tr.at - prev.start)));
        await raf2();
        keyStructure(st);
        const node = document.createElement('canvas');
        node.width = W; node.height = H;
        node.className = 'layer';
        node.getContext('2d').drawImage(st.view, 0, 0);
        const g = stateFor(prev, layer);
        Object.assign(node.style, { left: '0px', top: '0px', width: `${W}px`, height: `${H}px` });
        S.ghostBox.appendChild(node);
        made.push({ node, type: 'structure', x: g.x, y: g.y, s: g.s, origin: '0 0' });
      } else {
        if (tr.type === 'match_cut') continue;
        const L = S.live[layer.key];
        if (!L) continue;
        const node = L.node.cloneNode(true);
        node.style.cssText = L.node.style.cssText;
        S.ghostBox.appendChild(node);
        made.push({ node, type: layer.type, x: 0, y: 0, s: 1, origin: '50% 50%' });
      }
    }
    S.ghosts = made;
  }

  function applyGhost(g, gs) {
    const n = g.node;
    n.style.visibility = gs.opacity <= 0.001 ? 'hidden' : 'visible';
    n.style.opacity = String(gs.opacity);
    n.style.transformOrigin = g.origin;
    n.style.transform = `translate(${g.x + (gs.dx || 0)}px, ${g.y}px) scale(${g.s * (gs.s || 1)})`;
    n.style.filter = gs.blur > 0.2 ? `blur(${gs.blur}px)` : 'none';
  }

  function clearGhosts() {
    if (!S.ghosts) return;
    S.ghostBox.innerHTML = '';
    S.ghosts = null;
  }

  function paletteAt(ref, t) {
    const def = S.hosts[ref] && S.hosts[ref].def;
    let name = def && (def.defaultPalette || Object.keys(def.palettes || {})[0]);
    for (const cue of S.cues) {
      if (cue.at > t) break;
      if (cue.action === 'palette' && cue.key === ref) name = cue.value;
    }
    return name;
  }

  function cueFor(node) {
    const id = node.dataset.cue;
    return S.cues.find(c => c.id === id) || { at: Infinity, within: 0.45 };
  }

  // Cue-driven elements: bars grow, numbers count up, everything else rises in.
  function applyCues(L, t) {
    for (const node of L.cues) {
      const cue = cueFor(node);
      const within = cue.within || 0.45;
      const u = S.measuring ? Infinity : t - cue.at;
      if (u < 0) {
        if (node.classList.contains('bar')) node.style.width = '0px';
        else { node.style.opacity = '0'; node.style.transform = 'translateY(16px)'; }
        continue;
      }
      const e = ease.out(clamp01(u / within));
      if (node.classList.contains('bar')) {
        const track = node.parentElement.getBoundingClientRect().width;
        node.style.width = `${(parseFloat(node.dataset.final) / 100) * track * e}px`;
        node.style.opacity = '1';
      } else if (node.dataset.count) {
        node.textContent = num(parseFloat(node.dataset.count) * e, parseInt(node.dataset.decimals || '0', 10));
        node.style.opacity = String(clamp01(u / 0.2));
        node.style.transform = 'none';
      } else {
        node.style.opacity = String(e);
        node.style.transform = `translateY(${16 * (1 - e)}px)`;
      }
    }
  }

  // Headline words rise in one after another; the underline draws on its own cue.
  function revealWords(L, t, cur, tr) {
    const beat = cur.beatData;
    const start = tr && tr.type !== 're_layout' ? tr.at + 0.08 : beat.start;
    L.node.querySelectorAll('.w').forEach((w, i) => {
      const a = clamp01((t - start - i * 0.06) / 0.4);
      const e = ease.out(a);
      w.style.opacity = String(e);
      w.style.transform = `translateY(${22 * (1 - e)}px)`;
      w.style.filter = a >= 1 ? 'none' : `blur(${6 * (1 - e)}px)`;
    });
    const u = L.node.querySelector('.u');
    if (!u) return;
    const cue = S.cues.find(c => c.action === 'underline' && c.key === L.key);
    const a = cue && !S.measuring ? clamp01((t - cue.at) / 0.5) : (S.measuring ? 1 : 0);
    u.style.width = `${ease.out(a) * 100}%`;
  }

  // Captions follow the speech word by word. A sentence of one or two lines shows whole; a longer
  // sentence slides up so the line being spoken is always the bottom one.
  function renderCaption(t) {
    let beat = null, line = null;
    for (const candidate of S.cfg.beats || []) {
      if (t >= candidate.start - 0.05 && t <= candidate.end + 0.2) beat = candidate;
    }
    if (beat) line = (beat.captions || []).find(c => t >= c.start - 0.05 && t < c.end + 0.05) || null;
    if (!line) {
      if (S.captionLine !== null) { S.captionBox.innerHTML = ''; S.captionLine = null; }
      return;
    }
    const sentence = beat.captions.filter(c => c.group === line.group);
    const shown = sentence.length <= 2 ? sentence : sentence.slice(Math.max(0, line.index - 1), line.index + 1);
    const key = `${beat.id}:${line.group}:${shown.map(c => c.index).join(',')}`;
    if (key !== S.captionLine) {
      S.captionBox.innerHTML = `<div class="caption">${shown.map(c => c.words.map(w =>
        `<span data-s="${w.s}" data-e="${w.e}">${esc(w.w)}</span>`).join(' ')).join('<br>')}</div>`;
      S.captionLine = key;
    }
    const node = S.captionBox.firstChild;
    node.style.opacity = String(clamp01((t - sentence[0].start + 0.05) / 0.12));
    for (const span of node.children.length ? node.querySelectorAll('span') : []) {
      const on = t >= parseFloat(span.dataset.s) - 0.02 && t < parseFloat(span.dataset.e) + 0.04;
      span.classList.toggle('on', on);
    }
  }

  function renderSweep(t) {
    let best = null;
    for (const fx of S.fx) {
      const p = (t - fx.at) / Math.max(1e-6, fx.duration);
      if (p >= 0 && p <= 1) best = p;
    }
    if (best === null) { S.sweep.style.opacity = '0'; return; }
    S.sweep.style.opacity = String(Math.sin(Math.PI * best) * 0.9);
    S.sweep.style.transform = `translateX(${lerp(-0.5, 0.5, ease.inout(best)) * W}px)`;
  }
})();
