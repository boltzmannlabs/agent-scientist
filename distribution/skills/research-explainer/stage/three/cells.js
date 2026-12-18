// Cells scene pack: an early embryo dividing, drawn as a labelled schematic in the material of
// film's opening. The picture is invented (it says so on screen) and is a pure function of time:
// each division round splits every cell in two along a direction fixed by the cell's own number,
// the children move apart and settle against their neighbours, and nothing grows in between.
(() => {
  'use strict';
  const S = window.SciStage;
  const U = S.util;
  const W = U.W, H = U.H;
  const ROUND = 1.9;                     // seconds one division takes, from one cell to two settled ones
  const TINTS = [0xEBC9C0, 0xE3BDB6, 0xE6C3CC, 0xEFD0BB, 0xE8C8BC, 0xE0BCC6];
  const LOOK = { exposure: 0.62, bloom: 0.16, bloomRadius: 0.5, bloomThreshold: 0.92, key: 1.1, rim: 0.9, glow: 0.3 };
  const LIVE = new WeakMap();

  if (!document.getElementById('sci-cells-style')) {
    const style = U.el('style', '', `
      .layer.cells { position: absolute; overflow: hidden; }
      .layer.cells canvas.screen { display: block; width: 100%; height: 100%; }
      .layer.cells .tag { position: absolute; right: 18px; bottom: 14px; font-size: 22px; line-height: 1.2;
        color: rgba(233,238,246,.78); letter-spacing: .01em; text-shadow: 0 1px 10px rgba(7,11,19,.9); }
    `);
    style.id = 'sci-cells-style';
    document.head.appendChild(style);
  }

  const hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
  const shrinkOf = round => Math.pow(2, -round / 3);          // the volume is shared: each child keeps half

  // The cells at time t: the lineage replayed for every division whose time has come.
  function cellsAt(t, divisions) {
    let cells = [{ p: [0, 0, 0], r: 1, id: 1, round: 0 }];
    let progress = 1;
    divisions.forEach((at, round) => {
      if (t < at) return;
      progress = U.ease.inout(U.clamp01((t - at) / ROUND));
      const next = [];
      for (const cell of cells) {
        const axis = [hash(cell.id * 3 + 0.11) - 0.5, hash(cell.id * 3 + 0.47) - 0.5, hash(cell.id * 3 + 0.83) - 0.5];
        const length = Math.hypot(axis[0], axis[1], axis[2]) || 1;
        const childR = cell.r * (1 + (shrinkOf(1) - 1) * progress);      // the parent's volume is shared as they part
        const reach = childR * progress;                       // children end up touching, not inside each other
        for (const side of [-1, 1]) {
          next.push({ p: [cell.p[0] + axis[0] / length * reach * side, cell.p[1] + axis[1] / length * reach * side,
            cell.p[2] + axis[2] / length * reach * side], r: childR, id: cell.id * 2 + (side > 0 ? 1 : 0), round: round + 1 });
        }
      }
      cells = next;
    });
    const radius = cells[0].r;
    for (let pass = 0; pass < 6; pass++) {                      // neighbours that landed inside each other slide apart
      for (let i = 0; i < cells.length; i++) for (let j = i + 1; j < cells.length; j++) {
        const a = cells[i], b = cells[j];
        const delta = [a.p[0] - b.p[0], a.p[1] - b.p[1], a.p[2] - b.p[2]];
        const distance = Math.hypot(delta[0], delta[1], delta[2]) || 1e-4;
        const overlap = a.r + b.r - distance;
        if (overlap > 0) for (let k = 0; k < 3; k++) { a.p[k] += delta[k] / distance * overlap * 0.5; b.p[k] -= delta[k] / distance * overlap * 0.5; }
      }
    }
    let spread = 0;
    for (const cell of cells) spread = Math.max(spread, Math.hypot(cell.p[0], cell.p[1], cell.p[2]) + cell.r);
    return { cells, radius, spread, progress };
  }

  function build(def, key) {
    const width = W, height = H;
    const node = U.el('div', 'layer cells');
    node.style.width = `${width}px`;
    node.style.height = `${height}px`;
    const canvas = U.canvas(width, height);
    canvas.className = 'screen';
    node.appendChild(canvas);
    const tag = U.el('span', 'tag', U.esc(def.label || 'Illustrative · schematic'));
    node.appendChild(tag);
    LIVE.set(node, { def, key, canvas, ctx: canvas.getContext('2d'), scene: null, mesh: null, passes: null });
    return node;
  }

  function sceneFor(st) {
    if (st.scene) return st.scene;
    const three = S.three;                                       // the shared engine, published by cinema.js
    const { THREE, LOOKS, surfaces, texturesFor } = three;
    const look = LOOKS.pearl;
    const cpu = S.state.cfg.profile === 'cpu';
    const scene = new THREE.Scene();
    const sky = new THREE.CanvasTexture((() => {
      const c = document.createElement('canvas');
      c.width = 64; c.height = 512;
      const g = c.getContext('2d');
      const gradient = g.createLinearGradient(0, 0, 0, 512);
      gradient.addColorStop(0, '#2a1720');
      gradient.addColorStop(0.55, '#120b12');
      gradient.addColorStop(1, '#07050a');
      g.fillStyle = gradient;
      g.fillRect(0, 0, 64, 512);
      return c;
    })());
    sky.colorSpace = THREE.SRGBColorSpace;
    scene.background = sky;
    const camera = new THREE.PerspectiveCamera(30, W / H, 0.05, 500);
    const group = new THREE.Group();
    scene.add(group);
    const eng = three.engine();
    const surface = surfaces(look, cpu, texturesFor(eng.renderer));
    const pmrem = new THREE.PMREMGenerator(eng.renderer);
    scene.environment = pmrem.fromScene(new three.RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.95;
    pmrem.dispose();
    const key = new THREE.DirectionalLight(0xffe4d6, LOOK.key);
    key.position.set(-0.6, 0.6, 0.8);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0xff9fb0, LOOK.rim);
    rim.position.set(0.85, 0.15, -0.7);
    scene.add(rim);
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: texturesFor(eng.renderer).burst, color: 0xffc9a8,
      transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false }));
    scene.add(glow);
    const mesh = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 40, 28), surface.atom, 16);
    mesh.frustumCulled = false;
    group.add(mesh);
    const nucleus = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 20, 14),
      cpu ? surface.detail : surfaces({ ...look, transmission: 0, iridescence: 0.1 }, cpu, texturesFor(eng.renderer)).bond, 16);
    nucleus.frustumCulled = false;
    group.add(nucleus);
    st.scene = { THREE, cpu, scene, camera, group, mesh, nucleus, glow, look, tint: new THREE.Color(), matrix: new THREE.Matrix4(),
      quaternion: new THREE.Quaternion(), scale: new THREE.Vector3(), position: new THREE.Vector3() };
    return st.scene;
  }

  function frame(live, layer, t) {
    const st = LIVE.get(live.node);
    if (!st || !S.three) return;
    const def = live.def || layer;
    const view = sceneFor(st);
    const { THREE, cpu, scene, camera, group, mesh, nucleus, glow } = view;
    const { cells, radius, spread, progress } = cellsAt(t - def.start, def.divisions.map(at => at - def.start));
    const tau = Math.max(0, t - def.start);
    group.rotation.set(0.42 + 0.05 * Math.sin(tau * 0.21), tau * 0.16, 0.08 * Math.sin(tau * 0.17));
    mesh.count = cells.length;
    nucleus.count = cells.length;
    const squeeze = Math.sin(Math.PI * (1 - progress)) * 0.16 * (cells.length > 1 ? 1 : 0);   // a cell lengthens as it splits
    cells.forEach((cell, index) => {
      const wobble = 1 + 0.02 * Math.sin(tau * 1.3 + cell.id);                   // a living surface, never a still one
      view.position.set(cell.p[0], cell.p[1], cell.p[2]);
      view.quaternion.identity();
      view.matrix.compose(view.position, view.quaternion, view.scale.set(cell.r * wobble * (1 + squeeze), cell.r * wobble * (1 - squeeze * 0.5), cell.r * wobble));
      mesh.setMatrixAt(index, view.matrix);
      mesh.setColorAt(index, view.tint.setHex(TINTS[cell.id % TINTS.length]));
      view.matrix.compose(view.position, view.quaternion, view.scale.setScalar(cell.r * 0.34 * wobble));
      nucleus.setMatrixAt(index, view.matrix);
      nucleus.setColorAt(index, view.tint.setHex(0xE7B8B0));
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    nucleus.instanceMatrix.needsUpdate = true;
    if (nucleus.instanceColor) nucleus.instanceColor.needsUpdate = true;
    const distance = spread * 4.4 + 1.2;
    camera.position.set(distance * 0.16, distance * 0.2, distance);
    camera.up.set(0, 1, 0);
    camera.lookAt(0, 0, 0);
    glow.scale.set(spread * 7.5, spread * 7.5, 1);
    glow.position.set(0, 0, -spread * 2.5);
    glow.material.opacity = LOOK.glow;

    const density = Number(S.util.engine) || 1;
    const eng = S.three.engineFor(Math.round(W * density), Math.round(H * density));
    eng.renderer.toneMappingExposure = LOOK.exposure;
    if (cpu) {
      eng.renderer.render(scene, camera);
    } else {
      if (!st.passes) {
        const { RenderPass, UnrealBloomPass, OutputPass, BokehPass, ShaderPass, GRAIN } = S.three;
        st.passes = [new RenderPass(scene, camera),
          new UnrealBloomPass(new THREE.Vector2(W, H), LOOK.bloom, LOOK.bloomRadius, LOOK.bloomThreshold), new OutputPass()];
        const grain = new ShaderPass(GRAIN);
        grain.uniforms.uAmount.value = 0.045;
        grain.uniforms.uVignette.value = 0.4;
        grain.uniforms.uSize.value.set(W / 2, H / 2);
        st.passes.push(grain);
      }
      if (!eng.composer) eng.composer = new S.three.EffectComposer(eng.renderer,
        new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4 }));
      eng.composer.passes = st.passes;
      eng.composer.render();
    }
    st.ctx.drawImage(eng.canvas, 0, 0, W, H);
    live._sig = `${cells.length}:${Math.round(t * 30)}`;
  }

  function snapshot(live) {
    const st = LIVE.get(live.node);
    if (!st) return null;
    const wrap = U.el('div', 'layer cells');
    const copy = U.canvas(W, H);
    copy.className = 'screen';
    copy.getContext('2d').drawImage(st.canvas, 0, 0, W, H);
    wrap.appendChild(copy);
    wrap.appendChild(U.el('span', 'tag', U.esc(st.def.label || 'Illustrative · schematic')));
    return wrap;
  }

  S.scenes.cells = { build, frame, snapshot, signature: live => live._sig || '0' };
})();
