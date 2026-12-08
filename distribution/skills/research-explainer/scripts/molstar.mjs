// Render an offline turntable using the Mol* viewer shipped with SCI's web dependencies.
import { readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';

const [webRoot, browserCache, structurePath, format, output, frameCount] = process.argv.slice(2);
process.env.PLAYWRIGHT_BROWSERS_PATH = browserCache;
const require = createRequire(join(webRoot, 'package.json'));
const { chromium } = require('playwright');
const viewerAssets = dirname(require.resolve('molstar/build/viewer/molstar.js'));
const count = Number(frameCount);
const browser = await chromium.launch({
  headless: true,
  args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});
try {
  const page = await browser.newPage({ viewport: { width: 600, height: 536 } });
  await page.route('**/*', route => route.abort());
  await page.setContent('<style>body{margin:0;background:#0c1425}#view{position:absolute;inset:0}</style><div id="view"></div>');
  await page.addStyleTag({ path: join(viewerAssets, 'molstar.css') });
  await page.addStyleTag({ content: '.msp-viewport-controls,.msp-viewport-top-left-controls,.msp-highlight-toast-wrapper{display:none!important}' });
  await page.addScriptTag({ path: join(viewerAssets, 'molstar.js') });
  await page.evaluate(async ({ data, format }) => {
    const viewer = await window.molstar.Viewer.create('view', {
      extensions: [], layoutIsExpanded: false, layoutShowControls: false,
      viewportShowControls: false, viewportShowExpand: false, viewportShowSelectionMode: false,
      viewportShowAnimation: false, viewportShowReset: false, viewportShowSettings: false,
      viewportShowScreenshotControls: false, viewportShowToggleFullscreen: false,
      viewportShowTrajectoryControls: false, volumeStreamingDisabled: true,
      viewportBackgroundColor: '#0c1425',
    });
    if (!viewer.plugin.canvas3d) throw new Error('Mol* could not initialize WebGL.');
    await viewer.loadStructureFromData(data, format, { dataLabel: 'Source coordinates' });
    const canvas = viewer.plugin.canvas3d;
    canvas.setProps({ camera: { helper: { axes: { name: 'off', params: {} } } } });
    canvas.commit(true);
    if (!canvas.boundingSphereVisible.radius) throw new Error('Mol* found no visible structure.');
    canvas.requestCameraReset({ durationMs: 0 });
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    window.structureShot = { canvas, base: canvas.camera.getSnapshot() };
  }, { data: await readFile(structurePath, 'utf8'), format });
  for (let index = 0; index < count; index++) {
    await page.evaluate(progress => {
      const { canvas, base } = window.structureShot;
      const angle = 2 * Math.PI * progress + 0.35;
      const [x, y, z] = base.position.map((n, i) => n - base.target[i]);
      const sin = Math.sin(angle), cos = Math.cos(angle);
      canvas.camera.setState({
        target: base.target,
        position: [base.target[0] + x*cos + z*sin, base.target[1] + y,
          base.target[2] - x*sin + z*cos],
      }, 0);
      return new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    }, index / count);
    const frame = join(output, `${String(index).padStart(4, '0')}.png`);
    await writeFile(frame, await page.locator('#view canvas').first().screenshot({ timeout: 15_000 }));
  }
} finally {
  await browser.close();
}
