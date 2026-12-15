import fs from 'node:fs/promises';

// Tightly framed activity icon; the plugin listing retains its padded logo.
export const specdeckIcon = {
  src: 'data:image/png;base64,' + (await fs.readFile(new URL('../assets/specdeck-activity-icon.png', import.meta.url))).toString('base64'),
  mimeType: 'image/png',
  sizes: ['128x128'],
};

// Codex masks navigation icons to monochrome. Keep the background transparent
// so the host retains the diamond silhouette, not the square PNG canvas.
export const specdeckNavigationIcon = {
  src: 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M10 1 19 10 10 19 1 10Z" fill="#0F766E"/></svg>'),
  mimeType: 'image/svg+xml',
  sizes: ['20x20'],
};
