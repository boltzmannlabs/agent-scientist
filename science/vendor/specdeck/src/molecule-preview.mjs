import {Worker} from 'node:worker_threads';

const MAX_SVG_BYTES = 2 * 1024 * 1024;
let active = 0;
const waiting = [];
const failure = message => Object.assign(new Error(message), {code: 'molecule_preview_failed'});

// Only the shared renderer's finished 2D molecule SVG enters this path.
// Each worker is discarded after use, including its WebAssembly memory.
export async function moleculePNG(svg) {
  if (typeof svg !== 'string' || Buffer.byteLength(svg) > MAX_SVG_BYTES) {
    throw failure('Molecule drawing is missing or exceeds the preview size limit.');
  }
  if (active >= 2) {
    if (waiting.length >= 8) throw failure('Molecule previews are busy; retry shortly.');
    await new Promise(resolve => waiting.push(resolve));
  } else active++;
  try {
    return await new Promise((resolve, reject) => {
      const worker = new Worker(new URL('./molecule-preview-worker.mjs', import.meta.url), {
        workerData: svg, execArgv: [], resourceLimits: {maxOldGenerationSizeMb: 64},
      });
      let settled = false;
      const finish = async (error, png) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        await worker.terminate();
        if (error) reject(failure(error));
        else resolve(Buffer.from(png));
      };
      const timer = setTimeout(() => finish('Molecule preview timed out; retry or simplify the depiction.'), 15000);
      worker.once('message', message => finish(message.error, message.png));
      worker.once('error', () => finish('Molecule preview worker failed.'));
      worker.once('exit', () => finish('Molecule preview worker stopped before returning an image.'));
    });
  } finally {
    const next = waiting.shift();
    if (next) next();
    else active--;
  }
}
