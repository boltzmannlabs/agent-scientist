// Image scene pack (page side): a still illustration that moves.
//
// A slow camera move over the still (push in, pan, or a zoom toward a point), optional depth
// parallax through a WebGL fragment shader, a few soft particles, a light bloom that breathes,
// and the "Illustrative" label the pipeline keeps on invented artwork. `frame(live, layer, t)` is
// a pure function of t: the camera, every particle and both breaths come from t and a generator
// seeded once per layer, so frames can be captured in any order.
//
// The picture is drawn once, at its own resolution, into an oversized canvas that mirrors the
// picture outward past its edges (so a scale-1 framing in a wide slot is never an empty bar).
// The camera then samples a window of that canvas; pixels are never resampled twice and are never
// blurred. Without WebGL, or on the `cpu` profile, the same window is drawn on a plain 2D canvas
// and the parallax is skipped.
(() => {
  'use strict';
  const S = window.SciStage;
  const R = S.scenes || (S.state && S.state.scenes);   // the renderer registry (stage.js exposes it; older builds kept it on state)
  const TAU = Math.PI * 2;
  const PARALLAX = 0.035;        // how far near pixels slide past far ones, as a share of the frame
  const LOAD_GUARD = 8000;       // ms before init() stops waiting for a picture

  document.head.appendChild(S.util.el('style', '', `
    .layer.image { overflow: hidden; background: #060a12; }
    .layer.image canvas { position: absolute; left: 0; top: 0; width: 100%; height: 100%; display: block; }
    .layer.image .tag { position: absolute; right: 16px; bottom: 12px; font-size: 22px; line-height: 1.2;
      color: rgba(255, 255, 255, .74); letter-spacing: .16em; text-transform: uppercase;
      text-shadow: 0 1px 10px rgba(0, 0, 0, .6); pointer-events: none; }
  `));

  // ---------------------------------------------------------------- helpers
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const frac01 = v => v - Math.floor(v);
  const smooth = (a, b, v) => { const x = clamp((v - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
  const hashKey = text => { let h = 2166136261; for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; };
  const mulberry32 = seed => () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };

  // Stills must be deterministic, so init() waits (once, briefly) for the pictures this pack loads.
  const pending = new Set();
  const loadPicture = (src, handler) => {
    const image = new Image();
    const done = new Promise(resolve => {
      const finish = ok => { pending.delete(done); resolve(ok); };
      image.onload = () => { handler && handler(image); finish(true); };
      image.onerror = () => finish(false);
      image.src = src;
    });
    pending.add(done);
    if (S.util && S.util.loading) S.util.loading(done);   // the stage draws no frame until the picture is there
    return done;
  };
  if (!S.__imagePreload && typeof S.init === 'function') {
    const inner = S.init;
    S.__imagePreload = true;
    S.init = async function (config) {
      const result = await inner.call(this, config);
      // Setup, not a frame: a timeout here only bounds a broken file, it never touches frame(t).
      await Promise.race([Promise.all([...pending]), new Promise(r => setTimeout(r, LOAD_GUARD))]);
      return result;
    };
  }

  const camAt = (def, p) => {
    const e = (S.util.ease[def.ease || 'inout'] || S.util.ease.inout)(S.util.clamp01(p));
    const from = def.move && def.move.from || [0.5, 0.5, 1];
    const to = def.move && def.move.to || [0.54, 0.46, 1.12];
    return { cx: S.util.lerp(from[0], to[0], e), cy: S.util.lerp(from[1], to[1], e), s: S.util.lerp(from[2], to[2], e) };
  };

  // The mirror padding that keeps every framing of the move inside drawn picture: the worst
  // overshoot of the window past the picture's edges along the whole eased path, plus a margin.
  function padFor(def, w, h, w0, h0) {
    const fit = Math.min(w / w0, h / h0);
    let px = 0, py = 0;
    for (let step = 0; step <= 16; step++) {
      const cam = camAt(def, step / 16);
      const halfX = w / (2 * fit * cam.s), halfY = h / (2 * fit * cam.s);
      px = Math.max(px, halfX - cam.cx * w0, cam.cx * w0 + halfX - w0);
      py = Math.max(py, halfY - cam.cy * h0, cam.cy * h0 + halfY - h0);
    }
    return [Math.min(w0, Math.ceil(px) + 2), Math.min(h0, Math.ceil(py) + 2)];
  }

  // The oversized canvas: the picture in the middle, mirrored outward on every side.
  function buildSource(st) {
    const { img, w0, h0, padX, padY } = st;
    const canvas = document.createElement('canvas');
    canvas.width = st.srcW = w0 + 2 * padX;
    canvas.height = st.srcH = h0 + 2 * padY;
    const g = canvas.getContext('2d');
    g.imageSmoothingEnabled = false;                    // every tile is a 1:1 copy
    g.drawImage(img, padX, padY, w0, h0);
    const strip = (sx, sy, sw, sh, flipX, flipY, dx, dy) => {
      if (sw <= 0 || sh <= 0) return;
      g.save();
      g.translate(flipX ? dx + sw : dx, flipY ? dy + sh : dy);
      g.scale(flipX ? -1 : 1, flipY ? -1 : 1);
      g.drawImage(img, sx, sy, sw, sh, 0, 0, sw, sh);
      g.restore();
    };
    const top = 0, mid = padY, bot = padY + h0;         // destination rows
    const left = 0, cen = padX, right = padX + w0;      // destination columns
    // sides: each bar mirrors the picture's adjacent edge, so it continues at its inner seam
    strip(0, 0, padX, h0, true, false, left, mid);           // left bar mirrors the left edge
    strip(w0 - padX, 0, padX, h0, true, false, right, mid);  // right bar mirrors the right edge
    strip(0, 0, w0, padY, false, true, cen, top);            // top bar mirrors the top edge
    strip(0, h0 - padY, w0, padY, false, true, cen, bot);    // bottom bar mirrors the bottom edge
    // corners mirror their own corner on both axes, matching both adjoining bars
    strip(0, 0, padX, padY, true, true, left, top);
    strip(w0 - padX, 0, padX, padY, true, true, right, top);
    strip(0, h0 - padY, padX, padY, true, true, left, bot);
    strip(w0 - padX, h0 - padY, padX, padY, true, true, right, bot);
    return canvas;
  }

  // ------------------------------------------------------------------- WebGL
  const VERTEX = `
    attribute vec2 a;
    varying vec2 v_uv;
    void main() { v_uv = vec2(a.x * 0.5 + 0.5, 0.5 - a.y * 0.5); gl_Position = vec4(a, 0.0, 1.0); }`;
  const FRAGMENT = `
    precision highp float;
    uniform sampler2D uPhoto; uniform sampler2D uDepth;
    uniform vec2 uOrigin; uniform vec2 uWin; uniform vec2 uCanvas; uniform vec2 uPad;
    uniform vec2 uImage; uniform float uPar; uniform float uD0;
    varying vec2 v_uv;
    void main() {
      vec2 px = uOrigin + v_uv * uWin;                     // this pixel, in padded-canvas px
      vec2 uvImage = (px - uPad) / uImage;                 // the same point over the picture
      float near = texture2D(uDepth, uvImage).r;           // mirrored past the edges by the sampler
      vec2 shift = (v_uv - 0.5) * (near - uD0) * uPar;     // near parts slide past far ones
      vec2 uv = clamp((px + shift * uWin) / uCanvas, 0.0, 1.0);
      gl_FragColor = texture2D(uPhoto, uv);
    }`;

  function makeGL(canvas) {
    const gl = canvas.getContext('webgl', { preserveDrawingBuffer: true, antialias: false, alpha: false })
      || canvas.getContext('experimental-webgl', { preserveDrawingBuffer: true, alpha: false });
    if (!gl) return null;
    const compile = (type, text) => {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      return gl.getShaderParameter(shader, gl.COMPILE_STATUS) ? shader : null;
    };
    const vs = compile(gl.VERTEX_SHADER, VERTEX), fs = compile(gl.FRAGMENT_SHADER, FRAGMENT);
    if (!vs || !fs) return null;
    const program = gl.createProgram();
    gl.attachShader(program, vs);
    gl.attachShader(program, fs);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
    gl.useProgram(program);
    const quad = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const where = gl.getAttribLocation(program, 'a');
    gl.enableVertexAttribArray(where);
    gl.vertexAttribPointer(where, 2, gl.FLOAT, false, 0, 0);
    const u = {};
    for (const name of ['uOrigin', 'uWin', 'uCanvas', 'uPad', 'uImage', 'uPar', 'uD0', 'uPhoto', 'uDepth']) {
      u[name] = gl.getUniformLocation(program, name);
    }
    gl.uniform1i(u.uPhoto, 0);                          // unit 0 carries the picture
    gl.uniform1i(u.uDepth, 1);                          // unit 1 the nearness map
    const texture = wrap => {
      const t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, wrap);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, wrap);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      return t;
    };
    // The depth map mirrors, because the canvas filler around the picture is itself mirrored: the
    // filler then reads the depth of the pixels it duplicates, and nothing shears at the seam.
    return { gl, program, u, photo: texture(gl.CLAMP_TO_EDGE), depthMap: texture(gl.MIRRORED_REPEAT), lost: false };
  }

  // ------------------------------------------------------------------- scene
  const stateOf = new WeakMap();

  function averageTint(img) {
    try {
      const probe = document.createElement('canvas');
      probe.width = probe.height = 8;
      const g = probe.getContext('2d');
      g.drawImage(img, 0, 0, 8, 8);
      const d = g.getImageData(0, 0, 8, 8).data;
      let r = 0, gg = 0, b = 0;
      for (let i = 0; i < d.length; i += 4) { r += d[i]; gg += d[i + 1]; b += d[i + 2]; }
      const n = d.length / 4;
      return [Math.round(r / n), Math.round(gg / n), Math.round(b / n)];
    } catch { return [200, 214, 235]; }
  }

  R.image = {
    build(def, key) {
      const node = S.util.el('div', 'layer image');
      const photo = document.createElement('canvas');
      const fx = document.createElement('canvas');
      const tag = S.util.el('span', 'tag');
      tag.textContent = def.label || 'Illustrative';      // the pipeline labels invented artwork, always
      node.appendChild(photo);
      node.appendChild(fx);
      node.appendChild(tag);
      const onCpu = S.state && S.state.cfg && S.state.cfg.profile === 'cpu';
      const st = { node, photo, fx, key, def, img: null, glMode: null, gl: null,
        w0: +def.w || 1920, h0: +def.h || 1080, padX: 0, padY: 0, srcW: 0, srcH: 0,
        src: null, depthPixels: null, tint: [200, 214, 235], sprite: null, sized: '' };

      loadPicture(def.src || '', image => {
        st.img = image;
        st.tint = averageTint(image);
        st.sprite = null;                                 // rebuild the sprite in the picture's colour
        st.srcKey = null;                      // rebuild the oversized canvas
      });
      if (def.depth) {
        loadPicture(def.depth, image => {
          try {
            const small = document.createElement('canvas');
            small.width = image.naturalWidth;
            small.height = image.naturalHeight;
            const g = small.getContext('2d');
            g.drawImage(image, 0, 0);
            st.depthPixels = g.getImageData(0, 0, small.width, small.height);
            st.srcKey = null;
          } catch { st.depthPixels = null; }
        });
      }
      // WebGL is only used for the parallax move, which needs both a depth map and a parallax strength;
      // a plain picture keeps its canvas 2D and does not hold one of the browser's few WebGL contexts.
      if (!onCpu && def.parallax && def.depth) {
        st.gl = makeGL(photo);
        if (st.gl && photo.addEventListener) {
          photo.addEventListener('webglcontextlost', event => { event.preventDefault(); st.gl.lost = true; }, false);
          // the driver took its context back: re-uploading on restore keeps the move alive
          photo.addEventListener('webglcontextrestored', () => { st.gl.lost = false; st.srcKey = null; }, false);
        }
      }
      st.g2 = photo.getContext('2d');                     // null while WebGL owns the canvas
      st.gf = fx.getContext('2d');
      st.glMode = () => Boolean(st.gl && !st.gl.lost && st.depthPixels && def.parallax && st.g2 === null);
      stateOf.set(node, st);
      return node;
    },

    frame(live, layer, t) {
      const st = stateOf.get(live.node);
      if (!st) return;
      const def = live.def;
      const slots = S.util.SLOTS[def.layout || 'top'] || S.util.SLOTS.top;
      const rect = slots[layer.slot || 'hero'] || S.util.SLOTS.top.hero;
      st.node.style.height = `${rect.h}px`;      // place() resets it to auto on every seek
      if (!st.img || !st.img.complete || !st.img.naturalWidth) return;
      const w = Math.max(2, Math.round(rect.w)), h = Math.max(2, Math.round(rect.h));
      const size = `${w}x${h}`;
      if (st.sized !== size) {
        st.photo.width = w; st.photo.height = h;
        st.fx.width = w; st.fx.height = h;
        st.sized = size;
        st.srcKey = null;
      }
      const srcKey = `${size}|${st.depthPixels ? 'd' : ''}`;
      if (st.srcKey !== srcKey || !st.src) {
        const [padX, padY] = padFor(def, w, h, st.w0, st.h0);
        st.padX = padX; st.padY = padY;
        st.src = buildSource(st);
        if (st.gl && !st.gl.lost) uploadTextures(st);
        st.srcKey = srcKey;
      }

      const tau = Math.max(0, t - (+def.start || 0));
      const p = S.util.clamp01(tau / Math.max(0.4, +def.len || 6));
      const cam = camAt(def, p);
      const fit = Math.min(w / st.w0, h / st.h0);
      const winW = w / (fit * cam.s), winH = h / (fit * cam.s);
      const ox = clamp(cam.cx * st.w0 + st.padX - winW / 2, 0, Math.max(0, st.srcW - winW));
      const oy = clamp(cam.cy * st.h0 + st.padY - winH / 2, 0, Math.max(0, st.srcH - winH));

      if (st.glMode()) drawGL(st, w, h, ox, oy, winW, winH, cam);
      else if (st.g2) {
        st.g2.fillStyle = '#060a12';                      // safety: the gate keeps the window inside
        st.g2.fillRect(0, 0, w, h);
        st.g2.imageSmoothingEnabled = true;               // scale up smoothly, never with a blur filter
        st.g2.imageSmoothingQuality = 'high';
        st.g2.drawImage(st.src, ox, oy, winW, winH, 0, 0, w, h);
      }
      drawFx(st, w, h, ox, oy, winW, winH, cam, t);
    },

    snapshot(live) {
      const st = stateOf.get(live.node);
      const out = document.createElement('canvas');
      if (!st) return out;
      out.width = st.photo.width || 2;
      out.height = st.photo.height || 2;
      out.className = 'layer';
      const g = out.getContext('2d');
      g.drawImage(st.photo, 0, 0);
      g.drawImage(st.fx, 0, 0);
      return out;
    },
  };

  function uploadTextures(st) {
    const { gl } = st;
    gl.gl.bindTexture(gl.gl.TEXTURE_2D, st.gl.photo);
    gl.gl.texImage2D(gl.gl.TEXTURE_2D, 0, gl.gl.RGB, gl.gl.RGB, gl.gl.UNSIGNED_BYTE, st.src);
    if (st.depthPixels) {
      gl.gl.bindTexture(gl.gl.TEXTURE_2D, st.gl.depthMap);
      const bytes = new Uint8Array(st.depthPixels.data.buffer, st.depthPixels.data.byteOffset, st.depthPixels.data.length);
      gl.gl.texImage2D(gl.gl.TEXTURE_2D, 0, gl.gl.RGBA, st.depthPixels.width, st.depthPixels.height, 0,
        gl.gl.RGBA, gl.gl.UNSIGNED_BYTE, bytes);
    }
  }

  function depthAt(st, cx, cy) {
    if (!st.depthPixels) return 0.5;
    const { width, height, data } = st.depthPixels;
    const ix = clamp(Math.round(cx * (width - 1)), 0, width - 1);
    const iy = clamp(Math.round(cy * (height - 1)), 0, height - 1);
    return data[(iy * width + ix) * 4] / 255;             // nearness at the focus: bright means near
  }

  function drawGL(st, w, h, ox, oy, winW, winH, cam) {
    const { gl } = st.gl;
    gl.viewport(0, 0, w, h);
    gl.uniform2f(st.gl.u.uOrigin, ox, oy);
    gl.uniform2f(st.gl.u.uWin, winW, winH);
    gl.uniform2f(st.gl.u.uCanvas, st.srcW, st.srcH);
    gl.uniform2f(st.gl.u.uPad, st.padX, st.padY);
    gl.uniform2f(st.gl.u.uImage, st.w0, st.h0);
    gl.uniform1f(st.gl.u.uPar, PARALLAX);
    gl.uniform1f(st.gl.u.uD0, depthAt(st, cam.cx, cam.cy));
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, st.gl.photo);
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, st.gl.depthMap);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  // The atmosphere: a bloom glued to its point of the picture through the camera, soft particles
  // from the seeded generator, and a quiet vignette. Everything is a function of t.
  function drawFx(st, w, h, ox, oy, winW, winH, cam, t) {
    const g = st.gf;
    if (!g) return;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, w, h);
    const [tr, tg, tb] = st.tint;
    const warm = [Math.round(0.55 * tr + 0.45 * 255), Math.round(0.55 * tg + 0.45 * 255), Math.round(0.55 * tb + 0.45 * 255)];

    // the bloom: two soft discs that breathe slowly, at the light's own point of the picture
    const light = st.def.light || [0.5, 0.4];
    const gx = clamp(((light[0] * st.w0 + st.padX) - ox) / winW, -0.4, 1.4) * w;
    const gy = clamp(((light[1] * st.h0 + st.padY) - oy) / winH, -0.4, 1.4) * h;
    const breath = 1 + 0.07 * Math.sin(TAU * t / 5.9);
    const radius = 0.46 * Math.min(w, h) * breath;
    const halo = 0.16 + 0.05 * Math.sin(TAU * t / 8.3 + 1.1);
    g.globalCompositeOperation = 'lighter';
    g.globalAlpha = halo;
    let glow = g.createRadialGradient(gx, gy, 0, gx, gy, radius);
    glow.addColorStop(0, `rgba(${warm[0]}, ${warm[1]}, ${warm[2]}, 0.9)`);
    glow.addColorStop(0.4, `rgba(${warm[0]}, ${warm[1]}, ${warm[2]}, 0.28)`);
    glow.addColorStop(1, 'rgba(0, 0, 0, 0)');
    g.fillStyle = glow;
    g.fillRect(gx - radius, gy - radius, radius * 2, radius * 2);
    g.globalAlpha = halo * 1.5;
    const core = g.createRadialGradient(gx, gy, 0, gx, gy, radius * 0.32);
    core.addColorStop(0, 'rgba(255, 248, 235, 0.85)');
    core.addColorStop(1, 'rgba(255, 248, 235, 0)');
    g.fillStyle = core;
    g.fillRect(gx - radius * 0.32, gy - radius * 0.32, radius * 0.64, radius * 0.64);

    // particles: soft round sprites, wrapped across the frame, fading in from the edges
    if (!st.sprite) {
      const spriteCanvas = document.createElement('canvas');
      spriteCanvas.width = spriteCanvas.height = 64;
      const sg = spriteCanvas.getContext('2d');
      const dot = sg.createRadialGradient(32, 32, 0, 32, 32, 32);
      const soft = [Math.round(0.45 * tr + 0.55 * 255), Math.round(0.45 * tg + 0.55 * 255), Math.round(0.45 * tb + 0.55 * 255)];
      dot.addColorStop(0, `rgba(${soft[0]}, ${soft[1]}, ${soft[2]}, 0.9)`);
      dot.addColorStop(0.35, `rgba(${soft[0]}, ${soft[1]}, ${soft[2]}, 0.30)`);
      dot.addColorStop(1, 'rgba(0, 0, 0, 0)');
      sg.fillStyle = dot;
      sg.fillRect(0, 0, 64, 64);
      st.sprite = spriteCanvas;
    }
    const onCpu = S.state && S.state.cfg && S.state.cfg.profile === 'cpu';
    const count = Math.max(0, Math.min(onCpu ? 14 : 120, +st.def.particles || 0));
    const rand = mulberry32(hashKey(st.key));
    for (let i = 0; i < count; i++) {
      const x0 = rand(), y0 = rand(), vx = (rand() - 0.5) * 0.02, vy = -(0.008 + rand() * 0.02);
      const sway = 0.006 + rand() * 0.018, swayF = 0.2 + rand() * 0.5, phase = rand() * TAU;
      const span = 0.006 + rand() * 0.012, alpha = 0.08 + rand() * 0.22, twF = 0.15 + rand() * 0.4, twP = rand() * TAU;
      const x = frac01(x0 + vx * t), y = frac01(y0 + vy * t);
      const fade = smooth(0, 0.06, x) * smooth(1, 0.94, x) * smooth(0, 0.06, y) * smooth(1, 0.94, y);
      if (fade <= 0) continue;
      const px = (x + Math.sin(TAU * swayF * t + phase) * sway) * w;
      const py = y * h;
      const size = span * h * (1 + 0.25 * Math.sin(TAU * 0.23 * t + phase));
      g.globalAlpha = alpha * (0.55 + 0.45 * Math.sin(TAU * twF * t + twP)) * fade;
      g.drawImage(st.sprite, px - size / 2, py - size / 2, size, size);
    }

    // a quiet vignette keeps the corners glossy and the label legible
    g.globalCompositeOperation = 'source-over';
    g.globalAlpha = 1;
    const edge = g.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.42, w / 2, h / 2, Math.hypot(w, h) * 0.62);
    edge.addColorStop(0, 'rgba(4, 7, 14, 0)');
    edge.addColorStop(1, 'rgba(4, 7, 14, 0.42)');
    g.fillStyle = edge;
    g.fillRect(0, 0, w, h);
  }
})();
