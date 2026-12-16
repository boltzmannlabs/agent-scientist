// Public scheme facade. Keep these exports stable for package validation,
// interactive viewing and static SVG export; replace the engine behind it.
import { resolveMoleculeDrawing } from "./molecule-drawing.mjs";
import { normalizeScheme } from "./scheme-contract.mjs";
import { drawingBounds, wrapText, textWidth } from "./scheme-measure.mjs";
import { layoutReactionScene } from "./scheme-layout.mjs";
export {
  ARROWS,
  normalizeScheme,
  schemeMoleculeIDs,
  validateScheme,
} from "./scheme-contract.mjs";
export { drawingBounds, wrapText } from "./scheme-measure.mjs";
export { arcPoint } from "./scheme-geometry.mjs";

// This adapter is the only layout layer that reads molecular drawings and asset
// dimensions. The engine receives measured boxes, never molecular data or SVG.
export function prepareSchemeScene(view, molecules, assets = []) {
  const v = normalizeScheme(view),
    items = [];
  for (const item of v.items) {
    const m = resolveMoleculeDrawing(molecules[item.molecule_id], item);
    const caption =
      item.caption ?? (item.kind === "molecule" ? m?.title : "") ?? "";
    let w, h, bounds;
    if (item.kind === "molecule" && item.representation !== "3d") {
      bounds = drawingBounds(m);
      w = bounds[2] * 0.8;
      h = bounds[3] * 0.8;
    } else if (item.kind === "text") {
      w = Math.max(48, ...item.text.split("\n").map((t) => t.length * 10));
      h = item.text.split("\n").length * 24 + 12;
    } else if (item.kind === "image") {
      const a = assets.find((a) => a.id === item.asset_id);
      h = 160;
      w = Math.min(300, (h * a.width) / a.height);
      h = (w * a.height) / a.width;
    } else {
      w = 230;
      h = 180;
    }
    if (item.size) [w, h] = item.size;
    // Use the wrapping metric here too: a nearly fitting word must not lose
    // its final character to a second line through rounding or a different scale.
    const captionWidth = Math.min(
      170,
      Math.max(...caption.split("\n").map((line) => textWidth(line, 13))) + 2,
    );
    w = Math.max(w, captionWidth);
    const lines = caption ? wrapText(caption, w, 13) : [];
    const b = {
      id: item.id,
      item,
      w,
      h: h + lines.length * 17 + (lines.length ? 12 : 0),
      drawingHeight: h,
      bounds,
      captionLines: lines,
      x: 0,
      y: 0,
    };
    items.push(b);
  }
  // Authored prose belongs in the inspector, not the drawing bounds.
  const notes = [];
  return { view: v, items, notes };
}

export function layoutScheme(
  view,
  molecules,
  assets = [],
  viewport = { width: 1000, height: 650 },
) {
  return layoutReactionScene(
    prepareSchemeScene(view, molecules, assets),
    viewport,
  );
}
