// Layout is independent of chemical identity: fit the complete authored scene.
export function collectionLayout(count, width, height, rowHeight = 250) {
  let best;
  for (let columns = 1; columns <= count; columns++) {
    const rows = Math.ceil(count / columns);
    const w = columns * 360 + (columns - 1) * 16;
    const h = rows * rowHeight + (rows - 1) * 16;
    const scale = Math.min(width / w, height / h);
    if (!best || scale > best.scale)
      best = { columns, width: w, height: h, scale };
  }
  return best;
}
export function fittedCamera(width, height, sceneWidth, sceneHeight, maxScale=Infinity) {
  const scale = Math.min(
    maxScale,
    Math.max(1, width - 60) / sceneWidth,
    Math.max(1, height - 60) / sceneHeight,
  );
  return {
    scale,
    x: (width - sceneWidth * scale) / 2,
    y: (height - sceneHeight * scale) / 2,
  };
}
export function createMoleculeStage(host, scene, layout, {maxScale=Infinity} = {}) {
  const stage = document.createElement("div");
  stage.className = "molecule-stage";
  stage.tabIndex = 0;
  stage.setAttribute(
    "aria-label",
    "Molecular drawing: drag to pan; plus or minus to zoom; zero to fit",
  );
  scene.classList.add("molecular-scene");
  stage.append(scene);
  host.append(stage);
  let camera,
    dimensions,
    drag,
    dragged = false;
  function apply() {
    // Keep labels at UI scale when fitting a small molecule to a large stage.
    scene.style.setProperty("--molecule-label-scale", Math.min(1, 1 / camera.scale));
    scene.style.transform = `translate(${camera.x}px, ${camera.y}px) scale(${camera.scale})`;
  }
  function fit() {
    if (!stage.clientWidth || !stage.clientHeight) return;
    dimensions = layout(stage.clientWidth - 60, stage.clientHeight - 60);
    scene.style.width = dimensions.width + "px";
    scene.style.height = dimensions.height + "px";
    camera = fittedCamera(
      stage.clientWidth,
      stage.clientHeight,
      dimensions.width,
      dimensions.height,
      maxScale,
    );
    apply();
  }
  function zoom(factor, x = stage.clientWidth / 2, y = stage.clientHeight / 2) {
    if (!camera) return;
    const scale = Math.max(0.02, Math.min(12, camera.scale * factor)),
      ratio = scale / camera.scale;
    camera = {
      scale,
      x: x - (x - camera.x) * ratio,
      y: y - (y - camera.y) * ratio,
    };
    apply();
  }
  stage.addEventListener("pointerdown", (e) => {
    if (!camera || e.button !== 0 || e.target.closest("button")) return;
    dragged = false;
    drag = {
      id: e.pointerId,
      x: e.clientX,
      y: e.clientY,
      camera: { ...camera },
    };
  });
  stage.addEventListener("pointermove", (e) => {
    if (!drag || drag.id !== e.pointerId) return;
    const dx = e.clientX - drag.x,
      dy = e.clientY - drag.y;
    if (!dragged && Math.hypot(dx, dy) < 4) return;
    dragged = true;
    stage.setPointerCapture(e.pointerId);
    camera = { ...drag.camera, x: drag.camera.x + dx, y: drag.camera.y + dy };
    apply();
  });
  const release = (e) => {
    if (drag?.id === e.pointerId) {
      drag = null;
      if (stage.hasPointerCapture(e.pointerId))
        stage.releasePointerCapture(e.pointerId);
    }
  };
  stage.addEventListener("pointerleave", (e) => {
    if (!stage.hasPointerCapture(e.pointerId)) release(e);
  });
  stage.addEventListener("lostpointercapture", release);
  stage.addEventListener("pointerup", release);
  stage.addEventListener("pointercancel", release);
  stage.addEventListener(
    "click",
    (e) => {
      if (dragged) {
        e.stopPropagation();
        e.preventDefault();
        dragged = false;
      }
    },
    true,
  );
  stage.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      if (!camera) return;
      if (e.ctrlKey || e.metaKey) {
        const r = stage.getBoundingClientRect();
        zoom(
          Math.exp(-e.deltaY * 0.005),
          e.clientX - r.left,
          e.clientY - r.top,
        );
      } else {
        camera.x -= e.deltaX;
        camera.y -= e.deltaY;
        apply();
      }
    },
    { passive: false },
  );
  stage.addEventListener("keydown", (e) => {
    if (e.target.closest("button")) return;
    if (["+", "=", "-", "0"].includes(e.key)) {
      e.preventDefault();
      if (e.key === "0") fit();
      else zoom(e.key === "-" ? 0.8 : 1.25);
    }
  });
  const observer = new ResizeObserver(fit);
  observer.observe(stage);
  return { fit, zoom, destroy: () => observer.disconnect() };
}
