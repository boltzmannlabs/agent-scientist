// Reference scene pack: one minimal renderer that shows how a pack adds a layer type to the stage.
// A renderer is { build(def, key) -> node, frame?(live, layer, t), snapshot?(live) -> node }.
(() => {
  'use strict';
  const S = window.SciStage;
  const style = S.util.el('style', '', '.layer.callout { display: flex; align-items: center; justify-content: center; } ' +
    '.layer.callout p { margin: 0; font-size: 40px; color: var(--ink-2); text-align: center; }');
  document.head.appendChild(style);
  S.scenes.callout = {
    build(def) {
      const node = S.util.el('div', 'layer callout', `<p>${S.util.esc(def.text || '')}</p>`);
      return node;
    },
  };
})();
