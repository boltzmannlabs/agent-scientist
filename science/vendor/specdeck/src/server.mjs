import {initializeReportDates} from './report-dates.mjs';
import {inspectTable} from './table-data.mjs';
import { createViewerLifecycle } from "./viewer-lifecycle.mjs";
import { errorDetails } from "./errors.mjs";
import { acquireSessionLock } from "./session-lock.mjs";
import http from "node:http";
import fs from "node:fs/promises";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
import {
  loadPackage,
  loadDocument,
  materializedDocument,
  summary,
  requireValue,
} from "./package.mjs";

import { inspectPage } from "./report-operations.mjs";

const web = fileURLToPath(new URL("../web/", import.meta.url));
export { atomic, readJSON } from './report-state.mjs';
import { atomic, readJSON, acceptReport } from './report-state.mjs';
export async function startServer({ packagePath, stateDir, port = 0, lifecycleOptions = {} }) {
  // A plugin update may remove the running version's cache directory.
  // Keep the small frontend bundle with this server's code for its lifetime.
  const assets = new Map(
    await Promise.all(
      Object.entries({
        "/": "index.html",
        "/app.mjs": "app.mjs",
        "/error-notice.mjs": "error-notice.mjs",
        "/image-view.mjs": "image-view.mjs",
        "/plot-style.mjs": "plot-style.mjs",
        "/series-display.mjs": "series-display.mjs",
        "/spectral-selection.mjs": "spectral-selection.mjs",
        "/view-links.mjs": "view-links.mjs",
        "/view-ranges.mjs": "view-ranges.mjs",
        "/observation-display.mjs": "observation-display.mjs",
        "/view-groups.mjs": "view-groups.mjs",
        "/view-group-model.mjs": "view-group-model.mjs",
        "/transport.mjs": "transport.mjs",
        "/chat-selection.mjs": "chat-selection.mjs",
        "/selection-evidence.mjs": "selection-evidence.mjs",
        "/table-model.mjs":"table-model.mjs", "/table-view.mjs":"table-view.mjs",
        "/viewer-session.mjs": "viewer-session.mjs",
        "/geometry.mjs": "geometry.mjs",
        "/data-loader.mjs": "data-loader.mjs",
        "/integration.mjs": "integration.mjs",
        "/molecules.mjs": "molecules.mjs",
        "/molecule-notes.mjs": "molecule-notes.mjs",
        "/molecule-drawing.mjs": "molecule-drawing.mjs",
        "/scheme-model.mjs": "scheme-model.mjs",
        "/scheme-geometry.mjs": "scheme-geometry.mjs",
        "/scheme-contract.mjs": "scheme-contract.mjs",
        "/scheme-measure.mjs": "scheme-measure.mjs",
        "/scheme-placement.mjs": "scheme-placement.mjs",
        "/scheme-labels.mjs": "scheme-labels.mjs",
        "/scheme-routing.mjs": "scheme-routing.mjs",
        "/scheme-diagnostics.mjs": "scheme-diagnostics.mjs",
        "/scheme-layout.mjs": "scheme-layout.mjs",
        "/scheme-svg.mjs": "scheme-svg.mjs",
        "/scheme-view.mjs": "scheme-view.mjs",
        "/conformer.mjs": "conformer.mjs",
        "/molecule-highlight.mjs": "molecule-highlight.mjs",
        "/molecule-stage.mjs": "molecule-stage.mjs",
        "/paged-panel.mjs": "paged-panel.mjs",
        "/molecules.css": "molecules.css",
        "/styles.css": "styles.css",
        "/theme.css": "theme.css",
        "/theme.mjs": "theme.mjs",
        "/viewer.css": "viewer.css",
      }).map(async ([route, filename]) => [
        route,
        {
          content: await fs.readFile(path.join(web, filename)),
          type: filename.endsWith(".html")
            ? "text/html; charset=utf-8"
            : filename.endsWith(".css")
              ? "text/css; charset=utf-8"
              : "text/javascript; charset=utf-8",
        },
      ]),
    ),
  );
  await fs.mkdir(stateDir, { recursive: true, mode: 0o700 });
  const releaseLock = await acquireSessionLock(stateDir);
  let pkg;
  try {
    const saved = await readJSON(path.join(stateDir, "current.json"), null);
    if (saved) {
      const requested = JSON.parse(await fs.readFile(packagePath, "utf8"));
      requireValue(
        requested.id === saved.id,
        "State directory belongs to a different report; choose another --state directory",
      );
    }
    pkg = await loadPackage(
      saved ? path.join(stateDir, "current.json") : packagePath,
    );
  } catch (e) {
    await releaseLock();
    throw e;
  }
  const token = crypto.randomBytes(24).toString("hex"),
    prefix = `/${token}`;
  let queue = Promise.resolve();
  const serial = (fn) => {
    const next = queue.then(fn);
    queue = next.catch(() => {});
    return next;
  };
  let origin;
  async function body(req) {
    let bytes = 0,
      parts = [];
    for await (const part of req) {
      bytes += part.length;
      requireValue(bytes < 256 * 1024 * 1024, "Request exceeds 256 MB");
      parts.push(part);
    }
    return JSON.parse(Buffer.concat(parts).toString() || "{}");
  }
  const lifecycle = createViewerLifecycle({ ...lifecycleOptions, stop: () => server.close() });
  const server = http.createServer(async (req, res) => {
    res.setHeader("Referrer-Policy", "no-referrer");
    res.once("finish", () => {
      // A presence stream can finish just after server.close() scans idle sockets.
      if (lifecycle.stopping) setImmediate(() => server.closeIdleConnections());
    });
    const json = (code, v) => {
      res.writeHead(code, {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      });
      res.end(JSON.stringify(v));
    };
    let finish;
    try {
      requireValue(req.headers.host === new URL(origin).host, "Invalid host");
      requireValue(
        !req.headers.origin || req.headers.origin === origin,
        "Cross-origin requests are not allowed",
      );
      const url = new URL(req.url, origin);
      if (!url.pathname.startsWith(prefix + "/"))
        return json(404, { error: "Unknown session" });
      const route = url.pathname.slice(prefix.length);
      if (lifecycle.stopping) return json(503, { error: "Viewer is closing; reopen the saved report", code: "viewer_closing" });
      finish = lifecycle.begin();
      if (req.method === "GET" && route === "/api/presence") {
        const client = url.searchParams.get("client");
        requireValue(/^[a-f0-9-]{36}$/.test(client ?? ""), "Invalid viewer client ID");
        lifecycle.attach(client, res);
        return;
      }
      if (req.method === "GET" && route === "/api/session")
        return json(200, summary(pkg));
      if (req.method === "GET" && route === "/api/inspect") {
        const query = url.searchParams;
        requireValue([...query.keys()].every((key) =>
          ["section", "ids", "offset", "limit", "expected_revision"].includes(key)), "Unknown inspection option");
        return json(200, inspectPage(pkg, {
          section: query.get("section") ?? undefined,
          ids: query.has("ids") ? query.getAll("ids") : undefined,
          offset: query.has("offset") ? Number(query.get("offset")) : undefined,
          limit: query.has("limit") ? Number(query.get("limit")) : undefined,
          expected_revision: query.get("expected_revision") ?? undefined,
        }));
      }
      if (req.method === "GET" && route.startsWith("/api/molecules/")) {
        const molecule = pkg.molecules.get(decodeURIComponent(route.slice(15)));
        requireValue(molecule, "Unknown molecule");
        const { svg, width, height, ...record } = molecule;
        return json(200, { revision: pkg.revision, molecule: record });
      }
      if(req.method==='GET' && route.startsWith('/api/tables/')) return json(200,inspectTable(pkg,{dataset_id:decodeURIComponent(route.slice(12)),expected_revision:url.searchParams.get('revision'),offset:Number(url.searchParams.get('offset')??0),limit:100},{maxBytes:2097152}));
      if (req.method === "GET" && route.startsWith("/api/arrays/")) {
        const requestedRevision = url.searchParams.get("revision");
        requireValue(
          !requestedRevision || requestedRevision === pkg.revision,
          "Report changed while loading data; refresh the view",
        );
        const [id, key] = route.slice(12).split("/").map(decodeURIComponent);
        const values = pkg.datasets.get(id)?.data[key];
        requireValue(values, "Unknown dataset array");
        const bytes = Buffer.allocUnsafe(values.length * 8);
        for (let i = 0; i < values.length; i++)
          bytes.writeDoubleLE(values[i] === null ? NaN : values[i], i * 8);
        res.writeHead(200, {
          "Content-Type": "application/octet-stream",
          "Content-Length": bytes.length,
          "Cache-Control": "no-store",
        });
        res.end(bytes);
        return;
      }
      if (req.method === "GET" && route.startsWith("/api/datasets/")) {
        const d = pkg.datasets.get(decodeURIComponent(route.slice(14)));
        if (!d) return json(404, { error: "Unknown dataset" });
        return json(200, d);
      }
      if (
        req.method === "POST" &&
        ["/api/publish", "/api/edit"].includes(route)
      ) {
        const b = await body(req);
        return await serial(async () => {
          const {document, accepted, receipt} = await acceptReport(pkg, b, stateDir, route === '/api/edit');
          if(accepted!==pkg)await atomic(path.join(stateDir, 'current.json'), document);
          pkg = accepted;
          json(200, receipt);
        });
      }
      if (req.method === "POST" && route === "/api/stop") {
        json(200, { ok: true });
        lifecycle.shutdown();
        return;
      }
      if (req.method === "GET") {
        const asset = assets.get(route);
        if (asset) {
          res.writeHead(200, {
            "Content-Type": asset.type,
            "Cache-Control": "no-cache",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy":
              "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; script-src 'self'; connect-src 'self'; frame-ancestors 'none'",
          });
          res.end(asset.content);
          return;
        }
      }
      json(404, { error: "Unknown route" });
    } catch (e) {
      if (!res.headersSent) json(400, errorDetails(e));
      else res.end();
    } finally {
      finish?.();
    }
  });
  try {
    await new Promise((resolve, reject) => {
      server.once("error", reject);
      server.listen(port, "127.0.0.1", resolve);
    });
  } catch (e) {
    await releaseLock();
    throw e;
  }
  origin = `http://127.0.0.1:${server.address().port}`;
  const info = {
    url: origin + prefix + "/",
    pid: process.pid,
    state_dir: stateDir,
    package: path.join(stateDir, "current.json"),
    revision: pkg.revision,
  };
  const closed = new Promise((resolve, reject) => {
    server.once("close", () => {
      lifecycle.dispose();
      releaseLock().then(resolve, reject);
    });
  });
  // Callers may await closed to know that the session lock has been released.
  void closed.catch(console.error);
  let createdSnapshot = false;
  try {
    if (!(await readJSON(path.join(stateDir, "current.json"), null))) {
      const snapshot = initializeReportDates(materializedDocument(pkg));
      pkg = await loadDocument(snapshot, { base: stateDir });
      info.revision = pkg.revision;
      await atomic(path.join(stateDir, "current.json"), snapshot);
      createdSnapshot = true;
    }
    await atomic(path.join(stateDir, "server.json"), info);
  } catch (error) {
    if (createdSnapshot)
      await fs.rm(path.join(stateDir, "current.json"), { force: true });
    server.closeAllConnections();
    server.close();
    await closed;
    throw error;
  }
  lifecycle.start();
  return { server, info, closed, shutdown: () => lifecycle.shutdown() };
}
