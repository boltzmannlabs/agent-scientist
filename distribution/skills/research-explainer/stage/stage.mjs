// Stage renderer: captures the deterministic stage page frame by frame into an MP4.
//
// usage:
//   node stage.mjs <stage.json> <out.mp4> [--ffmpeg <path>] [--web <dir>] [--browsers <dir>]
//                   [--audio <wav>] [--fps 30] [--from <s>] [--to <s>] [--crf 17]
//                   [--stills <t1,t2,...>] [--stills-dir <dir>] [--no-video] [--profile gpu|cpu]
//                   [--scale <structure resolution, 0.25 to 1>] [--outline] [--4k]
//
// Every 3D layer is drawn once before the first frame is captured. If the device then runs short of
// graphics memory and the browser withdraws its WebGL contexts, the page is built again with the
// structures at a lower resolution and the film starts; if that fails too, software GL is used.
//
// <stage.json> is written by the SCI video pipeline (timing.py). Structures are referenced by
// file path and read here. --web is a directory whose node_modules holds molstar and playwright;
// it defaults to the checkout's ui/web and falls back to AGSCI_VIDEO_WEB or a managed copy.
import { readFile, readdir, writeFile, mkdir } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { existsSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { homedir, tmpdir } from 'node:os';
import { once } from 'node:events';

const argv = process.argv.slice(2);
const args = { _: [] };
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a.startsWith('--')) {
    args[a.slice(2)] = i + 1 < argv.length && !argv[i + 1].startsWith('--') ? argv[++i] : true;
  } else args._.push(a);
}
const number = (value, fallback) => (value === undefined || value === true ? fallback : Number(value));

const here = dirname(fileURLToPath(import.meta.url));
const configPath = args._[0];
const outputPath = args._[1];
if (!configPath) {
  console.error('usage: node stage.mjs <stage.json> <out.mp4> [options]');
  process.exit(2);
}

const t0 = Date.now();
const say = (...a) => console.log(`[stage +${((Date.now() - t0) / 1000).toFixed(1)}s]`, ...a);
const fail = message => {
  console.error('[stage] FAILED:', message);
  process.exit(1);
};

const webCandidates = [args.web, process.env.AGSCI_VIDEO_WEB,
  join(here, '..', '..', '..', '..', 'ui', 'web'),
  join(process.env.AGSCI_HOME || join(homedir(), '.sci'), 'cache', 'research-video', 'web')].filter(Boolean);
const webRoot = webCandidates.find(dir => existsSync(join(dir, 'node_modules', 'molstar', 'build', 'viewer', 'molstar.js'))
  && existsSync(join(dir, 'node_modules', 'playwright', 'package.json')));
if (!webRoot) fail('no directory with molstar and playwright in node_modules was found (ui/web, AGSCI_VIDEO_WEB, or the managed copy)');
const browsersPath = args.browsers || process.env.PLAYWRIGHT_BROWSERS_PATH
  || join(process.env.AGSCI_HOME || join(homedir(), '.sci'), 'cache', 'playwright');
if (!existsSync(browsersPath)) fail(`Playwright browser cache not found: ${browsersPath} (run prepare first)`);
process.env.PLAYWRIGHT_BROWSERS_PATH = browsersPath;
const require = createRequire(join(webRoot, 'package.json'));
const { chromium } = require('playwright');
const viewerAssets = dirname(require.resolve('molstar/build/viewer/molstar.js'));

const config = JSON.parse(await readFile(configPath, 'utf8'));
for (const structure of config.structures || []) {
  if (!structure.file) continue;                         // a scene pack may embed its data instead
  structure.data = await readFile(structure.file, 'utf8');
  delete structure.file;
}
config.profile = args.profile === 'cpu' || args.profile === 'gpu' ? args.profile : null;
const width = config.width || 1920, height = config.height || 1080;
const fps = number(args.fps, config.fps || 30);
const dense = args['4k'] === true || String(args.resolution || '').toLowerCase() === '4k';
const from = number(args.from, 0), to = number(args.to, config.duration);
const stills = args.stills ? String(args.stills).split(',').map(Number) : [];

const html = '<!doctype html><html><head><meta charset="utf-8"></head><body><div id="stage"></div></body></html>';
const errors = [];
const GPU = ['--use-gl=angle', '--use-angle=vulkan', '--enable-features=Vulkan', '--ignore-gpu-blocklist', '--enable-gpu'];
const SOFTWARE = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];

// The page lives at a private origin so that ES modules (three.js) can import by name; every
// request for it is answered from disk, so nothing ever leaves the machine.
const ORIGIN = 'http://sci.stage/';
const TYPES = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.wasm': 'application/wasm' };
const AREAS = area => ({ three: join(webRoot, 'node_modules', 'three'), assets: join(here, '..', 'assets'),
  mods: join(here, 'three'), scenes: join(here, 'scenes') })[area] || here;
async function serve(route) {
  const path = new URL(route.request().url()).pathname;
  try {
    if (path === '/') return route.fulfill({ status: 200, contentType: 'text/html', body: html });
    const [area, ...rest] = path.slice(1).split('/');
    const file = join(AREAS(area), ...rest);
    const body = await readFile(file);
    return route.fulfill({ status: 200, contentType: TYPES[file.slice(file.lastIndexOf('.'))] || 'application/octet-stream', body });
  } catch { return route.fulfill({ status: 404, body: '' }); }
}

async function open(flags) {
  const browser = await chromium.launch({ headless: true, args: flags });
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: dense ? 2 : 1 });
  page.setDefaultTimeout(120_000);
  page.on('pageerror', e => errors.push(String(e).slice(0, 300)));
  page._clip = { x: 0, y: 0, width, height, scale: dense ? 2 : 1 };   // a 4K film is the same stage at twice the pixels
  await page.route('**/*', route => (route.request().url().startsWith('file:') ? route.continue() : route.abort()));
  await page.route(/^http:\/\/sci\.stage\//, serve);            // registered last, so it answers first
  await page.goto(ORIGIN, { waitUntil: 'load' });
  // Which GL implementation answers: decided with a throwaway context, made before the stage can
  // see it (the stage watches every context for a loss, and this one is given up on purpose).
  const renderer = await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
    const ext = gl && gl.getExtension('WEBGL_debug_renderer_info');
    const name = gl ? String(ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER)) : '';
    const lose = gl && gl.getExtension('WEBGL_lose_context');
    if (lose) lose.loseContext();
    return name;
  });
  await page.addStyleTag({ path: join(viewerAssets, 'molstar.css') });
  await page.addScriptTag({ path: join(viewerAssets, 'molstar.js') });
  await page.addScriptTag({ path: join(here, 'stage.js') });
  await page.addStyleTag({ path: join(here, 'stage.css') });
  for (const name of (await readdir(join(here, 'scenes')).catch(() => [])).filter(name => name.endsWith('.js')).sort()) {
    await page.addScriptTag({ path: join(here, 'scenes', name) });
  }
  const modules = (await readdir(join(here, 'three')).catch(() => [])).filter(name => name.endsWith('.js')).sort();
  if (modules.length) {
    await page.addScriptTag({ type: 'importmap', content: JSON.stringify(
      { imports: { three: '/three/build/three.module.js', 'three/addons/': '/three/examples/jsm/' } }) });
    for (const name of modules) await page.addScriptTag({ type: 'module', url: `${ORIGIN}mods/${name}` });
  }
  const software = /swiftshader|llvmpipe|software|basic render/i.test(renderer);
  config.profile = config.profile || (software ? 'cpu' : 'gpu');
  // Structures are the expensive picture: without a GPU they render at a lower resolution and are
  // scaled up; software GL also drops the outline pass.
  config.structure_scale = number(args.scale, software ? 1 / 3 : config.profile === 'cpu' ? 0.5 : 1);
  config.outline = args.outline === true ? true : args.outline ? Boolean(args.outline) : !software;
  config.renderer = renderer.slice(0, 160);
  config.density = dense ? 2 : 1;
  const loaded = await page.evaluate(cfg => window.SciStage.init(cfg), config);
  return { browser, page, loaded };
}

// Opens the page and then draws every 3D layer once. A device with too little graphics memory for
// the film loses its contexts there; the page builds itself again one step lighter, and no frame
// of the film is drawn twice or at two different settings. One picture is taken and thrown away
// too, because capturing reserves memory of its own.
async function launch(flags, mode) {
  const opened = await open(flags);
  try {
    await opened.page.evaluate(() => window.SciStage.warm());
    const cdp = await opened.page.context().newCDPSession(opened.page);
    await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 50, clip: opened.page._clip }).catch(() => {});
    await cdp.detach();
    opened.warm = await opened.page.evaluate(() => window.SciStage.warm());
  } catch (error) {
    await opened.browser.close().catch(() => {});
    throw error;
  }
  if (opened.warm.rebuilt) errors.length = 0;                // a lost context reports itself as page errors
  opened.mode = mode;
  say(`loaded ${opened.loaded.structures} structure(s), ${opened.loaded.shots} shot(s), ${mode} rendering, profile ${config.profile}`);
  return opened;
}

async function startSoftware() {
  if (args.profile !== 'cpu') config.profile = null;         // the software renderer picks its own profile
  try {
    return await launch(SOFTWARE, 'software');
  } catch (error) {
    fail(String(error.message || error).split('\n').slice(0, 4).join(' | ').slice(0, 600));
  }
}

// Draws the stills and the film into the open page. `mark` is where the page errors of the frame
// being drawn begin: a rebuild throws them away, because they are the loss talking.
async function produce(current) {
  const { page } = current;
  const short = () => page.evaluate(() => window.SciStage.shortage());
  // A picture can fail while contexts are being lost. The loss then arrived between the seek and
  // the picture, and the frame is simply drawn again (the next seek builds the stage first).
  const picture = async (t, take) => {
    for (let attempt = 0; ; attempt++) {
      try { return await take(); } catch (error) {
        if (attempt >= 3 || !(await short())) throw error;
        await page.evaluate(x => window.SciStage.seek(x), t);
      }
    }
  };
  if (stills.length) {
    const dir = args['stills-dir'] || join(tmpdir(), 'sci-stage-stills');
    await mkdir(dir, { recursive: true });
    for (const t of stills) {
      await picture(t, async () => {
        if (await page.evaluate(x => window.SciStage.seek(x), t) === 'rebuilt') errors.length = mark;
        await page.screenshot({ path: join(dir, `t${t.toFixed(2).padStart(6, '0')}.png`), clip: page._clip, scale: 'device' });
      });
      mark = errors.length;
    }
    say(`saved ${stills.length} still(s) to ${dir}`);
  }
  if (args['no-video'] === true || !outputPath) return;
  const ffmpeg = args.ffmpeg;
  if (!ffmpeg || !existsSync(ffmpeg)) fail('--ffmpeg <path> is required to encode video');
  const audio = args.audio;
  if (audio && !existsSync(audio)) fail(`audio not found: ${audio}`);
  await mkdir(dirname(outputPath), { recursive: true });
  const frames = Math.max(1, Math.round((to - from) * fps));
  // Frames travel to the encoder as high-quality JPEGs through the DevTools protocol: far faster
  // than PNG screenshots, and invisible after H.264 encoding.
  const command = ['-hide_banner', '-loglevel', 'error', '-f', 'image2pipe', '-vcodec', 'mjpeg', '-framerate', String(fps), '-i', '-'];
  if (audio) command.push('-i', audio);
  command.push('-c:v', 'libx264', '-preset', 'medium', '-crf', String(number(args.crf, 17)), '-pix_fmt', 'yuv420p');
  if (audio) command.push('-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest');
  command.push('-movflags', '+faststart', '-y', outputPath);
  const encoder = spawn(ffmpeg, command, { stdio: ['pipe', 'ignore', 'pipe'] });
  let encoderError = '';
  encoder.stderr.on('data', chunk => { encoderError = (encoderError + chunk.toString()).slice(-2000); });
  const finished = once(encoder, 'close');
  const started = Date.now();
  const cdp = await page.context().newCDPSession(page);
  const capture = { format: 'jpeg', quality: 95, optimizeForSpeed: true, clip: page._clip };
  let lastImage = null, lastSignature = null, reused = 0;      // a held picture is captured once and encoded again
  // A picture waits a few frames before it reaches the encoder. When the stage is built again in
  // the meantime the frames since then are drawn a second time and their earlier pictures dropped.
  const REDO = 8;
  let pending = [], n = 0;
  const again = () => {
    errors.length = mark;
    pending = []; lastImage = null; lastSignature = null;
    n = Math.max(0, n - 1 - REDO);
  };
  try {
    while (n < frames) {
      const t = from + n / fps;
      if (await page.evaluate(x => window.SciStage.seek(x), t) === 'rebuilt') { again(); continue; }
      let image;
      try {
        const signature = await page.evaluate(() => new Promise(done =>                // let the compositor present
          requestAnimationFrame(() => requestAnimationFrame(() => done(window.SciStage.signature())))));
        if (!lastImage || signature !== lastSignature) {
          lastImage = Buffer.from((await cdp.send('Page.captureScreenshot', capture)).data, 'base64');
          lastSignature = signature;
        } else reused++;
        image = lastImage;
      } catch (error) {
        if (!(await short())) throw error;
        again(); continue;
      }
      pending.push(image);
      while (pending.length > REDO) {
        if (!encoder.stdin.write(pending.shift())) await once(encoder.stdin, 'drain');
      }
      mark = errors.length;
      n++;
      if (n % 60 === 0) say(`frame ${n}/${frames}, ${((Date.now() - started) / n).toFixed(0)} ms per frame`);
    }
    for (const image of pending) {
      if (!encoder.stdin.write(image)) await once(encoder.stdin, 'drain');
    }
  } catch (error) {
    // ffmpeg acts on a signal only once its input has ended, so the pipe goes first.
    encoder.stdin.destroy();
    encoder.kill('SIGKILL');
    throw error;
  }
  encoder.stdin.end();
  const [code] = await finished;
  if (code !== 0) fail(`encoder exited ${code}: ${encoderError.split('\n').filter(Boolean).slice(-3).join(' | ').slice(0, 400)}`);
  say(`wrote ${outputPath} (${frames} frames, ${((Date.now() - started) / frames).toFixed(0)} ms per frame, ${reused} held frames reused)`);
}

const unstable = error => /STAGE_UNSTABLE/.test(String(error && error.message || error));
const firstLine = error => String(error && error.message || error).split('\n')[0].slice(0, 200);

// Page errors are reported at the end.
let mark = errors.length;
let session;
let code = 0;
try {
  try {
    session = await launch(GPU, 'gpu');
  } catch (error) {
    if (args.profile === 'gpu') throw error;
    say(unstable(error) ? 'graphics memory ran short even at the lightest setting, falling back to software rendering:'
      : 'GPU start failed, falling back to software rendering:', firstLine(error));
    errors.length = 0;
    mark = 0;
    session = await startSoftware();
  }
  try {
    await produce(session);
  } catch (error) {
    // Memory ran out while the film was being drawn and the page could not be built again:
    // start over, in software.
    if (session.mode !== 'gpu' || !unstable(error) || args.profile === 'gpu') throw error;
    await session.browser.close().catch(() => {});
    say('graphics memory ran short while drawing and the stage could not be rebuilt, starting over in software rendering');
    errors.length = 0;
    mark = 0;
    session = await startSoftware();
    await produce(session);
  }
  const notes = await session.page.evaluate(() => window.SciStage.state.notes);
  const losses = notes.filter(note => note.startsWith('graphics memory ran short'));
  if (losses.length) say(`note: graphics memory ran short ${losses.length} time${losses.length === 1 ? '' : 's'}; ${losses[losses.length - 1].replace('graphics memory ran short; ', '')}`);
  for (const note of notes.filter(item => !item.startsWith('graphics memory ran short'))) say(`note: ${note}`);
  if (errors.length) {
    say(`${errors.length} page error(s); first: ${errors[0]}`);
    code = 3;
  }
  await session.browser.close();
} catch (error) {
  if (session) await session.browser.close().catch(() => {});
  fail(String(error.message || error).split('\n').slice(0, 4).join(' | ').slice(0, 700));
}
process.exitCode = code;
