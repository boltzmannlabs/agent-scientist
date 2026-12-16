import http from 'node:http';
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import {createViewerLifecycle} from './viewer-lifecycle.mjs';
import {errorDetails} from './errors.mjs';

// Read-only HTTP transport over the same library methods as the native panel.
// No report import, materialization, session directory or filesystem URL routes.
export async function startBrowserViewer(library, lifecycleOptions = {}) {
  const files = new Map(await Promise.all([
    ['/', 'browser.html', 'text/html; charset=utf-8'],
    ['/browser.mjs', 'browser.mjs', 'text/javascript; charset=utf-8'],
  ].map(async ([route, file, type]) => [route, {type, bytes:await fs.readFile(new URL('../web/' + file, import.meta.url))}])));
  const prefix = '/' + crypto.randomBytes(24).toString('hex');
  let origin;
  const lifecycle = createViewerLifecycle({...lifecycleOptions, stop:() => {server.close(); server.closeIdleConnections();}});
  const server = http.createServer(async (req, res) => {
    res.once('finish', () => {if (lifecycle.stopping) setImmediate(() => server.closeIdleConnections());});
    res.setHeader('Referrer-Policy', 'no-referrer');
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Cache-Control', 'no-store');
    res.setHeader('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
    const json = (status, value) => {res.writeHead(status, {'Content-Type':'application/json'}); res.end(JSON.stringify(value));};
    let finish;
    try {
      if (req.headers.host !== new URL(origin).host ||
          req.headers.origin && req.headers.origin !== origin || req.headers['sec-fetch-site'] === 'cross-site')
        return json(403, {error:'Cross-origin requests are not allowed'});
      const url = new URL(req.url, origin);
      if (!url.pathname.startsWith(prefix + '/')) return json(404, {error:'Unknown session'});
      if (req.method !== 'GET') return json(405, {error:'The browser viewer is read-only'});
      if (lifecycle.stopping) return json(503, {error:'Viewer closed; request a new link.', code:'viewer_closing'});
      finish = lifecycle.begin();
      const route = url.pathname.slice(prefix.length), q = url.searchParams;
      if (route === '/api/presence') {
        if (!/^[a-f0-9-]{36}$/.test(q.get('client') ?? '')) return json(400, {error:'Invalid viewer client ID'});
        lifecycle.attach(q.get('client'), res); return;
      }
      const file = files.get(route);
      if (file) {res.writeHead(200, {'Content-Type':file.type}); res.end(file.bytes); return;}
      const allowed = {
        '/api/state':['known'], '/api/asset':['asset_id','revision'],
        '/api/table':['dataset_id','revision','offset'],
        '/api/array':['dataset_id','axis','revision','offset','count'],
      }[route];
      if (!allowed) return json(404, {error:'Unknown route'});
      if (![...q.keys()].every(key => ['report_id',...allowed].includes(key) && q.getAll(key).length === 1) ||
          !/^[a-f0-9]{24}$/.test(q.get('report_id') ?? '')) return json(400, {error:'Invalid viewer request'});
      const id = q.get('report_id');
      const integer = key => {
        if (!/^\d+$/.test(q.get(key) ?? '')) throw new Error('Invalid '+key);
        const value = Number(q.get(key));
        if (!Number.isSafeInteger(value)) throw new Error('Invalid '+key);
        return value;
      };
      if (route === '/api/state') return json(200, await library.state(id, q.get('known') ?? undefined));
      if (route === '/api/asset') return json(200, await library.asset(id, q.get('asset_id'), q.get('revision')));
      if (route === '/api/table') return json(200, await library.table(id, {
        dataset_id:q.get('dataset_id'), expected_revision:q.get('revision'), offset:integer('offset'), limit:100,
      }, {maxBytes:2097152}));
      const bytes = await library.array(id, q.get('dataset_id'), q.get('axis'), q.get('revision'), integer('offset'), integer('count'));
      res.writeHead(200, {'Content-Type':'application/octet-stream', 'Content-Length':bytes.length}); res.end(bytes);
    } catch (error) {
      if (!res.headersSent) json(400, errorDetails(error)); else res.destroy();
    } finally {finish?.();}
  });
  await new Promise((resolve, reject) => {server.once('error', reject); server.listen(0, '127.0.0.1', resolve);});
  origin = 'http://127.0.0.1:' + server.address().port;
  const closed = new Promise(resolve => server.once('close', () => {lifecycle.dispose(); resolve();}));
  lifecycle.start();
  return {url:origin + prefix + '/', close:() => lifecycle.shutdown(),
    releaseOwner:() => lifecycle.releaseOwner(), closed};
}
