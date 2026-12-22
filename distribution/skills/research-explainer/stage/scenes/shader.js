// Generic procedural GLSL shader scene pack.
// Shares one offscreen WebGL context across all shader layers (preserving VRAM for structures)
// and copies each rendered frame into the layer's 2D canvas.
// Uniforms provided to every fragment shader:
//   uniform float uTime;       // seconds elapsed in this shot
//   uniform float uProgress;   // 0.0 -> 1.0 across the shot duration
//   uniform vec2  uResolution; // canvas width, height in pixels
//   uniform float uSeed;       // optional per-shot seed
(() => {
  'use strict';
  const S = window.SciStage;
  const U = S.util;
  const W = U.W, H = U.H;

  if (!document.getElementById('sci-shader-style')) {
    const style = U.el('style', '', '.layer.shader { position: absolute; overflow: hidden; } .layer.shader canvas { display: block; width: 100%; height: 100%; }');
    style.id = 'sci-shader-style';
    document.head.appendChild(style);
  }

  const VERT_SRC = `
    attribute vec2 aPos;
    void main() {
      gl_Position = vec4(aPos, 0.0, 1.0);
    }
  `;

  let ENGINE = null;
  function engine() {
    if (ENGINE && ENGINE.gl.isContextLost()) ENGINE = null;
    if (!ENGINE) {
      const canvas = document.createElement('canvas');
      canvas.width = W;
      canvas.height = H;
      const gl = canvas.getContext('webgl2', { antialias: false, preserveDrawingBuffer: true })
        || canvas.getContext('webgl', { antialias: false, preserveDrawingBuffer: true });
      if (!gl) throw new Error('WebGL unavailable for shader scene pack');
      const buf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
      ENGINE = { canvas, gl, buf, programs: new Map() };
    }
    return ENGINE;
  }

  function compile(gl, type, src) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      const log = gl.getShaderInfoLog(sh) || 'unknown compile error';
      gl.deleteShader(sh);
      throw new Error(`GLSL compile error: ${log}`);
    }
    return sh;
  }

  function programFor(fragSrc) {
    const eng = engine();
    const gl = eng.gl;
    if (eng.programs.has(fragSrc)) return eng.programs.get(fragSrc);
    const fullFrag = /precision\s+\w+\s+float/.test(fragSrc)
      ? fragSrc
      : `precision highp float;\n${fragSrc}`;
    const vs = compile(gl, gl.VERTEX_SHADER, VERT_SRC);
    const fs = compile(gl, gl.FRAGMENT_SHADER, fullFrag);
    const prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    gl.deleteShader(vs);
    gl.deleteShader(fs);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
      const log = gl.getProgramInfoLog(prog) || 'unknown link error';
      gl.deleteProgram(prog);
      throw new Error(`GLSL link error: ${log}`);
    }
    const entry = {
      prog,
      aPos: gl.getAttribLocation(prog, 'aPos'),
      uTime: gl.getUniformLocation(prog, 'uTime'),
      uProgress: gl.getUniformLocation(prog, 'uProgress'),
      uResolution: gl.getUniformLocation(prog, 'uResolution'),
      uSeed: gl.getUniformLocation(prog, 'uSeed'),
    };
    eng.programs.set(fragSrc, entry);
    return entry;
  }

  S.scenes.shader = {
    build(def) {
      const node = U.el('div', 'layer shader');
      const canvas = U.el('canvas', 'screen');
      canvas.width = W;
      canvas.height = H;
      node.appendChild(canvas);
      const ctx = canvas.getContext('2d');
      const frag = String(def.frag || '');
      const seed = Number(def.seed) || 0;
      const duration = Math.max(0.01, Number(def.duration) || 1);
      // Compile eagerly so any GLSL error surfaces during init/warm rather than mid-render.
      programFor(frag);
      node._shaderState = { ctx, frag, seed, duration };
      return node;
    },

    frame(live, layer, t) {
      const st = live && live.node && live.node._shaderState;
      if (!st) return;
      const eng = engine();
      const gl = eng.gl;
      const entry = programFor(st.frag);
      const localT = Math.max(0, t - (layer.start || 0));
      const progress = U.clamp01(localT / st.duration);

      gl.viewport(0, 0, W, H);
      gl.useProgram(entry.prog);
      gl.bindBuffer(gl.ARRAY_BUFFER, eng.buf);
      gl.enableVertexAttribArray(entry.aPos);
      gl.vertexAttribPointer(entry.aPos, 2, gl.FLOAT, false, 0, 0);
      if (entry.uTime) gl.uniform1f(entry.uTime, localT);
      if (entry.uProgress) gl.uniform1f(entry.uProgress, progress);
      if (entry.uResolution) gl.uniform2f(entry.uResolution, W, H);
      if (entry.uSeed) gl.uniform1f(entry.uSeed, st.seed);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);

      st.ctx.clearRect(0, 0, W, H);
      st.ctx.drawImage(eng.canvas, 0, 0);
    },
  };
})();
