/* Stage engine for SCI research explainers (page side).
 *
 * window.SciStage.init(config) builds the page and returns when every structure is loaded.
 * window.SciStage.seek(t) puts the stage at time t (seconds). Nothing animates on its own:
 * every property is a pure function of t, so frames can be captured in any order at a fixed rate.
 * window.SciStage.warm() draws every 3D layer once and steps the stage down while graphics memory is short.
 */
(() => {
  'use strict';

  const W = 1920, H = 1080;
  const S = { ready: false, atomColours: new WeakMap(), groupColours: new WeakMap(), groupIndex: new WeakMap(),
    groupVersion: 0, scenes: {}, losses: 0, handled: 0, level: 0, rebuilt: 0, notes: [], loading: new Set() };
  const stage = (window.SciStage = { init, seek, signature, warm, state: S, scenes: S.scenes });   // scenes: renderers added by stage/scenes/*.js

  // Graphics memory is the stage's scarcest resource. One full-resolution structure is about
  // 400 MB of it, and when the device runs short the browser does not fail one drawing call: it
  // loses every WebGL context in the page at once, and a structure that was on screen a moment
  // ago draws nothing. So every context is watched, and after a loss the stage is built again one
  // step lighter (recover); the frames that follow are the frames that setting would have drawn.
  const CONTEXTS = [];
  let DENSITY = 1;                                      // device pixels per stage pixel (2 for a 4K film)
  const ENGINE_STEPS = [1, 0.75, 0.5, 1 / 3];          // how far the three.js engine steps down after a loss
  const nativeGetContext = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (type, attributes, ...rest) {
    const context = nativeGetContext.call(this, type, attributes, ...rest);
    if (context && type === '2d' && this.__dense && !this.__denseDone) {
      context.scale(this.__dense, this.__dense);       // a picture canvas draws in stage pixels
      this.__denseDone = true;
    }
    if (context && /webgl/i.test(String(type)) && !CONTEXTS.includes(context)) {
      CONTEXTS.push(context);
      // A context that recover() gave up on reports its loss one turn later; it is no longer listed then.
      this.addEventListener('webglcontextlost', () => { if (!S.tearing && CONTEXTS.includes(context)) S.losses += 1; });
    } else if (!context && type === 'webgl2') S.refused = true;      // or the browser would not open one more at all
    return context;
  };
  // True from the moment memory ran short until the stage has been built again.
  const contextLost = () => CONTEXTS.some(gl => gl.isContextLost());

  // A canvas for a picture: `density` device pixels per stage pixel, drawn in stage pixels. Its width and
  // height read and write as stage pixels, so the drawing code never learns about the density.
  function picture(width, height) {
    const canvas = document.createElement('canvas');
    const size = { w: width, h: height };
    const fit = () => {
      canvas.setAttribute('width', String(Math.max(1, Math.round(size.w * DENSITY))));
      canvas.setAttribute('height', String(Math.max(1, Math.round(size.h * DENSITY))));
    };
    Object.defineProperties(canvas, {
      width: { get: () => size.w, set: value => { size.w = Number(value) || 0; fit(); }, configurable: true },
      height: { get: () => size.h, set: value => { size.h = Number(value) || 0; fit(); }, configurable: true },
    });
    fit();
    canvas.__dense = DENSITY;
    return canvas;
  }
  const shortage = () => contextLost() || S.losses !== S.handled || Boolean(S.refused);
  stage.shortage = () => Boolean(shortage());

  // Steps down in structure resolution. The first two steps cost resolution only; the third also
  // drops ambient occlusion and the last the outline, which is the picture the software renderer draws.
  const STEPS = [1, 0.75, 0.5, 1 / 3];
  function quality() {
    const asked = Math.max(0.25, Math.min(1, Number(S.cfg.structure_scale) || 1));
    const steps = [asked, ...STEPS.filter(step => step < asked - 1e-6)];
    const level = Math.min(S.level, steps.length - 1), scale = steps[level];
    return { scale, last: level >= steps.length - 1,
      occlusion: level === 0 ? S.cfg.profile !== 'cpu' : scale > 0.6,
      outline: level === 0 ? S.cfg.outline !== false : scale > 0.4 };
  }

  const SLOTS = {
    top: {
      headline: { x: 88, y: 132, w: 1500, h: 112 },
      hero: { x: 88, y: 250, w: 1744, h: 600 },
      left: { x: 88, y: 250, w: 980, h: 560 },
      under_left: { x: 88, y: 822, w: 980, h: 34 },
      right: { x: 1150, y: 272, w: 682, h: 540 },
      full: { x: 188, y: 250, w: 1544, h: 610 },
      frame: { x: 0, y: 0, w: 1920, h: 1080 },
    },
    lower: {
      headline: { x: 88, y: 700, w: 1000, h: 180 },
      full: { x: 188, y: 230, w: 1544, h: 400 },
      hero: { x: 480, y: 96, w: 1352, h: 836 },
      frame: { x: 0, y: 0, w: 1920, h: 1080 },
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
  const DRIFT = 0.12;            // radians per second when a camera's keys do not move and drift is on
  const REST = 0.04;             // radians per second otherwise: a hold that never looks frozen
  const rest = () => (S.cfg.drift ? DRIFT : REST);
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

  // Scene packs (stage/scenes/*.js) build their own layers; these are the page's small tools for them.
  // A pack that loads a picture hands its promise to `loading`, and no frame is drawn before every
  // picture handed over has arrived, or has had long enough: a broken file never stalls a render.
  const LOAD_GUARD = 10_000;
  const loading = promise => { S.loading.add(promise); promise.catch(() => {}).then(() => S.loading.delete(promise)); return promise; };
  const settled = async () => {
    while (S.loading.size) {
      const arrived = Promise.all([...S.loading]).then(() => false);
      if (await Promise.race([arrived, new Promise(resolve => setTimeout(() => resolve(true), LOAD_GUARD))])) {
        S.loading.clear();
        S.notes.push('a picture did not arrive in time');
      }
    }
  };
  stage.util = { esc, el, ease, clamp01, lerp, num, W, H, SLOTS, loading, canvas: picture, density: 1, engine: 1 };

  /* ------------------------------------------------------------------ init */

  async function init(config) {
    S.cfg = config;
    DENSITY = Math.max(1, Math.min(2, Number(config.density) || 1));
    Object.assign(stage.util, { density: DENSITY, engine: DENSITY });
    S.byId = {};
    S.ghosts = null;
    S.cues = (config.cues || []).slice().sort((a, b) => a.at - b.at);
    Object.assign(S, { losses: 0, handled: 0, level: 0, rebuilt: 0, notes: [], tearing: false, refused: false, warmed: false });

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

    // By default the stage carries only a small epistemic badge; the kicker and the provenance
    // footer come when the storyboard asks for chrome.
    const status = el('div', 'pill', esc((config.chrome && config.chrome.status) || config.status || 'Research explainer'));
    status.id = 'status';
    if (config.chrome) {
      const top = el('div', '', `<span class="kicker">${esc(config.chrome.kicker || 'AGENT SCIENTIST')}</span>`);
      top.id = 'chrome-top';
      top.appendChild(status);
      root.appendChild(top);
      const bottom = el('div', '', `<span>${esc((config.chrome.provenance || []).join(' · '))}</span>` +
        `<span class="status">${esc(config.chrome.credit || '')}</span>`);
      bottom.id = 'chrome-bottom';
      root.appendChild(bottom);
    } else {
      root.appendChild(status);
    }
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

    try {
      await buildContent();
    } catch (error) {
      // Memory ran out while the structures were being opened: warm() then steps down and builds again.
      if (!shortage()) throw error;
    }
    S.ready = true;
    return { shots: S.shots.length, structures: Object.keys(S.hosts).length, duration: config.duration };
  }

  // Everything that holds graphics memory: the layer nodes (scene packs open their WebGL contexts
  // when they build) and one Mol* viewer per structure. Called again after a context is lost.
  async function buildContent() {
    S.live = {}; S.hosts = {}; S.anchors = {}; S.placed = {};
    // Build one node per non-structure layer key.
    for (const shot of S.shots) {
      for (const layer of shot.layers) {
        if (layer.type === 'structure' || S.live[layer.key]) continue;
        const def = (S.cfg.layers || {})[layer.key] || {};
        const node = buildLayer(layer.type, def, layer.key);
        S.liveBox.appendChild(node);
        S.live[layer.key] = { key: layer.key, type: layer.type, node, def, cues: [...node.querySelectorAll('[data-cue]')] };
      }
    }
    measureAnchors();
    for (const def of S.cfg.structures || []) S.hosts[def.ref] = await createStructure(def);
  }

  // Two readable texts that sit on top of each other, anywhere on the stage: a callout over a note, a
  // headline over a title. Dashboard layers are left out: that picture copies a real interface.
  function textOverlaps() {
    const shown = node => {
      let opacity = 1;
      for (let n = node; n && n !== document.body; n = n.parentElement) {
        if (n.style && n.style.visibility === 'hidden') return 0;
        opacity *= parseFloat(getComputedStyle(n).opacity || '1');
      }
      return opacity;
    };
    const boxes = [], found = [];
    for (const [key, L] of Object.entries(S.live)) {
      if (L.type === 'dashboard' || shown(L.node) < 0.5) continue;
      for (const node of L.node.querySelectorAll('*')) {
        if (node.closest('canvas, svg, img, .molstar-host') || shown(node) < 0.5) continue;
        const text = [...node.childNodes].filter(child => child.nodeType === 3).map(child => child.textContent.trim()).join('');
        if (!text) continue;
        const r = node.getBoundingClientRect();
        if (r.width < 8 || r.height < 8) continue;
        for (const other of boxes) {
          if (other.node.contains(node) || node.contains(other.node)) continue;
          const w = Math.min(r.right, other.r.right) - Math.max(r.left, other.r.left);
          const h = Math.min(r.bottom, other.r.bottom) - Math.max(r.top, other.r.top);
          if (w > 2 && h > 2 && w * h > 0.3 * Math.min(r.width * r.height, other.r.width * other.r.height)) {
            const name = `${node.className || node.tagName} over ${other.node.className || other.node.tagName}`;
            if (!found.includes(name)) found.push(name);
          }
        }
        boxes.push({ node, r });
      }
    }
    return found;
  }

  // Drop every drawing surface and build them again one step lighter. A seek is a pure function
  // of time, so the frame drawn afterwards is the frame the lighter setting always draws.
  async function recover() {
    if (S.recovering) return S.recovering;
    S.recovering = (async () => {
      S.handled = S.losses;
      if (quality().last) throw new Error('STAGE_UNSTABLE graphics memory ran short even at the lightest setting');
      S.level += 1;
      S.tearing = true;
      clearGhosts();
      S.ghostBox.innerHTML = '';
      for (const st of Object.values(S.hosts)) { try { st.viewer.dispose(); } catch (error) { /* already gone */ } }
      S.liveBox.innerHTML = '';
      S.mol.innerHTML = '';
      S.live = {}; S.hosts = {};
      for (const gl of CONTEXTS.splice(0)) {
        const lose = gl.getExtension('WEBGL_lose_context');
        if (lose) { try { lose.loseContext(); } catch (error) { /* already lost */ } }
      }
      S.tearing = false;
      await raf2();                                    // the browser releases the memory between frames
      S.refused = false;
      try {
        await buildContent();
      } catch (error) {
        // After a loss the browser may refuse to open a context at all: nothing more can be drawn in
        // this page. The driver then starts over, in software if it has to.
        const why = S.refused ? 'the browser refused to open a new WebGL context' : String(error.message || error).split('\n')[0].slice(0, 120);
        throw new Error(`STAGE_UNSTABLE graphics memory ran short and the stage could not be rebuilt: ${why}`);
      }
      S.rebuilt += 1;
      stage.util.engine = DENSITY * ENGINE_STEPS[Math.min(S.level, ENGINE_STEPS.length - 1)];
      S.notes.push(`graphics memory ran short; structures are drawn at ${Math.round(quality().scale * 100)}% resolution`);
    })();
    try { await S.recovering; } finally { S.recovering = null; }
  }

  // Draw every shot once before the first frame is encoded, so a shortage of graphics memory shows
  // now, while nothing has been rendered, and not in the middle of the film; this is also where the
  // stage looks for two texts lying on top of each other.
  async function warm() {
    const status = () => ({ level: S.level, rebuilt: S.rebuilt, notes: S.notes });
    if (S.warmed && !shortage()) return status();         // called again once the driver has taken a picture
    let rebuilt;
    do {
      rebuilt = S.rebuilt;
      for (const shot of S.shots) {
        {
          await seek(shot.start + Math.min(0.6, (shot.end - shot.start) / 2));
          if (shot.end - shot.start > 1.4) await seek(shot.end - 0.3);   // by then everything the shot reveals is on screen
          const crowded = textOverlaps();                        // two readable texts on top of each other are a fault
          if (crowded.length && !S.notes.some(note => note.includes(`shot ${shot.id}:`))) {
            S.notes.push(`text overlaps in shot ${shot.id}: ${crowded.slice(0, 3).join('; ')}`);
          }
        }
      }
      await raf2();                                    // a loss arrives as an event, one turn later
      if (shortage()) await recover();                 // seek() rebuilt already whenever it saw the loss first
    } while (S.rebuilt !== rebuilt);
    S.warmed = true;
    return status();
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
      // The card carries the conclusion: a short one set large, a long one small enough to read.
      const words = String(def.text || '').split(/\s+/).filter(Boolean).length;
      node.style.setProperty('--end-size', `${words <= 8 ? 76 : words <= 14 ? 60 : 48}px`);
      node.innerHTML = `<div class="rule"></div><div class="big">${esc(def.text || '')}</div>` +
        `<div class="sign"><b>${esc(def.sign || 'AGENT SCIENTIST')}</b>${def.note ? ` · ${esc(def.note)}` : ''}</div>` +
        ((def.sources || []).length && !S.cfg.chrome ? `<div class="sources">${esc(def.sources.join(' · '))}</div>` : '');
    } else if (type === 'scheme') {
      node.appendChild(el('div', 'scheme', (def.compounds || []).map((compound, index) => {
        // An operator arrives together with the compound that follows it, never on its own.
        const operator = index === 0 ? '' : `<span class="op" data-cue="${esc(compound.cue)}">${compound.role === 'product' ? '\u2192' : '+'}</span>`;
        return `${operator}<figure class="compound ${compound.role || ''}" data-cue="${esc(compound.cue)}"><img alt="" src="${compound.image}">` +
          `<figcaption>${esc(compound.label || '')}${compound.note ? `<small>${esc(compound.note)}</small>` : ''}</figcaption></figure>`;
      }).join('')));
    } else if (type === 'scrim') {
      node.className = 'layer scrim';
    } else if (type === 'statement') {
      node.innerHTML = `<div class="statement">${esc(def.text || '')}</div>`;
    } else if (S.scenes[type]) {
      node.remove();
      return S.scenes[type].build(def, key);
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
    if (def.style === 'ball_and_stick' && stage.models && def.geometry) return createModel(def);
    const host = el('div', 'molstar-host');
    const id = 'mol-' + def.ref;
    host.id = id;
    const q = quality();                              // fewer pixels after a loss; no GPU: fewer pixels, no ambient occlusion
    const scale = q.scale;
    const pixels = scale * DENSITY;                      // what the viewer draws, per stage pixel
    host.style.width = `${Math.round(W * pixels)}px`; host.style.height = `${Math.round(H * pixels)}px`;
    S.mol.appendChild(host);
    const viewer = await window.molstar.Viewer.create(id, VIEWER_OPTIONS);
    const plugin = viewer.plugin;
    if (!plugin.canvas3d) throw new Error('Mol* could not start WebGL for ' + def.ref);
    if (def.style === 'ball_and_stick') ensureAtomTheme(plugin);
    if (def.pose) ensureGroupTheme(plugin);
    await viewer.loadStructureFromData(def.data, def.format || 'pdb');
    const structure = plugin.managers.structure.hierarchy.current.structures[0];
    if (!structure) throw new Error('Mol* loaded no structure for ' + def.ref);
    if (def.pose) await applyPose(plugin, structure);
    const canvas = plugin.canvas3d;
    const props = { ...canvas.props };
    canvas.setProps({
      postprocessing: { ...props.postprocessing, occlusion: q.occlusion ? { name: 'on', params: OCCLUSION } : { name: 'off', params: {} },
        outline: { name: q.outline ? 'on' : 'off', params: q.outline ? OUTLINE : {} } },
      renderer: { ...props.renderer, transparentBackground: false, backgroundColor: STAGE_COLOUR },
      camera: { ...props.camera, helper: { ...props.camera.helper, axes: { name: 'off', params: {} } } },
    });
    canvas.commit(true);
    canvas.requestCameraReset({ durationMs: 0 });
    await raf2();
    const base = canvas.camera.getSnapshot();
    const view = picture(W, H);
    view.className = 'layer structure-view';
    S.liveBox.prepend(view);
    const st = { def, host, view, plugin, canvas, viewer, structure, base, palette: null, cam: '', keyed: null, offset: [0, 0, 0], focus: [0, 0, 0] };
    const centre = def.centre || base.target;
    st.offset = base.target.map((n, i) => n - centre[i]);
    if (def.pose) st.offset = [0, 0, 0];              // a pose keeps the file's own coordinates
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
    const image = ctx.getImageData(0, 0, Math.round(W * DENSITY), Math.round(H * DENSITY)), data = image.data;
    // The picture also fades out toward its own edges, so a ribbon or a loop that leaves the canvas
    // dissolves instead of ending on a straight line.
    const featherX = W * 0.09, featherY = H * 0.09, columns = Math.round(W * DENSITY);
    for (let p = 0; p < data.length; p += 4) {
      const distance = Math.max(Math.abs(data[p] - 11), Math.abs(data[p + 1] - 17), Math.abs(data[p + 2] - 30));
      if (distance < 14) data[p + 3] = distance <= 2 ? 0 : ((distance - 2) * 255 / 12) | 0;
      if (!data[p + 3]) continue;
      const pixel = p >> 2, x = (pixel % columns) / DENSITY, y = ((pixel / columns) | 0) / DENSITY;
      const edge = Math.min(x / featherX, (W - x) / featherX, y / featherY, (H - y) / featherY, 1);
      if (edge < 1) data[p + 3] = (data[p + 3] * edge * edge * (3 - 2 * edge)) | 0;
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

  // A small molecule is drawn by the three.js engine (stage/three/cinema.js) in the material of the
  // film's opening, driven through the same camera and palette calls as a Mol* viewer. Without that
  // engine it is a Mol* viewer like any other structure.
  async function createModel(def) {
    const q = quality();
    const scale = q.scale;
    const model = stage.models.create(def, { scale: scale * DENSITY, engine: stage.util.engine });
    const host = el('div', 'molstar-host');
    host.id = 'model-' + def.ref;
    host.style.width = `${Math.round(W * scale * DENSITY)}px`; host.style.height = `${Math.round(H * scale * DENSITY)}px`;
    host.appendChild(model.canvas);
    S.mol.appendChild(host);
    const view = picture(W, H);
    view.className = 'layer structure-view';
    S.liveBox.prepend(view);
    const base = model.base;
    const st = { def, host, view, model, viewer: { dispose() {} }, plugin: null, structure: null, base, palette: null, cam: '', keyed: null,
      offset: [0, 0, 0], focus: [0, 0, 0],
      canvas: { props: {}, setProps() {}, requestCameraReset() {}, commit() { model.draw(); },
        camera: { getSnapshot: () => base, setState(next) { model.state = next; } } } };
    const centre = def.centre || base.target;
    st.offset = base.target.map((n, i) => n - centre[i]);
    st.focus = (def.focus && def.focus.interface) || centre;
    S.atomColours.set(def, def.palettes[def.defaultPalette]);
    await applyPalette(st, def.defaultPalette || Object.keys(def.palettes || {})[0]);
    S.live[def.ref] = { key: def.ref, type: 'structure', node: view, cues: [] };
    return st;
  }

  async function applyPalette(st, name) {
    if (!name || st.palette === name) return;
    if (st.def.pose) {                        // per-residue palettes are named outside def.palettes
      await applyResiduePalette(st, name);
      st.palette = name;
      st.cam = '';
      return;
    }
    if (!st.def.palettes || !st.def.palettes[name]) return;
    if (st.model) {
      st.model.palette(name);
      st.palette = name;
      st.cam = '';
      return;
    }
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

  // A pose shot shows the pocket: the receptor as a cartoon, the ligand as ball-and-stick, water
  // and ions out of the picture.
  async function applyPose(plugin, entry) {
    await plugin.builders.structure.representation.applyPreset(entry.cell, 'preset-structure-representation-polymer-and-ligand',
      { ignoreHydrogens: true, theme: { carbonColor: 'element-symbol' } });
    const hidden = entry.components.filter(c => /static-(water|ion|lipid|coarse)/.test(String(c.key)));
    if (hidden.length) plugin.managers.structure.component.toggleVisibility(hidden);
  }

  // Whole residues take one colour each, from a per-residue palette the pipeline prepares for a
  // pose shot. Mol* refreshes a representation only when the theme's context hash changes, so
  // every palette change bumps a version that the theme reports back.
  function ensureGroupTheme(plugin) {
    const registry = plugin.representation.structure.themes.colorThemeRegistry;
    try {
      registry.add({
        name: 'video-groups', label: 'Video groups', category: 'Misc',
        factory: ctx => {
          const colours = S.groupColours.get(ctx.structure.model);
          const version = S.groupVersion;
          return {
            factory: () => null,
            granularity: 'group',                 // in a cartoon unit every residue is its own group
            preferSmoothing: false,
            props: { version }, contextHash: String(version), description: 'Video groups',
            color: location => {
              if (!colours) return 0xaaaaaa;
              const [r, g, b] = colours[Math.min(residueIndex(location), colours.length - 1)] || colours[0];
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

  // The residue a colour is asked for: the atom's residue, in the model's own residue order.
  function residueIndex(location) {
    const unit = location.unit;
    if (!unit) return 0;
    const segments = unit.model.atomicHierarchy.residueAtomSegments;
    return segments ? segments.index[atomIndex(location)] || 0 : 0;
  }

  // Per-residue palettes are keyed by residue identity ("MET769.A"), so the pipeline never has to
  // agree with Mol* about residue numbering. The theme colours only the receptor's cartoon: the
  // ligand keeps its element colours.
  async function applyResiduePalette(st, name) {
    const map = st.def.residuePalettes && st.def.residuePalettes[name];
    if (!map) return;
    const model = st.structure.cell.obj.data.model;
    const hier = model.atomicHierarchy;
    const count = hier.residueAtomSegments.count;
    let keys = S.groupIndex.get(model);
    if (!keys) {
      keys = {};
      const chainField = hier.chains.auth_asym_id ? 'auth_asym_id' : 'label_asym_id';
      for (let r = 0; r < count; r++) {
        const atom = hier.residueAtomSegments.offsets[r];
        const chain = hier.chainAtomSegments.index[atom];
        const code = `${hier.residues.auth_seq_id.value(r)}.${hier.chains[chainField].value(chain)}`.toUpperCase();
        if (!(code in keys)) keys[code] = r;                 // the first alternate location stands for the residue
      }
      S.groupIndex.set(model, keys);
    }
    const [dr, dg, db] = map.default || [0.5, 0.5, 0.5];
    const colours = Array.from({ length: count }, () => [dr, dg, db]);
    for (const [residue, rgb] of Object.entries(map)) {
      if (residue === 'default') continue;
      const code = /^(?:[A-Za-z]+)?(\d+[A-Za-z]?)\.(.+)$/.exec(residue);   // "MET769.A" is the residue, "769.A" is its key
      const index = code ? keys[`${code[1]}.${code[2]}`.toUpperCase()] : undefined;
      if (index !== undefined) colours[index] = rgb;
    }
    S.groupColours.set(model, colours);
    S.groupVersion = (S.groupVersion || 0) + 1;
    ensureGroupTheme(st.plugin);
    const components = st.plugin.managers.structure.hierarchy.current.structures[0].components;
    const polymer = components.filter(c => String(c.key) === 'structure-component-static-polymer');
    await st.plugin.managers.structure.component.updateRepresentationsTheme(
      polymer.length ? polymer : components, { color: 'video-groups' });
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
    const drift = motionless ? rest() * Math.max(0, tau - first[0]) : 0;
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

  // Puts the stage at time t. Returns false outside the film and 'rebuilt' when a lost context was
  // replaced during the call; the driver then draws the last few frames again.
  async function seek(t) {
    if (!S.ready) return false;
    if (shortage()) { await recover(); await seek(t); return 'rebuilt'; }
    await settled();                                  // no frame before every picture a pack asked for has arrived
    try {
      if (await drawAt(t) === false) return false;
    } catch (error) {
      // A drawing call that ran into the loss is not a fault of the film: build again and draw once more.
      if (!shortage()) throw error;
      await recover(); await seek(t); return 'rebuilt';
    }
    if (shortage()) { await recover(); await seek(t); return 'rebuilt'; }
    return true;
  }

  async function drawAt(t) {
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
          // The outgoing picture is gone before the incoming one can be read, so no two texts ever
          // sit on top of each other (a caption over a callout, two headlines in one place).
          st.opacity = ease.in(clamp01((p - 0.4) / 0.6)); st.s = lerp(1.03, 1, e);
        } else if (tr.type === 'handover') {
          // The dashboard zoomed into a card; the next picture opens out of that card while the
          // dashboard grows past the camera, so the camera never stops moving.
          if (layer.type === 'structure') { st.s = lerp(0.8, 1, ease.out(p)); st.opacity = clamp01((p - 0.1) / 0.5); }
          else { st.opacity = ease.in(clamp01((p - 0.5) / 0.5)); st.dy = 14 * (1 - e); }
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
      // The push advances in 24 small steps, so frames between steps are identical and can be encoded once.
      if (!['structure', 'scrim', 'headline', 'statement'].includes(layer.type)) st.s *= 1 + AMBIENT_PUSH * Math.min(1, Math.floor(Math.min(1, tau / length) * 24) / 24);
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

    // Scene packs draw their own picture: a pure function of time, like everything else.
    for (const layer of cur.layers) {
      const scene = S.scenes[layer.type], live = S.live[layer.key];
      if (scene && scene.frame && live) scene.frame(live, layer, t);
    }
    renderCaption(t);
    renderSweep(t);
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
      n.style.height = ['scrim', 'pipeline', 'cards', 'end', 'number', 'table'].includes(layer.type) ? `${target.rect.h}px` : 'auto';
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
    if (type === 'cross_dissolve') return { opacity: 1 - ease.out(clamp01(p / 0.6)), s: lerp(1, 0.97, e), blur: 6 * e, dx: 0 };
    if (type === 'handover') return { opacity: 1 - ease.in(clamp01(p / 0.55)), s: lerp(1, 1.28, ease.in(p)), blur: 10 * e, dx: 0 };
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
        const node = picture(W, H);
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
        const scene = S.scenes[layer.type];
        const node = scene && scene.snapshot ? scene.snapshot(L) : L.node.cloneNode(true);   // a canvas needs its own copy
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
    const start = tr && tr.type !== 're_layout' ? tr.at + (tr.type === 'cross_dissolve' ? 0.36 * tr.duration : tr.type === 'handover' ? 0.5 * tr.duration : 0.08) : beat.start;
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
    if (!S.cfg.captions) {                                      // captions are a file unless asked for on screen
      if (S.captionLine !== null) { S.captionBox.innerHTML = ''; S.captionLine = null; }
      return;
    }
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

  // A fingerprint of everything on screen. Equal fingerprints mean an identical frame, and the
  // driver then encodes the previous picture again instead of capturing a new one.
  function signature() {
    let hash = 5381;
    const add = value => { for (let i = 0; i < value.length; i++) hash = ((hash << 5) + hash + value.charCodeAt(i)) | 0; };
    for (const [key, L] of Object.entries(S.live)) {
      if (L.node.style.visibility === 'hidden' || L.node.style.opacity === '0') continue;
      add(key + L.node.style.cssText);
      const scene = S.scenes[L.type];
      if (scene) add(scene.signature ? String(scene.signature(L)) : String(Math.random()));
    }
    for (const st of Object.values(S.hosts)) add((st.cam || '') + (st.keyed || '') + (st.fitKey || ''));
    for (const g of S.ghosts || []) add(g.node.style.cssText);
    add(S.captionBox.innerHTML + S.traveller.style.cssText + S.sweep.style.cssText);
    return String(hash);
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
