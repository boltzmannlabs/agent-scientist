import {checkReportHeader, REPORT_FORMAT, REPORT_SCHEMA_VERSION} from './data-contract.mjs';
import {readRegularFile} from './file-input.mjs';
import {convertReport} from './data-migrations.mjs';
import {report as reportSchema} from './report-schema-bundle.mjs';
import fs from "node:fs/promises";
import { applicationDataRoot } from "./paths.mjs";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import {
  loadDocument,
  materializedDocument,
  hash,
  requireValue,
} from "./package.mjs";

export async function requestViewer(viewerUrl, route, body, query = {}) {
  const url = new URL(viewerUrl);
  requireValue(
    url.protocol === "http:" &&
      ["127.0.0.1", "localhost"].includes(url.hostname) &&
      !url.username &&
      !url.password,
    "Viewer URL must be local HTTP",
  );
  requireValue(
    /^\/[a-f0-9]+\/$/.test(url.pathname) && !url.search && !url.hash,
    "Use the complete viewer URL returned by open_report",
  );
  url.pathname += "api/" + route;
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined) continue;
    for (const entry of Array.isArray(value) ? value : [value]) url.searchParams.append(key, String(entry));
  }
  const response = await fetch(url, {
    method: body === undefined ? "GET" : "POST",
    redirect: "error",
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(60000),
  });
  const result = await response.json();
  if (!response.ok) {
    throw Object.assign(new Error(result.error || response.statusText), {
      code: result.code, path: result.path, recovery: result.recovery,
      setup_command: result.setup_command, log_path: result.log_path,
    });
  }
  return result;
}
// Only the authoring/import boundary supplies absent headers. Library reads,
// migration, export and garbage collection keep using the strict saved contract.
function parseReportInput(input, {convertSaved = false} = {}) {
  if (input && typeof input === 'object' && !Array.isArray(input)) {
    if (!Object.hasOwn(input, 'format') && !Object.hasOwn(input, 'schema_version'))
      input = {...input, format: REPORT_FORMAT, schema_version: REPORT_SCHEMA_VERSION};
    try {
      checkReportHeader(input);
    } catch (error) {
      if (!convertSaved || error.code !== 'report_upgrade_required') throw error;
      // Convert a copy of a supported older package. Never rewrite its files or
      // relax current authoring and saved-library validation.
      input = convertReport(input);
    }
  }
  return reportSchema.parse(input);
}

export async function readReportSource({ package_path, report, base_dir }) {
  requireValue(
    Boolean(package_path) !== Boolean(report),
    "Supply exactly one of package_path or report",
  );
  if (package_path) {
    requireValue(base_dir === undefined, "base_dir applies only to inline reports");
    requireValue(
      path.isAbsolute(package_path),
      "package_path must be absolute",
    );
    const filename = await fs.realpath(package_path);
    const input = JSON.parse(await readRegularFile(filename,{field:'Report JSON',encoding:'utf8'}));
    const doc = parseReportInput(input, {convertSaved:true});
    return {doc,base:path.dirname(filename),filename,packageRoot:path.dirname(filename)};
  }
  requireValue(
    !base_dir || path.isAbsolute(base_dir),
    "base_dir must be absolute",
  );
  const base = base_dir ? await fs.realpath(base_dir) : process.cwd();
  return {doc:parseReportInput(report),base};
}
export async function readReportInput(input,options={}) {
  const {doc,...location}=await readReportSource(input);
  return loadDocument(doc,{...options,...location});
}
function defaultState(key) {
  const home = process.env.SPECDECK_STATE_HOME || path.join(applicationDataRoot(), "reports");
  return path.join(home, hash(key).slice(0, 24));
}
export async function openReport(input) {
  const requested = await readReportInput(input);
  const stateDir =
    input.state_dir ?? defaultState(requested.filename || requested.doc.id);
  requireValue(path.isAbsolute(stateDir), "state_dir must be absolute");
  await fs.mkdir(stateDir, { recursive: true, mode: 0o700 });
  async function active() {
    let info, session;
    try {
      info = JSON.parse(
        await fs.readFile(path.join(stateDir, "server.json"), "utf8"),
      );
      session = await requestViewer(info.url, "inspect");
    } catch {
      return null;
    }
    requireValue(
      session.id === requested.doc.id,
      "State directory belongs to a different report",
    );
    return { ...info, revision: session.revision, reused: true };
  }
  const live = await active();
  if (live) return live;
  // Private launch input is self-contained. The accepted current.json wins on reopen.
  const seed = path.join(stateDir, "launch-" + crypto.randomUUID() + ".json");
  await fs.writeFile(seed, JSON.stringify(materializedDocument(requested)), {
    flag: "wx",
    mode: 0o600,
  });
  let log, child;
  try {
    log = await fs.open(path.join(stateDir, "server.log"), "a", 0o600);
    child = spawn(
      process.execPath,
      [
        fileURLToPath(new URL("./viewer-process.mjs", import.meta.url)),
        seed,
        stateDir,
        String(input.port ?? 0),
      ],
      {
        detached: true,
        windowsHide: true,
        stdio: ["ignore", log.fd, log.fd, "ipc"],
      },
    );
    const info = await new Promise((resolve, reject) => {
      const timer = setTimeout(
        () =>
          reject(
            Object.assign(new Error("Viewer startup timed out"), {
              code: "viewer_startup_timeout",
              log_path: path.join(stateDir, "server.log"),
            }),
          ),
        60000,
      );
      child.once("message", (value) => {
        clearTimeout(timer);
        if (value.error)
          reject(
            Object.assign(new Error("Viewer startup failed: " + value.error), {
              code: value.code,
              path: value.path,
              syscall: value.syscall,
              recovery: value.recovery,
              setup_command: value.setup_command,
            }),
          );
        else resolve(value);
      });
      child.once("error", (error) => {
        clearTimeout(timer);
        reject(error);
      });
      child.once("exit", (code) => {
        clearTimeout(timer);
        reject(
          Object.assign(new Error("Viewer exited " + code), {
            code: "viewer_exited",
            log_path: path.join(stateDir, "server.log"),
          }),
        );
      });
    });
    child.disconnect();
    child.unref();
    return { ...info, package: input.package_path ?? null, reused: false };
  } catch (error) {
    if (child?.connected) child.disconnect();
    if (child && child.exitCode === null) child.kill();
    child?.unref();
    // Another caller may have acquired the session lock during this launch.
    // A winning process may still be validating a large saved report. Allow it
    // the same startup window as our own child before reporting contention.
    const deadline = Date.now() + (error.code === "viewer_state_locked" ? 60000 : 0);
    do {
      const concurrent = await active();
      if (concurrent) return concurrent;
      if (Date.now() >= deadline) break;
      const locks = await Promise.all(["server.lock", "server.lock.guard"].map(async (name) => {
        try { await fs.access(path.join(stateDir, name)); return true; }
        catch (e) { if (e.code === "ENOENT") return false; throw e; }
      }));
      if (!locks.some(Boolean)) break;
      await new Promise((resolve) => setTimeout(resolve, 100));
    } while (true);
    throw error;
  } finally {
    await log?.close();
    await fs.rm(seed, { force: true });
  }
}
