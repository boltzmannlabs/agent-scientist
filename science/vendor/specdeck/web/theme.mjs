// Host-independent theme state. No report mutations, polling or per-point DOM reads.
export const LIGHT_THEME = Object.freeze({mode:'light', background:'#ffffff', grid:'#eeeae5',
  frame:'#c9c3ba', label:'#8d877f', ink:'#171717', negative:'#be123c',
  overlay:'rgba(255,255,255,.9)', muted:'#6b6b6b', analyteText:'#0f766e',
  nonAnalyteText:'#dc2626', unclassifiedText:'#72777b', selectionTicks:'#45413c'});
const tokens = {background:'plot-bg',grid:'plot-grid',frame:'plot-frame',label:'plot-label',
  ink:'plot-ink',negative:'negative-signal',overlay:'plot-overlay',muted:'muted',
  analyteText:'analyte-text',nonAnalyteText:'non-analyte-text',unclassifiedText:'unclassified-text',selectionTicks:'selection-ticks'};
let current = LIGHT_THEME, controller;
const listeners = new Set();
export const getTheme = () => current;
export function subscribeTheme(listener) {listeners.add(listener);return () => listeners.delete(listener);}
export function createThemeController(document, window, changed) {
  const root = document.documentElement, media = window.matchMedia?.('(prefers-color-scheme: dark)');
  let hostTheme, previous, swatch, colourProbe;
  function update(context = {}) {
    if (context.theme === 'dark' || context.theme === 'light') hostTheme = context.theme;
    const mode = hostTheme ?? (media?.matches ? 'dark' : 'light');
    root.dataset.theme = mode;
    const style = window.getComputedStyle(root);
    const resolved = {mode};
    for (const [key, token] of Object.entries(tokens)) {
      resolved[key] = style.getPropertyValue('--'+token).trim() || LIGHT_THEME[key];
      // Canvas cannot resolve light-dark() itself; resolve it in the themed DOM.
      if (/light-dark\(/i.test(resolved[key])) {
        if (!colourProbe) {
          colourProbe = document.createElement('span');
          colourProbe.hidden = true;
          root.appendChild(colourProbe);
        }
        colourProbe.style.color = resolved[key];
        resolved[key] = window.getComputedStyle(colourProbe).color;
      }
    }
    // Heatmaps interpolate RGB components. Resolve arbitrary host CSS colours
    // once per update (including rgb(), short hex and wide-gamut colour syntax).
    if (!/^#[0-9a-f]{6}$/i.test(resolved.background)) {
      swatch ??= document.createElement('canvas').getContext('2d', {willReadFrequently:true});
      swatch.clearRect(0,0,1,1);
      swatch.fillStyle = resolved.background;
      swatch.fillRect(0,0,1,1);
      resolved.background = '#'+Array.from(swatch.getImageData(0,0,1,1).data).slice(0,3).map(v=>v.toString(16).padStart(2,'0')).join('');
    }
    const signature = JSON.stringify(resolved);
    if (signature !== previous) {previous = signature; changed(Object.freeze(resolved));}
  }
  const systemChanged = () => {if (!hostTheme) update();};
  media?.addEventListener('change',systemChanged);
  update();
  return {update, dispose() {media?.removeEventListener('change',systemChanged);colourProbe?.remove();}};
}
export function initializeTheme() {
  if (!controller && typeof document !== 'undefined' && typeof window !== 'undefined') {
    controller = createThemeController(document, window, value => {
      current = value;
      for (const listener of listeners) listener(value);
    });
  }
  return controller;
}
export function updateHostTheme(context) {initializeTheme()?.update(context);}
// Replace only default drawing inks with CSS tokens, before hit targets are added.
// SVG geometry, atom IDs and supplied image assets are untouched. CSS updates live.
export function themeDrawing(svg) {
  const colors = {'#000000':'--molecule-ink','#000':'--molecule-ink',black:'--molecule-ink',
    '#171717':'--molecule-ink','#44403c':'--molecule-ink','#57534e':'--molecule-ink',
    '#78716c':'--molecule-muted','#0000ff':'--molecule-nitrogen'};
  for (const element of svg.querySelectorAll('*')) {
    for (const property of ['fill','stroke']) {
      const inline = element.style.getPropertyValue(property);
      const original = inline || element.getAttribute(property);
      if (!original) continue;
      const rgb = original.match(/^rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)$/i);
      const key = rgb ? '#'+rgb.slice(1).map(v=>Number(v).toString(16).padStart(2,'0')).join('') : original.toLowerCase();
      const token = colors[key];
      if (token) {
        const value = 'var('+token+', '+original+')';
        if (inline) element.style.setProperty(property,value);
        else element.setAttribute(property,value);
      }
      if (element.tagName.toLowerCase() === 'rect' && property === 'fill' && /^(#fff|#ffffff|white)$/i.test(key)) element.style.fill = 'transparent';
    }
  }
}

// Keep thumbnails as inert images. Only neutral drawing inks follow the host;
// elemental and authored colours retain their original SVG fallback values.
export function thumbnailImage(source, document) {
  const {DOMParser, XMLSerializer} = document.defaultView;
  const svg = new DOMParser().parseFromString(source, 'image/svg+xml').documentElement;
  if (svg.localName !== 'svg') throw new Error('Invalid thumbnail SVG');
  themeDrawing(svg);
  svg.style.setProperty('--molecule-ink', current.ink);
  svg.style.setProperty('--molecule-muted', current.muted);
  return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(svg));
}
