// Stage renderer: captures the deterministic stage page frame by frame into an MP4.
//
// usage:
//   node stage.mjs <stage.json> <out.mp4> [--ffmpeg <path>] [--web <dir>] [--browsers <dir>]
//                   [--audio <wav>] [--fps 30] [--from <s>] [--to <s>] [--crf 17]
//                   [--stills <t1,t2,...>] [--stills-dir <dir>] [--no-video]
//
// <stage.json> is written by the SCI video pipeline (timing.py). Structures are referenced by
// file path and read here. --web is a directory whose node_modules holds molstar and playwright;
// it defaults to the checkout's ui/web and falls back to AGSCI_VIDEO_WEB or a managed copy.
import { readFile, writeFile, mkdir } from 'node:fs/promises';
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
  structure.data = await readFile(structure.file, 'utf8');
  delete structure.file;
}
const width = config.width || 1920, height = config.height || 1080;
const fps = number(args.fps, config.fps || 30);
const from = number(args.from, 0), to = number(args.to, config.duration);
const stills = args.stills ? String(args.stills).split(',').map(Number) : [];

const html = '<!doctype html><html><head><meta charset="utf-8"></head><body><div id="stage"></div></body></html>';
const errors = [];
const GPU = ['--use-gl=angle', '--use-angle=vulkan', '--enable-features=Vulkan', '--ignore-gpu-blocklist', '--enable-gpu'];
const SOFTWARE = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];

async function open(flags) {
  const browser = await chromium.launch({ headless: true, args: flags });
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  page.setDefaultTimeout(120_000);
  page.on('pageerror', e => errors.push(String(e).slice(0, 300)));
  await page.route('**/*', route => (route.request().url().startsWith('file:') ? route.continue() : route.abort()));
  await page.setContent(html, { waitUntil: 'load' });
  await page.addStyleTag({ path: join(viewerAssets, 'molstar.css') });
  await page.addScriptTag({ path: join(viewerAssets, 'molstar.js') });
  await page.addScriptTag({ path: join(here, 'stage.js') });
  await page.addStyleTag({ path: join(here, 'stage.css') });
  const loaded = await page.evaluate(cfg => window.SciStage.init(cfg), config);
  return { browser, page, loaded };
}

let session;
try {
  session = await open(GPU);
  session.mode = 'gpu';
} catch (error) {
  say('GPU start failed, falling back to software rendering:', String(error.message || error).split('\n')[0].slice(0, 200));
  errors.length = 0;
  try {
    session = await open(SOFTWARE);
    session.mode = 'software';
  } catch (error2) {
    fail(String(error2.message || error2).split('\n').slice(0, 4).join(' | ').slice(0, 600));
  }
}
const { browser, page } = session;
say(`loaded ${session.loaded.structures} structure(s), ${session.loaded.shots} shot(s), ${session.mode} rendering`);

try {
  if (stills.length) {
    const dir = args['stills-dir'] || join(tmpdir(), 'sci-stage-stills');
    await mkdir(dir, { recursive: true });
    for (const t of stills) {
      await page.evaluate(x => window.SciStage.seek(x), t);
      await page.screenshot({ path: join(dir, `t${t.toFixed(2).padStart(6, '0')}.png`), clip: { x: 0, y: 0, width, height } });
    }
    say(`saved ${stills.length} still(s) to ${dir}`);
  }
  if (args['no-video'] !== true && outputPath) {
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
    const done = once(encoder, 'close');
    const started = Date.now();
    const session = await page.context().newCDPSession(page);
    const capture = { format: 'jpeg', quality: 95, optimizeForSpeed: true, clip: { x: 0, y: 0, width, height, scale: 1 } };
    for (let n = 0; n < frames; n++) {
      const t = from + n / fps;
      await page.evaluate(x => window.SciStage.seek(x), t);
      const image = Buffer.from((await session.send('Page.captureScreenshot', capture)).data, 'base64');
      if (!encoder.stdin.write(image)) await once(encoder.stdin, 'drain');
      if (n % 60 === 59) say(`frame ${n + 1}/${frames}, ${((Date.now() - started) / (n + 1)).toFixed(0)} ms per frame`);
    }
    encoder.stdin.end();
    const [code] = await done;
    if (code !== 0) fail(`encoder exited ${code}: ${encoderError.split('\n').filter(Boolean).slice(-3).join(' | ').slice(0, 400)}`);
    say(`wrote ${outputPath} (${frames} frames, ${((Date.now() - started) / frames).toFixed(0)} ms per frame)`);
  }
  if (errors.length) {
    say(`${errors.length} page error(s); first: ${errors[0]}`);
    process.exitCode = 3;
  }
} catch (error) {
  fail(String(error.stack || error).split('\n').slice(0, 5).join(' | ').slice(0, 700));
} finally {
  await browser.close();
}
