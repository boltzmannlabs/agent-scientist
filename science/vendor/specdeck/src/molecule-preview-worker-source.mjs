import {parentPort, workerData} from 'node:worker_threads';
import {readFile} from 'node:fs/promises';
import {initWasm, Resvg} from '@resvg/resvg-wasm';

// RDKit writes lettering as paths. No fonts, external images or browser are needed.
// The WASM receives bytes, never a URL, and exposes no filesystem/network imports.
globalThis.fetch = () => {throw new Error('Network access is disabled for molecule previews.');};
try {
  const svg = workerData;
  const tags = new Set(['svg','g','path','rect','ellipse','circle','line','polygon','polyline']);
  if (/<!DOCTYPE|<!ENTITY|\b(?:[\w-]+:)?href\s*=|\bon\w+\s*=|url\s*\(/i.test(svg)
      || [...svg.matchAll(/<\/?([A-Za-z][\w:-]*)\b/g)].some(match => !tags.has(match[1]))) {
    throw new Error('Unsupported content in the generated molecule drawing.');
  }
  await initWasm(await readFile(new URL('./resvg.wasm', import.meta.url)));
  let renderer, image;
  try {
    renderer = new Resvg(svg, {font: {loadSystemFonts: false}, fitTo: {mode: 'width', value: 1080}, background: '#ffffff'});
    if (renderer.width !== 360 || renderer.height !== 220 || renderer.imagesToResolve().length) {
      throw new Error('Unexpected dimensions or external resources in the molecule drawing.');
    }
    image = renderer.render();
    if (image.width !== 1080 || image.height !== 660) throw new Error('Unexpected molecule preview dimensions.');
    const png = image.asPng();
    if (png.byteLength > 4 * 1024 * 1024) throw new Error('Molecule preview exceeds the image size limit.');
    parentPort.postMessage({png});
  } finally {
    image?.free();
    renderer?.free();
  }
} catch (error) {
  parentPort.postMessage({error: error.message});
}
