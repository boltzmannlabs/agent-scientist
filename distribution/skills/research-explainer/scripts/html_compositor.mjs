// MIT-compatible headless HTML Canvas compositor for the research stage.
// It is intentionally deterministic: all timings come from beat_map.json.
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { join, dirname } from 'node:path';

const [webRoot, browserCache, storyboardPath, beatMapPath, outputDir, frameCount = '0'] = process.argv.slice(2);
process.env.PLAYWRIGHT_BROWSERS_PATH = browserCache;
const require = createRequire(join(webRoot, 'package.json'));
const { chromium } = require('playwright');
const story = JSON.parse(await readFile(storyboardPath, 'utf8'));
const beatMap = JSON.parse(await readFile(beatMapPath, 'utf8'));
const count = Number(frameCount) || Math.ceil((beatMap.duration_sec || 40) * 30);
await mkdir(outputDir, { recursive: true });
const browser = await chromium.launch({ headless: true, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  await page.setContent(`<canvas id="stage" width="1920" height="1080"></canvas>`);
  await page.evaluate(({ story, beatMap }) => {
    const canvas = document.getElementById('stage'); const ctx = canvas.getContext('2d');
    window.draw = (seconds) => {
      const gradient = ctx.createRadialGradient(960, 420, 120, 960, 540, 1200);
      gradient.addColorStop(0, '#111A2E'); gradient.addColorStop(1, '#080C16'); ctx.fillStyle = gradient; ctx.fillRect(0, 0, 1920, 1080);
      ctx.fillStyle = '#FE6BA6'; ctx.font = '24px sans-serif'; ctx.fillText('AGENT SCIENTIST · RESEARCH EXPLAINER', 72, 62);
      ctx.fillStyle = '#102A42'; ctx.roundRect(1500, 35, 320, 42, 21); ctx.fill(); ctx.fillStyle = '#9BD8FF'; ctx.font = '18px sans-serif'; ctx.fillText('COMPUTATIONAL PREDICTION', 1530, 62);
      const scene = (beatMap.scenes || []).find(s => seconds >= s.start_sec && seconds <= s.end_sec) || beatMap.scenes?.at(-1);
      const source = story.scenes?.find(s => (s.scene_id || '') === scene?.scene_id) || story.scenes?.[0] || {};
      ctx.fillStyle = '#F7FAFF'; ctx.font = 'bold 52px sans-serif'; ctx.fillText(source.on_screen_headline || source.title || 'Research result', 72, 180);
      const chart = source.visual?.chart;
      if (chart?.values?.length) {
        const max = Math.max(...chart.values, 1); chart.values.forEach((value, i) => {
          const y = 310 + i * 74; ctx.fillStyle = '#C8D8EE'; ctx.font = '22px sans-serif'; ctx.fillText(String(chart.labels?.[i] || ''), 150, y);
          ctx.fillStyle = '#38BDF8'; ctx.fillRect(450, y - 22, 650 * Math.min(1, value / max), 30); ctx.fillStyle = '#FFF'; ctx.fillText(String(value), 1130, y);
        });
      } else {
        ctx.fillStyle = '#C8D8EE'; ctx.font = '30px sans-serif'; ctx.fillText((source.visual?.component || 'Verified evidence').replaceAll('_', ' '), 110, 360);
      }
      ctx.fillStyle = '#AAB9D1'; ctx.font = '18px sans-serif'; ctx.fillText('Evidence-linked result · fixed coordinates where structures are shown', 72, 1012);
    };
  }, { story, beatMap });
  for (let i = 0; i < count; i++) {
    await page.evaluate(i => window.draw(i / 30), i);
    await page.screenshot({ path: join(outputDir, `${String(i).padStart(6, '0')}.png`) });
  }
} finally { await browser.close(); }
