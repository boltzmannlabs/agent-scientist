// Cinema scene pack: the film's opening - a cinematic three.js pass over the real molecule.
//
// The geometry JSON (built by scripts/shapes.py from the run's actual coordinates) becomes tubes,
// spheres and cylinders here; the look (pearl, ice, dusk, slate) supplies the palette, lights and
// post. Every frame is a pure function of t: the seeded generator is drained once at build time,
// and all per-frame motion is derived from t. On the cpu profile the same lighting design renders
// forward with a cheaper material - no bloom, no depth of field, no transmission.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

(() => {
  'use strict';
  const S = window.SciStage;
  const U = S.util;
  const LIVE = new WeakMap();

  // One WebGL context serves every cinema layer. Its post-processing targets are the largest
  // single drawing surface in the page after the structures, and a film has several cinema shots;
  // each layer keeps its own scene and passes and receives the finished picture as a copy.
  let ENGINE = null;
  function engine() {
    if (ENGINE && ENGINE.renderer.getContext().isContextLost()) {       // the stage was built again after a loss
      try { ENGINE.renderer.dispose(); } catch (error) { /* already gone */ }
      ENGINE = null;
    }
    if (!ENGINE) {
      const canvas = document.createElement('canvas');
      // alpha: a model shot keeps a transparent background, so the stage backdrop shows through it
      const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: true, powerPreference: 'high-performance' });
      renderer.setPixelRatio(1);
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      ENGINE = { canvas, renderer, composer: null, width: 0, height: 0 };
    }
    return ENGINE;
  }
  const density = () => Number(S.util.engine) || 1;           // device pixels per stage pixel for the shared engine

  function engineFor(width, height) {
    const eng = engine();
    if (eng.width === width && eng.height === height) return eng;
    eng.width = width; eng.height = height;
    eng.renderer.setSize(width, height, false);
    if (eng.composer) eng.composer.setSize(width, height);
    return eng;
  }

  document.head.appendChild(U.el('style', '', `
    .layer.cinema { position: absolute; overflow: hidden; }
    .layer.cinema canvas.screen { display: block; }
    .layer.cinema .finish { position: absolute; inset: 0; pointer-events: none; }
    .layer.cinema .finish.vignette {
      background: radial-gradient(ellipse at 50% 46%, rgba(0,0,0,0) 50%, rgba(0,0,0,0.9) 128%); }
    .layer.cinema canvas.grain { position: absolute; inset: 0; width: 100%; height: 100%;
      pointer-events: none; mix-blend-mode: overlay; opacity: 0.5; }
  `));

  // ------------------------------------------------------------------ looks
  const LOOKS = {
    pearl: {
      seed: 7, exposure: 0.94, fov: 30, elev: 0.30, drift: 0.055, roll: 0.018,
      skyTop: '#1b1735', skyBot: '#05060f', fog: 0x141024, fogK: 0.10,
      tube: 0xE9DFCB, metalness: 0.12, roughness: 0.32, transmission: 0.15, thickness: 2.4,
      clearcoat: 1.0, clearcoatRough: 0.24, sheen: 1.0, sheenColor: 0xffe4ee, iridescence: 0.5,
      envInt: 0.85,
      atoms: [0xEADFC9, 0xD9D5EE, 0xEFC9C4, 0xF2E3B8, 0xF2D9A0, 0xD9D2C4],
      focus: 0xFFD9A0,
      key: { color: 0x9fc0ff, int: 1.0, at: [-0.62, 0.4, 0.72] },
      rim: { color: 0xff9a66, int: 1.5, at: [0.85, 0.12, -0.62] },
      burst: { color: 0xffc98e, int: 300, at: [0.34, 0.42, -0.85], scale: 1.7, op: 0.9 },
      streak: 0xffd9a8,
      bloom: { strength: 0.6, radius: 0.7, threshold: 0.8 },
      bokeh: { aperture: 0.0011, maxblur: 0.012 },
      grain: 0.05, vignette: 0.46,
      dust: [0xffdcae, 0xffc890, 0xfff2dd],
    },
    ice: {
      seed: 21, exposure: 0.92, fov: 30, elev: 0.26, drift: 0.045, roll: 0.014,
      skyTop: '#45616f', skyBot: '#1c2b34', fog: 0x2e434d, fogK: 0.12,
      tube: 0xC4DCEC, metalness: 0.08, roughness: 0.34, transmission: 0.15, thickness: 2.2,
      clearcoat: 1.0, clearcoatRough: 0.26, sheen: 1.0, sheenColor: 0xdff2ff, iridescence: 0.28,
      envInt: 1.1,
      atoms: [0xC3DAEA, 0xA8CCF0, 0xCFE9F5, 0xD8E8E2, 0xBFD4F0, 0xB8CBD8],
      focus: 0xFFFFFF,
      key: { color: 0xdfeaf2, int: 1.15, at: [-0.5, 0.55, 0.75] },
      rim: { color: 0x9fc8ff, int: 1.05, at: [0.8, -0.3, -0.6] },
      burst: { color: 0xdfeeff, int: 190, at: [-0.15, 0.28, -0.8], scale: 1.45, op: 0.7 },
      streak: 0xdfeeff,
      bloom: { strength: 0.55, radius: 0.6, threshold: 0.78 },
      bokeh: { aperture: 0.0009, maxblur: 0.009 },
      grain: 0.045, vignette: 0.32,
      dust: [0xdff1ff, 0xcfe6f5, 0xffffff],
    },
    dusk: {
      seed: 33, exposure: 0.96, fov: 30, elev: 0.32, drift: 0.05, roll: 0.02,
      skyTop: '#2b1230', skyBot: '#100512', fog: 0x1e0d22, fogK: 0.10,
      tube: 0xE9C9D2, metalness: 0.14, roughness: 0.3, transmission: 0.18, thickness: 2.6,
      clearcoat: 1.0, clearcoatRough: 0.22, sheen: 1.0, sheenColor: 0xffdce2, iridescence: 0.55,
      envInt: 0.8,
      atoms: [0xE8C4CF, 0xD4B8E8, 0xF0B8B0, 0xE8CFA8, 0xE8B8D8, 0xD8BFC8],
      focus: 0xFFB0C8,
      key: { color: 0xff9eb0, int: 1.0, at: [-0.55, 0.3, 0.75] },
      rim: { color: 0x9a7bff, int: 1.35, at: [0.8, 0.25, -0.65] },
      burst: { color: 0xffb37e, int: 280, at: [0.3, 0.35, -0.9], scale: 1.6, op: 0.85 },
      streak: 0xffc9ae,
      bloom: { strength: 0.65, radius: 0.75, threshold: 0.78 },
      bokeh: { aperture: 0.0011, maxblur: 0.012 },
      grain: 0.055, vignette: 0.48,
      dust: [0xffc9ae, 0xd8b8ff, 0xfff0da],
    },
    slate: {
      seed: 48, exposure: 0.88, fov: 30, elev: 0.28, drift: 0.05, roll: 0.016,
      skyTop: '#1d2733', skyBot: '#0a0f16', fog: 0x131b26, fogK: 0.11,
      tube: 0xA3B4C9, metalness: 0.18, roughness: 0.3, transmission: 0.0, thickness: 2.2,
      clearcoat: 1.0, clearcoatRough: 0.22, sheen: 1.0, sheenColor: 0xdde8f4, iridescence: 0.32,
      envInt: 0.7,
      atoms: [0x9FB2C8, 0x8FA8D8, 0xB0C4D4, 0xC0B898, 0xA8B8D4, 0x9AA8B8],
      focus: 0xFFFFFF,
      key: { color: 0xe8eef5, int: 0.95, at: [-0.55, 0.45, 0.7] },
      rim: { color: 0x7fa3d9, int: 1.3, at: [0.85, 0.05, -0.6] },
      burst: { color: 0xcfe0f2, int: 220, at: [0.28, 0.34, -0.88], scale: 1.5, op: 0.7 },
      streak: 0xcfe0f2,
      bloom: { strength: 0.55, radius: 0.65, threshold: 0.78 },
      bokeh: { aperture: 0.001, maxblur: 0.011 },
      grain: 0.05, vignette: 0.42,
      dust: [0xcfe0f2, 0xa8bcd4, 0xeef4fc],
    },
  };

  // ------------------------------------------------------------- utilities
  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // textures belong to one renderer: sharing them across WebGL contexts breaks the refresh pass
  const RENDERER_TEXTURES = new WeakMap();
  function texturesFor(renderer) {
    let TEXTURES = RENDERER_TEXTURES.get(renderer);
    if (TEXTURES) return TEXTURES;
    TEXTURES = {};
    const canvas = (w, h, draw) => {
      const c = document.createElement('canvas');
      c.width = w; c.height = h;
      draw(c.getContext('2d'), w, h);
      return c;
    };
    // soft round particle sprite: bright core, feathered edge
    TEXTURES.sprite = new THREE.CanvasTexture(canvas(128, 128, (g, w, h) => {
      const r = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
      r.addColorStop(0, 'rgba(255,255,255,1)');
      r.addColorStop(0.25, 'rgba(255,255,255,0.85)');
      r.addColorStop(0.55, 'rgba(255,255,255,0.28)');
      r.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = r;
      g.fillRect(0, 0, w, h);
    }));
    // multi-octave value noise for the bump and roughness of every surface
    const noiseCanvas = canvas(256, 256, (g, w, h) => {
      const rng = mulberry32(1234);
      const octaves = [];
      for (const step of [32, 16, 8]) {
        const grid = [];
        for (let i = 0; i <= step; i++) grid.push(Array.from({ length: step + 1 }, () => rng()));
        octaves.push({ grid, step });
      }
      const at = (octave, x, y) => {
        const { grid, step } = octave;
        const fx = x * step, fy = y * step;
        const x0 = Math.floor(fx) % step, y0 = Math.floor(fy) % step;
        const tx = fx - Math.floor(fx), ty = fy - Math.floor(fy);
        const s = (a, b, p) => a + (b - a) * (p * p * (3 - 2 * p));
        return s(s(grid[x0][y0], grid[(x0 + 1) % step][y0], tx),
          s(grid[x0][(y0 + 1) % step], grid[(x0 + 1) % step][(y0 + 1) % step], tx), ty);
      };
      const image = g.createImageData(w, h);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        const u = x / w, v = y / h;
        const value = 0.5 * at(octaves[0], u, v) + 0.32 * at(octaves[1], u, v) + 0.18 * at(octaves[2], u, v);
        const index = (y * w + x) * 4;
        const shade = Math.round(90 + 140 * value);
        image.data[index] = image.data[index + 1] = image.data[index + 2] = shade;
        image.data[index + 3] = 255;
      }
      g.putImageData(image, 0, 0);
    });
    const noise = new THREE.CanvasTexture(noiseCanvas);
    noise.wrapS = noise.wrapT = THREE.RepeatWrapping;
    TEXTURES.noise = noise;
    // warm burst: dense core, wide fall-off
    TEXTURES.burst = new THREE.CanvasTexture(canvas(256, 256, (g, w, h) => {
      const r = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
      r.addColorStop(0, 'rgba(255,246,235,1)');
      r.addColorStop(0.06, 'rgba(255,228,184,0.95)');
      r.addColorStop(0.14, 'rgba(255,190,124,0.55)');
      r.addColorStop(0.26, 'rgba(232,150,92,0.24)');
      r.addColorStop(0.44, 'rgba(196,116,64,0.09)');
      r.addColorStop(0.72, 'rgba(150,84,44,0.02)');
      r.addColorStop(1, 'rgba(120,60,30,0)');
      g.fillStyle = r;
      g.fillRect(0, 0, w, h);
    }));
    // anamorphic streak: long, thin, brightest at the centre
    TEXTURES.streak = new THREE.CanvasTexture(canvas(256, 64, (g, w, h) => {
      const horizontal = g.createLinearGradient(0, 0, w, 0);
      horizontal.addColorStop(0, 'rgba(255,255,255,0)');
      horizontal.addColorStop(0.18, 'rgba(255,255,255,0.22)');
      horizontal.addColorStop(0.5, 'rgba(255,255,255,1)');
      horizontal.addColorStop(0.82, 'rgba(255,255,255,0.22)');
      horizontal.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = horizontal;
      g.fillRect(0, 0, w, h);
      const vertical = g.createLinearGradient(0, 0, 0, h);
      vertical.addColorStop(0, 'rgba(0,0,0,1)');
      vertical.addColorStop(0.28, 'rgba(0,0,0,0)');
      vertical.addColorStop(0.72, 'rgba(0,0,0,0)');
      vertical.addColorStop(1, 'rgba(0,0,0,1)');
      g.globalCompositeOperation = 'destination-out';
      g.fillStyle = vertical;
      g.fillRect(0, 0, w, h);
    }));
    RENDERER_TEXTURES.set(renderer, TEXTURES);
    return TEXTURES;
  }

  function gradientCanvas(w, h, top, bottom) {
    const c = document.createElement('canvas');
    c.width = w; c.height = h;
    const g = c.getContext('2d');
    const r = g.createLinearGradient(0, 0, 0, h);
    r.addColorStop(0, top);
    r.addColorStop(1, bottom);
    g.fillStyle = r;
    g.fillRect(0, 0, w, h);
    return c;
  }

  // ------------------------------------------------------------ geometry
  // a tube through the real backbone with an organic radius along it: no facets, rounded ends
  function tubeGeometry(points, radii, tubular, radial) {
    const curve = new THREE.CatmullRomCurve3(points, false, 'centripetal', 0.5);
    const frames = curve.computeFrenetFrames(tubular, false);
    const positions = [], normals = [], uvs = [], indices = [];
    const radiusAt = t => {
      const f = Math.max(0, Math.min(1, t)) * (radii.length - 1);
      const i = Math.min(radii.length - 2, Math.floor(f));
      const base = radii[i] + (radii[i + 1] - radii[i]) * (f - i);
      const taper = Math.min(1, Math.min(t, 1 - t) / 0.05);
      return base * (0.3 + 0.7 * Math.sqrt(taper));
    };
    const vertex = new THREE.Vector3(), normal = new THREE.Vector3();
    for (let i = 0; i <= tubular; i++) {
      const t = i / tubular;
      curve.getPoint(t, vertex);
      const N = frames.normals[i], B = frames.binormals[i];
      const r = radiusAt(t);
      for (let j = 0; j <= radial; j++) {
        const v = j / radial * Math.PI * 2;
        const cos = Math.cos(v), sin = Math.sin(v);
        normal.set(N.x * cos + B.x * sin, N.y * cos + B.y * sin, N.z * cos + B.z * sin).normalize();
        positions.push(vertex.x + normal.x * r, vertex.y + normal.y * r, vertex.z + normal.z * r);
        normals.push(normal.x, normal.y, normal.z);
        uvs.push(t * 60, j / radial * 3);
      }
    }
    for (let i = 0; i < tubular; i++) for (let j = 0; j < radial; j++) {
      const a = (radial + 1) * i + j, b = (radial + 1) * (i + 1) + j;
      const c = (radial + 1) * (i + 1) + j + 1, d = (radial + 1) * i + j + 1;
      indices.push(a, b, d, b, c, d);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
    geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    geometry.setIndex(indices);
    return geometry;
  }

  function bondInstances(bonds, fallbackRadius, sep) {
    // one instance per line; a double bond draws two thinner cylinders side by side
    const items = [];
    for (const bond of bonds) {
      const [ax, ay, az, bx, by, bz, r, order, ox, oy, oz] = bond;
      const radius = r || fallbackRadius;
      if (order === 2 && (ox || oy || oz)) {
        for (const side of [-1, 1]) {
          items.push({ a: [ax, ay, az], b: [bx, by, bz], r: radius * 0.62, off: [ox * side * sep, oy * side * sep, oz * side * sep] });
        }
      } else {
        items.push({ a: [ax, ay, az], b: [bx, by, bz], r: radius, off: [0, 0, 0] });
      }
    }
    return items;
  }

  const Y_AXIS = new THREE.Vector3(0, 1, 0);
  const matrix = new THREE.Matrix4(), quaternion = new THREE.Quaternion();
  const vA = new THREE.Vector3(), vB = new THREE.Vector3(), vDir = new THREE.Vector3(), vMid = new THREE.Vector3();
  const scale = new THREE.Vector3();
  const viewDir = new THREE.Vector3(), side = new THREE.Vector3(), upright = new THREE.Vector3();

  function instancedCylinders(scene, material, items) {
    if (!items || !items.length) return null;
    const mesh = new THREE.InstancedMesh(new THREE.CylinderGeometry(1, 1, 1, 10, 1, true), material, items.length);
    for (let i = 0; i < items.length; i++) {
      const { a, b, r, off } = items[i];
      vA.set(a[0] + off[0], a[1] + off[1], a[2] + off[2]);
      vB.set(b[0] + off[0], b[1] + off[1], b[2] + off[2]);
      vDir.subVectors(vB, vA);
      const length = vDir.length() || 1e-4;
      vMid.addVectors(vA, vB).multiplyScalar(0.5);
      quaternion.setFromUnitVectors(Y_AXIS, vDir.divideScalar(length));
      matrix.compose(vMid, quaternion, scale.set(r, length, r));
      mesh.setMatrixAt(i, matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
    mesh.frustumCulled = false;
    scene.add(mesh);
    return mesh;
  }

  function instancedSpheres(scene, material, atoms, color) {
    if (!atoms || !atoms.length) return null;
    const mesh = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 24, 16), material, atoms.length);
    const tint = new THREE.Color();
    for (let i = 0; i < atoms.length; i++) {
      const [x, y, z, r] = atoms[i];
      quaternion.identity();
      matrix.compose(vMid.set(x, y, z), quaternion, scale.set(r, r, r));
      mesh.setMatrixAt(i, matrix);
      if (color) mesh.setColorAt(i, tint.setHex(color));
      else mesh.setColorAt(i, tint.setHex(0xffffff));
    }
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.frustumCulled = false;
    scene.add(mesh);
    return mesh;
  }

  // ------------------------------------------------------------- materials
  function surfaces(look, cpu, textures) {
    const shared = {
      envMapIntensity: look.envInt,
      bumpMap: textures.noise,
      bumpScale: 0.35,
    };
    if (cpu) {
      const standard = color => new THREE.MeshStandardMaterial({
        color, metalness: look.metalness, roughness: look.roughness, ...shared,
      });
      return {
        chain: standard(look.tube),
        bond: standard(new THREE.Color(look.tube).multiplyScalar(0.82)),
        detail: standard(new THREE.Color(look.tube).multiplyScalar(0.68)),
        atom: new THREE.MeshStandardMaterial({ color: 0xffffff, metalness: look.metalness, roughness: look.roughness + 0.06, ...shared }),
        focus: new THREE.MeshStandardMaterial({ color: look.focus, emissive: look.focus, emissiveIntensity: 0.35, roughness: 0.28, ...shared }),
        cap: standard(look.tube),
      };
    }
    const physical = over => new THREE.MeshPhysicalMaterial({
      metalness: look.metalness, roughness: look.roughness,
      clearcoat: look.clearcoat, clearcoatRoughness: look.clearcoatRough,
      sheen: look.sheen, sheenColor: look.sheenColor, sheenRoughness: 0.5,
      iridescence: look.iridescence, iridescenceIOR: 1.35,
      transmission: look.transmission, thickness: look.thickness, ior: 1.45,
      ...shared, ...over,
    });
    return {
      chain: physical({ color: look.tube }),
      bond: physical({ color: new THREE.Color(look.tube).multiplyScalar(0.82) }),
      detail: physical({ color: new THREE.Color(look.tube).multiplyScalar(0.68), transmission: look.transmission * 0.5 }),
      atom: physical({ color: 0xffffff }),
      focus: physical({ color: look.focus, emissive: look.focus, emissiveIntensity: 0.3, transmission: 0.1 }),
      cap: physical({ color: look.tube }),
    };
  }

  // ------------------------------------------------------------- particles
  const DUST_VERT = `
    attribute float aPhase;
    attribute float aSpeed;
    attribute float aSize;
    uniform float uTime;
    uniform float uScale;
    uniform float uDrift;
    varying float vTwinkle;
    void main() {
      vec3 p = position;
      float t = uTime * aSpeed + aPhase;
      p.x += sin(t) * uDrift;
      p.y += sin(t * 0.8 + aPhase * 1.7) * uDrift * 0.8;
      p.z += cos(t * 0.6 + aPhase) * uDrift;
      vec4 mv = modelViewMatrix * vec4(p, 1.0);
      gl_PointSize = aSize * uScale / max(1.0, -mv.z);
      vTwinkle = 0.55 + 0.45 * sin(uTime * (0.9 + aSpeed * 2.0) + aPhase * 3.1);
      gl_Position = projectionMatrix * mv;
    }`;
  const DUST_FRAG = `
    uniform sampler2D uMap;
    uniform vec3 uColor;
    uniform float uOpacity;
    varying float vTwinkle;
    void main() {
      float a = texture2D(uMap, gl_PointCoord).a;
      gl_FragColor = vec4(uColor * vTwinkle, a * uOpacity * (0.4 + 0.6 * vTwinkle));
    }`;

  function dustCloud(scene, texture, opts) {
    const { count, size, color, opacity, seed, uScale, drift } = opts;
    const spread = opts.spread || [30, 20, 30];
    const centre = opts.centre || [0, 0, 0];
    const rng = mulberry32(seed);
    const position = new Float32Array(count * 3);
    const phase = new Float32Array(count);
    const speed = new Float32Array(count);
    const sizes = new Float32Array(count);
    const points = [];
    if (opts.hug && opts.chains) for (const chain of opts.chains) {
      for (let i = 0; i < chain.trace.length; i += 3) points.push([chain.trace[i], chain.trace[i + 1], chain.trace[i + 2]]);
    }
    for (let i = 0; i < count; i++) {
      if (points.length) {
        const at = points[Math.floor(rng() * points.length)];
        const angle = rng() * Math.PI * 2;
        const d = opts.tube * (1.15 + rng() * 1.6);
        position[i * 3] = at[0] + Math.cos(angle) * d;
        position[i * 3 + 1] = at[1] + (rng() - 0.5) * d;
        position[i * 3 + 2] = at[2] + Math.sin(angle) * d;
      } else {
        position[i * 3] = centre[0] + (rng() * 2 - 1) * spread[0];
        position[i * 3 + 1] = centre[1] + (rng() * 2 - 1) * spread[1];
        position[i * 3 + 2] = centre[2] + (rng() * 2 - 1) * spread[2];
      }
      phase[i] = rng() * Math.PI * 2;
      speed[i] = opts.hug ? 0.08 + rng() * 0.22 : 0.1 + rng() * 0.45;
      sizes[i] = size * (0.6 + rng() * 0.8);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
    geometry.setAttribute('aPhase', new THREE.BufferAttribute(phase, 1));
    geometry.setAttribute('aSpeed', new THREE.BufferAttribute(speed, 1));
    geometry.setAttribute('aSize', new THREE.BufferAttribute(sizes, 1));
    const material = new THREE.ShaderMaterial({
      uniforms: {
        uTime: { value: 0 }, uScale: { value: uScale }, uDrift: { value: drift },
        uMap: { value: texture }, uColor: { value: new THREE.Color(color) }, uOpacity: { value: opacity },
      },
      vertexShader: DUST_VERT, fragmentShader: DUST_FRAG,
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    });
    const cloud = new THREE.Points(geometry, material);
    cloud.frustumCulled = false;
    scene.add(cloud);
    return cloud;
  }

  // ----------------------------------------------------------------- post
  const GRAIN = {
    uniforms: {
      tDiffuse: { value: null }, uTime: { value: 0 }, uAmount: { value: 0.05 },
      uVignette: { value: 0.4 }, uSize: { value: new THREE.Vector2(960, 540) },
    },
    vertexShader: `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `
      uniform sampler2D tDiffuse;
      uniform float uTime;
      uniform float uAmount;
      uniform float uVignette;
      uniform vec2 uSize;
      varying vec2 vUv;
      float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7)) + uTime * 43.7) * 43758.5453); }
      void main() {
        vec4 color = texture2D(tDiffuse, vUv);
        float grain = hash(floor(vUv * uSize)) - 0.5;
        color.rgb += grain * uAmount;
        float d = distance(vUv, vec2(0.5, 0.46));
        color.rgb *= 1.0 - uVignette * smoothstep(0.38, 1.05, d);
        gl_FragColor = color;
      }`,
  };

  // ---------------------------------------------------------------- build
  function build(def, key) {
    const look = LOOKS[def.look] || LOOKS.pearl;
    const cpu = S.state.cfg.profile === 'cpu';
    const width = Math.round(def.width || 1744), height = Math.round(def.height || 600);
    const node = U.el('div', 'layer cinema');
    node.style.width = `${width}px`;
    node.style.height = `${height}px`;
    const canvas = U.canvas(width, height);                 // the layer shows a copy of the shared picture
    canvas.className = 'screen';
    canvas.style.width = `${width}px`;
    canvas.style.height = `${height}px`;
    node.appendChild(canvas);
    const ctx = canvas.getContext('2d');
    const renderer = engine().renderer;

    const scene = new THREE.Scene();
    const geometry = def.geometry;
    const span = Math.max(12, geometry.extent);
    scene.fog = new THREE.FogExp2(look.fog, look.fogK / span);
    const camera = new THREE.PerspectiveCamera(look.fov, width / height, 0.1, Math.max(500, span * 30));

    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = look.envInt;
    pmrem.dispose();

    // sky dome: vertical gradient only
    const skyTexture = new THREE.CanvasTexture(gradientCanvas(64, 512, look.skyTop, look.skyBot));
    skyTexture.colorSpace = THREE.SRGBColorSpace;
    scene.add(new THREE.Mesh(new THREE.SphereGeometry(span * 5, 32, 24),
      new THREE.MeshBasicMaterial({ map: skyTexture, side: THREE.BackSide, fog: false, depthWrite: false })));

    // molecule: tubes through the real backbone, instanced atoms and bonds beside them
    const textures = texturesFor(renderer);
    const surface = surfaces(look, cpu, textures);
    const group = new THREE.Group();
    scene.add(group);
    const chainCount = (geometry.chains || []).reduce((n, c) => n + c.radii.length, 0);
    const tubular = Math.max(96, Math.min(cpu ? 700 : 1400, chainCount * 7));
    const radial = cpu ? 12 : 20;
    const traces = [];
    for (const chain of geometry.chains || []) {
      const points = [];
      for (let i = 0; i < chain.trace.length; i += 3) {
        points.push(new THREE.Vector3(chain.trace[i], chain.trace[i + 1], chain.trace[i + 2]));
      }
      traces.push({ trace: chain.trace });
      const radii = chain.radii.map(r => r * geometry.tube);
      const mesh = new THREE.Mesh(tubeGeometry(points, radii, Math.min(tubular, Math.max(64, points.length * 7)), radial), surface.chain);
      mesh.frustumCulled = false;
      group.add(mesh);
      for (const end of [points[0], points[points.length - 1]]) {
        const cap = new THREE.Mesh(new THREE.SphereGeometry(chain.radii[0] * geometry.tube * 0.9, cpu ? 12 : 20, cpu ? 8 : 14), surface.cap);
        cap.position.copy(end);
        group.add(cap);
      }
    }
    const stick = geometry.stick || 0.2;
    const tint = new THREE.Color();
    if ((geometry.atoms || []).length) {
      const mesh = instancedSpheres(scene, surface.atom, geometry.atoms, null);
      geometry.atoms.forEach((atom, i) => mesh.setColorAt(i, tint.setHex(look.atoms[atom[4]] || look.atoms[5])));
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
      instancedCylinders(scene, surface.bond, bondInstances(geometry.bonds || [], stick, stick * 2.4));
    }
    if ((geometry.detailAtoms || []).length) {
      const mesh = instancedSpheres(scene, surface.detail, geometry.detailAtoms, null);
      geometry.detailAtoms.forEach((atom, i) => mesh.setColorAt(i, tint.setHex(look.atoms[atom[4]] || look.atoms[5])));
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
      instancedCylinders(scene, surface.detail, bondInstances(geometry.detailBonds || [], stick * 0.85, stick * 2.2));
    }
    if ((geometry.focusAtoms || []).length) {
      const mesh = instancedSpheres(scene, surface.focus, geometry.focusAtoms, look.focus);
      geometry.focusAtoms.forEach((atom, i) => mesh.setColorAt(i, tint.setHex(look.atoms[atom[4]] || look.focus)));
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
      instancedCylinders(scene, surface.focus, bondInstances(geometry.focusBonds || [], stick * 1.15, stick * 2.4));
    }
    const focusAtoms = geometry.focusAtoms || [];
    const focusCentre = focusAtoms.length
      ? [focusAtoms.reduce((s, a) => s + a[0], 0) / focusAtoms.length,
         focusAtoms.reduce((s, a) => s + a[1], 0) / focusAtoms.length,
         focusAtoms.reduce((s, a) => s + a[2], 0) / focusAtoms.length]
      : geometry.centre.slice();

    // lights
    const keyLight = new THREE.DirectionalLight(look.key.color, look.key.int);
    keyLight.position.set(look.key.at[0] * span, look.key.at[1] * span, look.key.at[2] * span);
    scene.add(keyLight);
    const rimLight = new THREE.DirectionalLight(look.rim.color, look.rim.int);
    rimLight.position.set(look.rim.at[0] * span, look.rim.at[1] * span, look.rim.at[2] * span);
    scene.add(rimLight);
    const burstLight = new THREE.PointLight(look.burst.color, look.burst.int * Math.pow(span / 20, 2), 0, 2);
    burstLight.position.set(look.burst.at[0] * span, look.burst.at[1] * span, look.burst.at[2] * span);
    scene.add(burstLight);

    // burst, haze and the anamorphic streak over the light
    const addSprite = (texture, color, opacity, scaleX, scaleY, position) => {
      const material = new THREE.SpriteMaterial({
        map: texture, color, transparent: true, opacity,
        blending: THREE.AdditiveBlending, depthWrite: false, fog: false,
      });
      const sprite = new THREE.Sprite(material);
      sprite.position.set(position[0], position[1], position[2]);
      sprite.scale.set(scaleX, scaleY, 1);
      scene.add(sprite);
      return sprite;
    };
    const burst = addSprite(textures.burst, look.burst.color, look.burst.op, 1, 1, [0, 0, 0]);
    const haze = addSprite(textures.burst, look.burst.color, look.burst.op * 0.22, 1, 1, [0, 0, 0]);
    const streak = addSprite(textures.streak, look.streak, 0.7, 1, 1, [0, 0, 0]);
    const streak2 = addSprite(textures.streak, look.streak, 0.4, 1, 1, [0, 0, 0]);
    streak2.material.rotation = -1.15;

    // particles: far dust plus sparkles hugging the real backbone
    const uScale = height / (2 * Math.tan(look.fov * Math.PI / 360));
    const budget = cpu ? 0.5 : 1;
    const dust = [];
    const spread = [span * 2.6, span * 1.7, span * 2.8];
    const centre = [0, 0, -span * 0.15];
    look.dust.forEach((color, i) => {
      dust.push(dustCloud(scene, textures.sprite, {
        count: Math.round([900, 520, 780][i] * budget),
        size: span * [0.0035, 0.010, 0.0022][i],
        color, opacity: [0.5, 0.3, 0.75][i], seed: look.seed + 101 + i * 7,
        spread, centre, uScale, drift: span * 0.03,
      }));
    });
    dust.push(dustCloud(scene, textures.sprite, {
      count: Math.round(700 * budget),
      size: span * 0.0028, color: look.dust[2], opacity: 0.85, seed: look.seed + 200,
      spread, centre, uScale, drift: span * 0.012,
      chains: traces, tube: geometry.tube, hug: true,
    }));

    // post: bloom and depth of field on the gpu profile, plain forward render on cpu
    let passes = null, bokeh = null, grain = null;
    let grainCtx = null, grainW = 0, grainH = 0, grainData = null;
    if (!cpu) {
      // The passes belong to this layer; the buffers they draw into belong to the shared engine.
      passes = [new RenderPass(scene, camera)];
      bokeh = new BokehPass(scene, camera, { focus: span * 1.4, aperture: look.bokeh.aperture, maxblur: look.bokeh.maxblur });
      passes.push(bokeh);
      passes.push(new UnrealBloomPass(new THREE.Vector2(width, height), look.bloom.strength, look.bloom.radius, look.bloom.threshold));
      passes.push(new OutputPass());
      grain = new ShaderPass(GRAIN);
      grain.uniforms.uAmount.value = look.grain;
      grain.uniforms.uVignette.value = look.vignette;
      grain.uniforms.uSize.value.set(width / 2, height / 2);
      passes.push(grain);
    } else {
      const finish = U.el('div', 'finish vignette');
      finish.style.opacity = String(look.vignette);
      node.appendChild(finish);
      const grainCanvas = U.el('canvas', 'grain');
      grainCanvas.width = Math.max(2, Math.round(width / 4));
      grainCanvas.height = Math.max(2, Math.round(height / 4));
      node.appendChild(grainCanvas);
      grainCtx = grainCanvas.getContext('2d');
      grainW = grainCanvas.width;
      grainH = grainCanvas.height;
      grainData = grainCtx.createImageData(grainW, grainH);
    }

    const fit = (span / Math.tan(look.fov * Math.PI / 360)) * (geometry.kind === 'small' ? 0.4 : 0.85)
      * (width / height < 1.2 ? 1.18 : 1);
    LIVE.set(node, {
      def, look, width, height, ctx, scene, camera, passes, bokeh, grain, dust, burst, haze, streak, streak2,
      keyLight, rimLight, burstLight, centre: geometry.centre, focusCentre, fit, span,
      cpu, grainCtx, grainW, grainH, grainData, streakWidth: geometry.kind === 'small' ? 0.7 : 1,
    });
    return node;
  }

  // ---------------------------------------------------------------- frame
  function cameraAt(keys, tau) {
    const first = keys[0], last = keys[keys.length - 1];
    if (tau <= first[0]) return first[1];
    if (tau >= last[0]) return last[1];
    for (let i = 0; i < keys.length - 1; i++) {
      const [t0, k0] = keys[i], [t1, k1] = keys[i + 1];
      if (tau >= t0 && tau <= t1) {
        const p = (tau - t0) / Math.max(1e-6, t1 - t0);
        const e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
        return {
          angle: k0.angle + (k1.angle - k0.angle) * e,
          zoom: k0.zoom + (k1.zoom - k0.zoom) * e,
          slide: (k0.slide || 0) + ((k1.slide || 0) - (k0.slide || 0)) * e,
        };
      }
    }
    return last[1];
  }

  function frame(live, layer, t) {
    const st = LIVE.get(live.node);
    if (!st) return;
    const def = live.def;
    const look = st.look;
    const tau = Math.max(0, t - (def.start || 0));
    const k = cameraAt(def.camera.keys, tau);

    // camera: the keyed move plus a slow orbit that never looks frozen
    const azimuth = k.angle + look.drift * tau;
    const elevation = look.elev + 0.05 * Math.sin(tau * 0.31);
    const slide = Math.max(0, Math.min(1, k.slide * 1.15));
    const tx = st.centre[0] + (st.focusCentre[0] - st.centre[0]) * slide;
    const ty = st.centre[1] + (st.focusCentre[1] - st.centre[1]) * slide;
    const tz = st.centre[2] + (st.focusCentre[2] - st.centre[2]) * slide;
    const distance = st.fit / Math.max(0.2, k.zoom) * (1 - 0.34 * slide);
    const cos = Math.cos(elevation);
    st.camera.position.set(
      tx + distance * cos * Math.cos(azimuth),
      ty + distance * Math.sin(elevation),
      tz + distance * cos * Math.sin(azimuth));
    const roll = look.roll * Math.sin(tau * 0.23);
    st.camera.up.set(Math.sin(roll), Math.cos(roll), 0);
    st.camera.lookAt(tx, ty, tz);

    // light breathing, burst and streak, particles: all pure functions of tau
    st.keyLight.intensity = look.key.int * (1 + 0.06 * Math.sin(tau * 0.8 + 1));
    st.rimLight.intensity = look.rim.int * (1 + 0.05 * Math.sin(tau * 0.65));
    st.burstLight.intensity = look.burst.int * Math.pow(st.span / 20, 2) * (1 + 0.1 * Math.sin(tau * 0.9));
    // the burst lives behind the molecule along the view axis, so it frames at any molecule size
    st.camera.getWorldDirection(viewDir);
    side.crossVectors(viewDir, st.camera.up).normalize();
    upright.crossVectors(side, viewDir).normalize();
    const d = distance;
    const px = look.burst.at[0], py = look.burst.at[1];
    st.burst.position.set(
      tx - viewDir.x * d * 0.55 + side.x * d * px + upright.x * d * py,
      ty - viewDir.y * d * 0.55 + side.y * d * px + upright.y * d * py,
      tz - viewDir.z * d * 0.55 + side.z * d * px + upright.z * d * py);
    const breathe = look.burst.scale * (1 + 0.05 * Math.sin(tau * 0.9));
    st.burst.scale.set(d * breathe, d * breathe, 1);
    st.burst.material.opacity = look.burst.op * (0.9 + 0.1 * Math.sin(tau * 0.7));
    st.haze.position.copy(st.burst.position);
    st.haze.scale.set(d * breathe * 2.6, d * breathe * 2.6, 1);
    st.haze.material.opacity = look.burst.op * 0.18 * (1 + 0.15 * Math.sin(tau * 0.5));
    st.streak.position.copy(st.burst.position);
    st.streak.scale.set(d * 2.6, d * 0.24 * st.streakWidth, 1);
    st.streak.material.opacity = 0.55 + 0.18 * Math.sin(tau * 0.55);
    st.streak.material.rotation = 0.06 * Math.sin(tau * 0.21);
    st.streak2.position.copy(st.burst.position);
    st.streak2.scale.set(d * 1.3, d * 0.13, 1);
    st.streak2.material.opacity = 0.26 + 0.12 * Math.sin(tau * 0.7 + 1.2);
    for (const cloud of st.dust) cloud.material.uniforms.uTime.value = tau;
    if (st.bokeh) st.bokeh.uniforms.focus.value = distance;
    const frameIndex = Math.floor(t * 24);
    if (st.grain) st.grain.uniforms.uTime.value = frameIndex;

    const eng = engineFor(Math.round(st.width * density()), Math.round(st.height * density()));
    eng.renderer.toneMappingExposure = look.exposure;
    if (st.passes) {
      if (!eng.composer) {
        eng.composer = new EffectComposer(eng.renderer, new THREE.WebGLRenderTarget(st.width, st.height, { type: THREE.HalfFloatType, samples: 4 }));
      }
      eng.composer.passes = st.passes;
      eng.composer.render();
    } else {
      eng.renderer.render(st.scene, st.camera);
      // film grain on the cpu profile: a small canvas reseeded per frame
      if (st.grainCtx) {
        const rng = mulberry32(frameIndex * 7919 + 17);
        const data = st.grainData.data;
        for (let i = 0; i < data.length; i += 4) {
          const shade = 118 + (rng() * 74 | 0);
          data[i] = data[i + 1] = data[i + 2] = shade;
          data[i + 3] = 255;
        }
        st.grainCtx.putImageData(st.grainData, 0, 0);
      }
    }
    st.ctx.drawImage(eng.canvas, 0, 0, st.width, st.height);
  }

  function snapshot(live) {
    const st = LIVE.get(live.node);
    if (!st) return null;
    const wrap = U.el('div', 'layer cinema');
    const canvas = U.canvas(st.width, st.height);
    canvas.className = 'screen';
    canvas.style.width = `${st.width}px`;
    canvas.style.height = `${st.height}px`;
    canvas.getContext('2d').drawImage(st.ctx.canvas, 0, 0, st.width, st.height);
    wrap.appendChild(canvas);
    wrap.appendChild(U.el('div', 'finish vignette'));
    return wrap;
  }

  // ------------------------------------------------------------- model shots
  // A small molecule as a structure shot: the material of the opening, sharp to the bond. Carbon is
  // ivory and every heteroatom keeps its colour, each half of a bond takes the colour of the atom it
  // leaves, and a highlighted group glows while everything else dims to a muted element colour.
  // The stage drives it through the camera and palette interface it uses for Mol*.
  const ELEMENT_TINT = [0xE4E7ED, 0x6C9CF0, 0xEE7A6C, 0xEFCF6E, 0xF0985A, 0xC7CDD8, 0xEDEFF3, 0x8FE08A, 0x6FD66A, 0xC47A52, 0xB08AE0];
  const MODEL_LOOK = { metalness: 0.0, roughness: 0.36, transmission: 0.0, thickness: 1.0, clearcoat: 0.9, clearcoatRough: 0.2,
    sheen: 0.6, sheenColor: 0xdfe6f2, iridescence: 0.12, envInt: 1.0, focus: 0x388cfa };
  const MODEL_FOV = 28, MODEL_ELEV = 0.3;
  const tint = new THREE.Color(), SLATE = new THREE.Color(0x46506a);

  function colouredSpheres(group, material, items, radius) {
    if (!items.length) return;
    const mesh = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 32, 24), material, items.length);
    items.forEach((item, i) => {
      const [x, y, z, r] = item.atom;
      quaternion.identity();
      matrix.compose(vMid.set(x, y, z), quaternion, scale.set(radius, radius, radius));
      mesh.setMatrixAt(i, matrix);
      mesh.setColorAt(i, item.colour);
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.frustumCulled = false;
    group.add(mesh);
  }

  function colouredBonds(group, material, items) {
    if (!items.length) return;
    const mesh = new THREE.InstancedMesh(new THREE.CylinderGeometry(1, 1, 1, 14, 1, true), material, items.length);
    items.forEach((item, i) => {
      vA.set(item.a[0], item.a[1], item.a[2]);
      vB.set(item.b[0], item.b[1], item.b[2]);
      vDir.subVectors(vB, vA);
      const length = vDir.length() || 1e-4;
      vMid.addVectors(vA, vB).multiplyScalar(0.5);
      quaternion.setFromUnitVectors(Y_AXIS, vDir.divideScalar(length));
      matrix.compose(vMid, quaternion, scale.set(item.r, length, item.r));
      mesh.setMatrixAt(i, matrix);
      mesh.setColorAt(i, item.colour);
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.frustumCulled = false;
    group.add(mesh);
  }

  function createModel(def, options) {
    const U = S.util, W = U.W, H = U.H;
    const scale = Math.max(0.25, Math.min(2, Number(options.scale) || 1));
    const engineScale = Math.max(0.25, Math.min(2, Number(options.engine) || 1));
    const geometry = def.geometry, atoms = geometry.atoms;
    const extent0 = geometry.extent || 5;
    const ball = Math.max(0.3, Math.min(0.46, extent0 * 0.085));        // atom radius in angstrom: the gaps between atoms stay visible
    const stick = ball * 0.38;
    const cpu = S.state.cfg.profile === 'cpu';
    const canvas = U.canvas(Math.round(W * scale), Math.round(H * scale));
    const ctx = canvas.getContext('2d');
    const columns = Math.round(canvas.width * engineScale), rows = Math.round(canvas.height * engineScale);

    const scene = new THREE.Scene();
    scene.background = null;                                      // transparent: the stage's own backdrop shows through
    const camera = new THREE.PerspectiveCamera(MODEL_FOV, W / H, 0.05, 2000);
    const group = new THREE.Group();
    scene.add(group);

    // The molecule's widest plane faces the viewer and lies across the frame. The plane is the
    // direction in which the atoms vary least (smallest axis of their covariance).
    const centre = new THREE.Vector3(...geometry.centre);
    let xx = 0, xy = 0, xz = 0, yy = 0, yz = 0, zz = 0;
    for (const atom of atoms) {
      const px = atom[0] - centre.x, py = atom[1] - centre.y, pz = atom[2] - centre.z;
      xx += px * px; xy += px * py; xz += px * pz; yy += py * py; yz += py * pz; zz += pz * pz;
    }
    const det = xx * (yy * zz - yz * yz) - xy * (xy * zz - yz * xz) + xz * (xy * yz - yy * xz);
    const normal = new THREE.Vector3(0.2, 0.3, 1).normalize();
    if (Math.abs(det) > 1e-6 * Math.max(xx * yy * zz, 1e-9)) {
      const inverse = [(yy * zz - yz * yz) / det, (xz * yz - xy * zz) / det, (xy * yz - xz * yy) / det,
        (xz * yz - xy * zz) / det, (xx * zz - xz * xz) / det, (xy * xz - xx * yz) / det,
        (xy * yz - xz * yy) / det, (xy * xz - xx * yz) / det, (xx * yy - xy * xy) / det];
      for (let step = 0; step < 60; step++) {
        normal.set(inverse[0] * normal.x + inverse[1] * normal.y + inverse[2] * normal.z,
          inverse[3] * normal.x + inverse[4] * normal.y + inverse[5] * normal.z,
          inverse[6] * normal.x + inverse[7] * normal.y + inverse[8] * normal.z).normalize();
      }
    }
    // across the frame: the direction in which the atoms spread most (largest axis of the covariance)
    const axis = new THREE.Vector3(1, 0.3, 0.2).normalize();
    for (let step = 0; step < 60; step++) {
      axis.set(xx * axis.x + xy * axis.y + xz * axis.z, xy * axis.x + yy * axis.y + yz * axis.z,
        xz * axis.x + yz * axis.y + zz * axis.z).normalize();
    }
    axis.sub(normal.clone().multiplyScalar(axis.dot(normal))).normalize();
    const up = new THREE.Vector3().crossVectors(normal, axis).normalize();
    group.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(axis, up, normal)).invert();
    group.position.copy(centre).applyQuaternion(group.quaternion).negate();
    group.updateMatrixWorld(true);

    const eng = engine();
    const surface = surfaces(MODEL_LOOK, cpu, texturesFor(eng.renderer));
    const pmrem = new THREE.PMREMGenerator(eng.renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = MODEL_LOOK.envInt;
    pmrem.dispose();
    const extent = geometry.extent || 5;
    const key = new THREE.DirectionalLight(0xe8eeff, 1.25);
    key.position.set(-0.6, 0.55, 0.8).multiplyScalar(extent * 6);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0xffb98a, 1.1);
    rim.position.set(0.85, 0.2, -0.7).multiplyScalar(extent * 6);
    scene.add(rim);

    const meshes = [];
    const build = name => {
      for (const mesh of meshes) { group.remove(mesh); if (mesh.geometry) mesh.geometry.dispose(); if (mesh.isSprite) mesh.material.dispose(); }
      meshes.length = 0;
      const palette = name && name !== 'cpk' && def.palettes ? def.palettes[name] : null;
      const lit = [], dim = [], halves = [];
      const colourOf = index => {
        const element = tint.setHex(ELEMENT_TINT[atoms[index][4]] || ELEMENT_TINT[5]).clone();
        if (!palette || !palette[index]) return element;
        const [r, g, b] = palette[index];
        const muted = Math.abs(r - 0.56) < 0.03 && Math.abs(g - 0.6) < 0.03 && Math.abs(b - 0.68) < 0.03;
        return muted ? element.lerp(SLATE, 0.62).multiplyScalar(0.78) : new THREE.Color(MODEL_LOOK.focus);
      };
      const colours = atoms.map((_, index) => colourOf(index));
      const focus = new THREE.Color(MODEL_LOOK.focus);
      atoms.forEach((atom, index) => (colours[index].equals(focus) ? lit : dim).push({ atom, colour: colours[index] }));
      for (const bond of geometry.bonds || []) {
        const [ax, ay, az, bx, by, bz, radius, order, ox, oy, oz, ia, ib] = bond;
        const ca = colours[ia] || colours[0], cb = colours[ib] || colours[0];
        const a = [ax, ay, az], b = [bx, by, bz], mid = [(ax + bx) / 2, (ay + by) / 2, (az + bz) / 2];
        const glow = ca.equals(focus) || cb.equals(focus);
        const r = stick * (glow ? 1.3 : 1);
        if (order === 2 && (ox || oy || oz)) {
          const length = Math.hypot(ox, oy, oz) || 1;             // the pipeline gives a direction; the two lines sit just under two radii apart
          for (const side of [-1, 1]) {
            const o = [ox / length * side * stick * 2.1, oy / length * side * stick * 2.1, oz / length * side * stick * 2.1];
            const aa = [ax + o[0], ay + o[1], az + o[2]], mm = [mid[0] + o[0], mid[1] + o[1], mid[2] + o[2]], bb = [bx + o[0], by + o[1], bz + o[2]];
            halves.push({ a: aa, b: mm, r: r * 0.68, colour: ca }, { a: mm, b: bb, r: r * 0.68, colour: cb });
          }
        } else {
          halves.push({ a, b: mid, r, colour: ca }, { a: mid, b, r, colour: cb });
        }
      }
      colouredSpheres(group, surface.atom, dim, ball);
      colouredSpheres(group, surface.focus, lit, ball * 1.06);
      colouredBonds(group, surface.atom, halves);
      // the glow of a highlighted group is a soft additive halo, not a bloom pass: bloom would make the transparent background opaque
      const sprite = texturesFor(eng.renderer).sprite;
      for (const item of lit) {
        const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: sprite, color: 0x2f7fe8, transparent: true, opacity: 0.26,
          blending: THREE.AdditiveBlending, depthWrite: false }));
        const [x, y, z] = item.atom;
        halo.position.set(x, y, z);
        halo.scale.set(ball * 5.5, ball * 5.5, 1);
        group.add(halo);
        meshes.push(halo);
      }
    };

    let passes = null;
    const api = { canvas, base: null, draw: null, palette: build, state: null };
    const distance0 = 7.2 * extent;                                 // the stage's default zoom of 1.8 brings it to 4 extents
    const base = { position: geometry.centre.map((n, i) => n + distance0 * (i === 1 ? 0.25 : 1)), target: geometry.centre.slice(), up: [0, 1, 0] };
    const target = new THREE.Vector3();
    const draw = () => {
      const { state } = api;
      const off = state ? [state.position[0] - state.target[0], state.position[1] - state.target[1], state.position[2] - state.target[2]] : [1, 0.25, 1];
      const distance = Math.hypot(off[0], off[1], off[2]) || distance0;
      const angle = Math.atan2(off[2], off[0]) - Math.PI / 4;      // the base position looks along the diagonal (1, y, 1)
      target.copy(centre).applyMatrix4(group.matrixWorld);
      camera.position.set(target.x + distance * Math.cos(MODEL_ELEV) * Math.sin(angle),
        target.y + distance * Math.sin(MODEL_ELEV), target.z + distance * Math.cos(MODEL_ELEV) * Math.cos(angle));
      camera.up.set(0, 1, 0);
      camera.lookAt(target);
      const live = engineFor(columns, rows);
      live.renderer.toneMappingExposure = 1.0;
      live.renderer.setClearColor(0x000000, 0);                        // nothing behind the molecule
      if (cpu) {
        live.renderer.render(scene, camera);
      } else {
        if (!passes) {
          passes = [new RenderPass(scene, camera), new OutputPass()];
          const grain = new ShaderPass(GRAIN);
          grain.uniforms.uAmount.value = 0.02;
          grain.uniforms.uVignette.value = 0.16;
          grain.uniforms.uSize.value.set(columns / 2, rows / 2);
          passes.push(grain);
        }
        if (!live.composer) live.composer = new EffectComposer(live.renderer, new THREE.WebGLRenderTarget(columns, rows, { type: THREE.HalfFloatType, samples: 4 }));
        live.composer.passes = passes;
        live.composer.render();
      }
      ctx.drawImage(live.canvas, 0, 0, canvas.width, canvas.height);
    };
    api.base = base;
    api.draw = draw;
    return api;
  }

  S.models = { create: createModel };
  // the engine and its parts, for other three.js packs (cells.js reads it when it first draws)
  S.three = { THREE, LOOKS, RoomEnvironment, surfaces, texturesFor, engine, engineFor, EffectComposer, RenderPass, BokehPass,
    UnrealBloomPass, OutputPass, ShaderPass, GRAIN };

  S.scenes.cinema = { build, frame, snapshot };
})();
