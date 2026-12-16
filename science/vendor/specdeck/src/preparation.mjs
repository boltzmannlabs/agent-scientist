import {REPORT_FORMAT, REPORT_SCHEMA_VERSION} from './data-contract.mjs';
import fs from "node:fs/promises";
import path from "node:path";
import { randomUUID } from "node:crypto";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import {
  runtimeHome,
  scienceEnvironment,
} from "./science-runtime.mjs";
import { readyRuntime } from "./ready-runtime.mjs";
import { loadDocument } from "./package.mjs";

async function readNative(runtime, input) {
  const env = await scienceEnvironment(runtimeHome());
  return new Promise((resolve, reject) => {
    const child = spawn(
      runtime.python,
      ["-I", fileURLToPath(new URL("./readers/prepare.py", import.meta.url))],
      {
        env,
        windowsHide: true,
        stdio: ["pipe", "pipe", "pipe"],
      },
    );
    let stdout = "",
      stderr = "";
    const timer = setTimeout(() => child.kill(), 120000);
    child.stdin.on("error", () => {});
    child.stdout.on("data", (c) => {
      stdout += c;
    });
    child.stderr.on("data", (c) => {
      stderr = (stderr + c).slice(-4000);
    });
    child.once("error", (e) => {
      clearTimeout(timer);
      reject(e);
    });
    child.once("close", (code) => {
      clearTimeout(timer);
      if (code !== 0)
        return reject(new Error(stderr || "Reader stopped or timed out"));
      try {
        resolve(JSON.parse(stdout));
      } catch {
        reject(new Error("Invalid reader response: " + stderr));
      }
    });
    child.stdin.end(JSON.stringify(input));
  });
}

const formats = ["bruker-pdata", "spectralworks-swx", "spectralworks-swrx"];

export async function prepareSpectra(
  { sources, title = "Spectra", output_dir },
  { reader = readNative, runtime = readyRuntime } = {},
) {
  const parent =
    output_dir ?? path.join(path.dirname(runtimeHome()), "prepared");
  if (!path.isAbsolute(parent)) throw new Error("output_dir must be absolute");
  await fs.mkdir(parent, { recursive: true });
  const directory = await fs.realpath(
    await fs.mkdtemp(path.join(parent, "spectra-")),
  );
  const report = {
    format: REPORT_FORMAT, schema_version: REPORT_SCHEMA_VERSION,
    id: "prepared-" + randomUUID(),
    title,
    sources: [],
    datasets: [],
    views: [],
  };
  const results = [];
  let runtimePromise;
  try {
    for (const [index, source] of sources.entries()) {
      const outcome = { index, path: source.path, format: source.format };
      const item = path.join(directory, "source-" + (index + 1));
      try {
        if (!formats.includes(source.format)) {
          results.push({
            ...outcome,
            status: "unsupported",
            code: "unsupported_format",
            message:
              `Native formats: ${formats.join(", ")}. Prepare other formats externally and use open_report or write_datasets.`,
          });
          continue;
        }
        if (!path.isAbsolute(source.path))
          throw new Error("Source path must be absolute");
        let scientificRuntime;
        {
          try {
            runtimePromise ??= Promise.resolve().then(runtime);
            scientificRuntime = await runtimePromise;
          } catch (e) {
            results.push({
              ...outcome,
              status: "failed",
              code: "runtime_unavailable",
              message: e.message,
              ...(e.recovery ? { recovery: e.recovery } : {}),
              ...(e.setup_command ? { setup_command: e.setup_command } : {}),
            });
            continue;
          }
        }
        await fs.mkdir(item);
        const result = await reader(scientificRuntime, {
          path: source.path,
          format: source.format,
          output_dir: item,
        });
        if (!result.ok) {
          results.push({
            ...outcome,
            status: result.code.startsWith("unsupported")
              ? "unsupported"
              : "failed",
            code: result.code,
            message: result.message,
          });
          await fs.rm(item, { recursive: true, force: true });
          continue;
        }
        const d = result.decoded;
        const prefix = report.id + "-" + (index + 1);
        const origin = {
          id: prefix + "-source", details: {path: source.path,
          format: source.format, files: d.files},
        };
        const datasetIds = new Map(d.datasets.map((v) => [v.id, prefix + "-" + v.id]));
        const datasets = d.datasets.map((v) => ({
          ...v, id: datasetIds.get(v.id), source_ids: [origin.id],
          // Dataset identity must survive view relabelling, overlays and reordering.
          label: v.label ?? (d.datasets.length === 1 ? source.title : undefined) ??
            d.views.find(view => view.series?.some(series => series.dataset_id === v.id))?.title ?? v.id,
        }));
        const views = d.views.map((v) => ({
          ...v, id: prefix + "-view-" + v.id,
          title: source.title ? (d.views.length === 1 ? source.title : source.title + " · " + v.title) : v.title,
          series: v.series.map((s) => ({ ...s, dataset_id: datasetIds.get(s.dataset_id) })),
        }));
        // Validate the complete per-input fragment before accepting any of it.
        await loadDocument({ ...report, sources: [origin], datasets, views }, { base: directory });
        const diagnosticsPath = path.join(item, "diagnostics.json");
        await fs.writeFile(diagnosticsPath, JSON.stringify({
          source: origin, summary: d.summary, validation: d.validation,
          warnings: d.warnings, datasets: datasets.map(({ data, ...v }) => ({
            ...v, arrays: Object.fromEntries(Object.entries(data).map(([k, a]) => [k, { length: a.length, sha256: a.sha256 }])),
          })),
        }, null, 2), { flag: "wx", mode: 0o600 });
        report.sources.push(origin);
        report.datasets.push(...datasets);
        report.views.push(...views);
        results.push({
          ...outcome, status: "loaded",
          dataset_count: datasets.length, view_count: views.length,
          ...(datasets.length === 1 ? { dataset_id: datasets[0].id } : {}),
          ...(views.length === 1 ? { view_id: views[0].id, title: views[0].title } : {}),
          summary: d.summary, diagnostics_path: diagnosticsPath, warnings: d.warnings,
        });
      } catch (e) {
        await fs.rm(item, { recursive: true, force: true });
        results.push({
          ...outcome,
          status: "failed",
          code: "preparation_failed",
          message: e.message,
        });
      }
    }
    if (!report.datasets.length) {
      await fs.rm(directory, { recursive: true, force: true });
      return { status: "failed", package_path: null, results };
    }
    // Each fragment was validated before admission; namespaced IDs prevent
    // cross-input collisions. Do not decode the entire collection a second time.
    const packagePath = path.join(directory, "report.json");
    await fs.writeFile(packagePath, JSON.stringify(report), {
      flag: "wx",
      mode: 0o600,
    });
    return {
      status: results.every((r) => r.status === "loaded") ? "ready" : "partial",
      package_path: packagePath,
      results,
    };
  } catch (e) {
    await fs.rm(directory, { recursive: true, force: true });
    throw e;
  }
}
