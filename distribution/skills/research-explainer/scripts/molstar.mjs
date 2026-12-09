// Render an offline turntable using the Mol* viewer shipped with SCI's web dependencies.
import { readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';

const [webRoot, browserCache, structurePath, format, output, frameCount, preset = 'global_secondary_structure'] = process.argv.slice(2);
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
  await page.evaluate(async ({ data, format, preset }) => {
    const viewer = await window.molstar.Viewer.create('view', {
      extensions: preset === 'plddt_confidence_coloring' ? ['ma-quality-assessment'] : [], layoutIsExpanded: false, layoutShowControls: false,
      viewportShowControls: false, viewportShowExpand: false, viewportShowSelectionMode: false,
      viewportShowAnimation: false, viewportShowReset: false, viewportShowSettings: false,
      viewportShowScreenshotControls: false, viewportShowToggleFullscreen: false,
      viewportShowTrajectoryControls: false, volumeStreamingDisabled: true,
      viewportBackgroundColor: '#0c1425',
    });
    if (!viewer.plugin.canvas3d) throw new Error('Mol* could not initialize WebGL.');
    await viewer.loadStructureFromData(data, format, { dataLabel: 'Source coordinates' });
    const ref = viewer.plugin.managers.structure.hierarchy.current.structures[0];
    if (ref) {
      // Keep the scientific ribbon representation, while using Mol*'s
      // illustrative-style postprocessing for crisp dark-theme frames.
      await viewer.plugin.builders.structure.representation.applyPreset(
        ref.cell, 'preset-structure-representation-polymer-cartoon', {
          theme: { globalName: 'chain-id', globalColorParams: {
            asymId: 'auth', palette: { name: 'colors', params: { list: { kind: 'set', colors: [0x38BDF8, 0xFB923C] } } }
          } }
        });
    }
    if (preset === 'plddt_confidence_coloring' && ref) {
      await viewer.plugin.builders.structure.representation.applyPreset(
        ref.cell, 'preset-structure-representation-ma-quality-assessment-plddt');
    }
    const canvas = viewer.plugin.canvas3d;
    canvas.setProps({
      renderer: { backgroundColor: '#0B111E' },
      camera: { helper: { axes: { name: 'off', params: {} } } },
      postprocessing: {
        occlusion: { name: 'on', params: { samples: 32, radius: 5, bias: 0.8 } },
        outline: { name: 'on', params: { scale: 1, threshold: 0.33, color: 0x05080f, includeTransparent: true } },
        multiSample: { mode: 'on', sampleLevel: 4 },
      },
    });
    canvas.commit(true);
    if (!canvas.boundingSphereVisible.radius) throw new Error('Mol* found no visible structure.');
    canvas.requestCameraReset({ durationMs: 0 });
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    window.structureShot = { canvas, base: canvas.camera.getSnapshot() };
  }, { data: await readFile(structurePath, 'utf8'), format, preset });
  for (let index = 0; index < count; index++) {
    await page.evaluate(({ progress, preset }) => {
      const { canvas, base } = window.structureShot;
      const easeInOutCubic = t => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
      let phase, angle, zoom = 1;
      if (progress < 0.3) {
        phase = easeInOutCubic(progress / 0.3);
        angle = 0.35 + phase * 0.70;
      } else if (progress < 0.7) {
        phase = easeInOutCubic((progress - 0.3) / 0.4);
        angle = 1.05 + phase * 0.55;
        zoom = 1 + 0.25 * phase;
      } else {
        phase = easeInOutCubic((progress - 0.7) / 0.3);
        angle = 1.60 + phase * 0.10;
        zoom = 1.25;
      }
      if (preset === 'plddt_confidence_coloring') angle += 0.75;
      const [x, y, z] = base.position.map((n, i) => n - base.target[i]);
      const sin = Math.sin(angle), cos = Math.cos(angle);
      const focus = (preset === 'region_focus_zoom' ? 0.72 : 1) / zoom;
      canvas.camera.setState({
        target: base.target,
        position: [base.target[0] + (x*cos + z*sin) * focus, base.target[1] + y * focus,
          base.target[2] + (-x*sin + z*cos) * focus],
      }, 0);
      return new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    }, { progress: index / count, preset });
    const frame = join(output, `${String(index).padStart(4, '0')}.png`);
    await writeFile(frame, await page.locator('#view canvas').first().screenshot({ timeout: 15_000 }));
  }
} finally {
  await browser.close();
}
