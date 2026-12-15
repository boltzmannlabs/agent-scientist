import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { applicationDataRoot } from "./paths.mjs";
import { createHash, randomUUID } from "node:crypto";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const definitionRoot = fileURLToPath(new URL("../runtime/", import.meta.url));
const files = ["pyproject.toml", "uv.lock", ".python-version", "bootstrap.json", "check.py"];
const sha256 = (bytes) => createHash("sha256").update(bytes).digest("hex");

export function runtimeHome(env = process.env, platform = process.platform) {
  if (env.SPECDECK_SCIENCE_HOME) return path.resolve(env.SPECDECK_SCIENCE_HOME);
  return path.join(applicationDataRoot(env, platform), "science");
}

async function matplotlibCacheDirectory(home) {
  const preferred = path.join(home, "matplotlib");
  try {
    await fs.mkdir(preferred, { recursive: true });
    await fs.access(preferred, fs.constants.W_OK);
    return preferred;
  } catch (error) {
    if (!["EACCES", "EPERM", "EROFS", "ENOTDIR", "EEXIST"].includes(error.code)) throw error;
  }
  // Reuse disposable font metadata across sandboxed Python calls. Keep the
  // fallback private even on hosts where the OS temporary directory is shared.
  const directory = path.join(os.tmpdir(), "specdeck2-matplotlib-" + sha256(Buffer.from(path.resolve(home))).slice(0, 20));
  try { await fs.mkdir(directory, { mode: 0o700 }); }
  catch (error) { if (error.code !== "EEXIST") throw error; }
  const stat = await fs.lstat(directory);
  if (!stat.isDirectory() || (process.platform !== "win32" &&
      (stat.uid !== process.getuid() || (stat.mode & 0o077) !== 0)))
    throw new Error("Unsafe Matplotlib cache directory; set MPLCONFIGDIR to a private writable directory.");
  await fs.access(directory, fs.constants.W_OK);
  return directory;
}

export async function scienceEnvironment(home, original = process.env) {
  // Neither uv's ambient configuration nor a user's activated Python environment
  // may redirect installation or add packages to this isolated interpreter.
  const env = Object.fromEntries(Object.entries(original).filter(([key]) =>
    !/^(UV_|PYTHON|PIP_)/i.test(key) && !/^(VIRTUAL_ENV|CONDA_PREFIX)$/i.test(key),
  ));
  return {
    ...env,
    PYTHONNOUSERSITE: "1",
    PYTHONDONTWRITEBYTECODE: "1",
    PYTHONUTF8: "1",
    UV_PYTHON_INSTALL_DIR: path.join(home, "python"),
    UV_CACHE_DIR: path.join(home, "downloads"),
    MPLCONFIGDIR: original.MPLCONFIGDIR || await matplotlibCacheDirectory(home),
    MPL_IGNORE_SYSTEM_FONTS: original.MPL_IGNORE_SYSTEM_FONTS ?? "1",
  };
}

export function runProcess(executable, args, { env, cwd, capture = false, passthrough = false } = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(executable, args, {
      env, cwd, windowsHide: true,
      stdio: passthrough ? "inherit" : ["ignore", capture ? "pipe" : process.stderr, process.stderr],
    });
    let stdout = "";
    child.stdout?.on("data", (data) => { stdout += data; });
    const forward = (signal) => { if (!child.killed) child.kill(signal); };
    const onInterrupt = () => forward("SIGINT");
    const onTerminate = () => forward("SIGTERM");
    process.on("SIGINT", onInterrupt);
    process.on("SIGTERM", onTerminate);
    const cleanup = () => {
      process.off("SIGINT", onInterrupt);
      process.off("SIGTERM", onTerminate);
    };
    child.once("error", (error) => { cleanup(); reject(error); });
    child.once("close", (code, signal) => {
      cleanup();
      if (passthrough) resolve({ code: code ?? (signal === "SIGINT" ? 130 : 143) });
      else if (code === 0) resolve(stdout);
      else reject(new Error(`${path.basename(executable)} failed (${signal || code}). See diagnostics above.`));
    });
  });
}

export function verifyArchive(bytes, expected) {
  if (sha256(bytes) !== expected) throw new Error("uv download checksum mismatch; nothing was executed.");
}

export async function runtimeDefinition(root = definitionRoot, platform = process.platform, arch = process.arch) {
  const buffers = await Promise.all(files.map((name) => fs.readFile(path.join(root, name))));
  const config = JSON.parse(buffers[3]);
  const target = config.targets[`${platform}-${arch}`];
  if (!target) throw new Error(`Science runtime is not packaged for ${platform}-${arch}. The Node viewer remains available.`);
  if (platform === "linux") {
    const glibc = process.report.getReport().header.glibcVersionRuntime;
    if (!glibc || Number(glibc.split(".")[0]) < 2 || (glibc.startsWith("2.") && Number(glibc.split(".")[1]) < 28))
      throw new Error("The science runtime requires Linux with glibc 2.28 or newer.");
  }
  // Include the bootstrap implementation: a provisioning change gets a new slot.
  const implementation = await fs.readFile(fileURLToPath(import.meta.url));
  const fingerprint = sha256(Buffer.concat([Buffer.from(`${platform}-${arch}\0`), ...buffers, implementation]));
  return { fingerprint, config, target, buffers, platform };
}

function pythonPath(directory, platform) {
  return path.join(directory, "environment", platform === "win32" ? "Scripts/python.exe" : "bin/python");
}

async function readActive(slot, definition) {
  let record;
  try { record = JSON.parse(await fs.readFile(path.join(slot, "active.json"), "utf8")); }
  catch (error) { if (error.code === "ENOENT") return null; throw error; }
  if (!/^env-[a-zA-Z0-9]+$/.test(record.directory) || record.fingerprint !== definition.fingerprint)
    throw new Error("Invalid runtime activation record. Run runtime repair.");
  const directory = path.join(slot, record.directory);
  const python = pythonPath(directory, definition.platform);
  await fs.access(python);
  return { directory, python, fingerprint: definition.fingerprint };
}

export async function checkRuntime(runtime, home, full = true) {
  const result = await runProcess(runtime.python, [
    "-I", path.join(runtime.directory, "definition", "check.py"), ...(full ? [] : ["--versions"]),
  ], { env: await scienceEnvironment(home), cwd: runtime.directory, capture: true });
  return JSON.parse(result);
}

async function installRuntime(runtime, definition, home) {
  const { directory, python } = runtime;
  const project = path.join(directory, "definition");
  await fs.mkdir(project);
  await Promise.all(files.map((name, i) => fs.writeFile(path.join(project, name), definition.buffers[i])));
  const { target, config } = definition;
  console.error("SpecDeck: preparing the isolated scientific runtime (first use may take a few minutes)…");
  const url = `https://github.com/astral-sh/uv/releases/download/${config.uvVersion}/${target.archive}`;
  const response = await fetch(url, { signal: AbortSignal.timeout(180000) });
  if (!response.ok) throw new Error(`uv download failed: HTTP ${response.status}`);
  const archive = Buffer.from(await response.arrayBuffer());
  verifyArchive(archive, target.sha256);
  const archivePath = path.join(directory, target.archive);
  await fs.writeFile(archivePath, archive);
  const env = await scienceEnvironment(home);
  // tar.exe on supported Windows systems also extracts ZIP archives. No shell,
  // profile changes, system installer, or unverified remote script is involved.
  await runProcess("tar", ["-xf", archivePath, "-C", directory], { env });
  await fs.unlink(archivePath);
  const uv = path.join(directory, target.executable);
  const version = await runProcess(uv, ["--version"], { env, capture: true });
  if (!version.startsWith(`uv ${config.uvVersion} `) && version.trim() !== `uv ${config.uvVersion}`)
    throw new Error("Downloaded uv does not match the pinned version.");
  console.error("SpecDeck: downloading and installing scientific dependencies…");
  await runProcess(uv, [
    "sync", "--directory", project, "--locked", "--no-config", "--no-install-project",
    "--no-editable", "--no-build", "--link-mode", "copy", "--managed-python",
  ], { env: { ...env, UV_PROJECT_ENVIRONMENT: path.dirname(path.dirname(python)) } });
}

export async function ensureRuntime({
  home = runtimeHome(), root = definitionRoot, repair = false,
  offline = process.env.SPECDECK_SCIENCE_OFFLINE === "1",
  build = installRuntime, check = checkRuntime,
} = {}) {
  const definition = await runtimeDefinition(root);
  const slot = path.join(home, "environments", definition.fingerprint);
  if (!repair) {
    const active = await readActive(slot, definition);
    if (active) {
      try { await check(active, home, false); }
      catch (error) { throw new Error(`Installed scientific runtime failed verification. Run runtime repair. ${error.message}`); }
      return { ...active, reused: true };
    }
  }
  if (offline) throw new Error("Scientific runtime is not ready, or repair was requested, in offline mode. Run runtime setup with network access first.");
  await fs.mkdir(slot, { recursive: true });
  // Each candidate is built at its permanent path: moving a virtualenv breaks
  // absolute interpreter paths. Concurrent setups can safely prepare candidates;
  // only fully verified candidates are published, using atomic pointer replacement.
  const directory = await fs.mkdtemp(path.join(slot, "env-"));
  const runtime = { directory, python: pythonPath(directory, definition.platform), fingerprint: definition.fingerprint };
  const pending = path.join(slot, `active-${randomUUID()}.json`);
  try {
    await build(runtime, definition, home);
    await check(runtime, home, true);
    await fs.writeFile(pending, JSON.stringify({ directory: path.basename(directory), fingerprint: definition.fingerprint }));
    await fs.rename(pending, path.join(slot, "active.json"));
    return { ...runtime, reused: false };
  } catch (error) {
    await fs.rm(pending, { force: true });
    await fs.rm(directory, { recursive: true, force: true });
    throw error;
  }
}

export async function scienceCommand(command, args) {
  const home = runtimeHome();
  if (command === "python") {
    const runtime = await ensureRuntime({ home });
    const argv = args[0] === "--" ? args.slice(1) : args;
    const result = await runProcess(runtime.python, argv, { env: await scienceEnvironment(home), passthrough: true });
    process.exitCode = result.code;
    return;
  }
  if (args.length !== 1 || !["setup", "doctor", "repair"].includes(args[0]))
    throw new Error("Usage: runtime setup | doctor | repair; or python [--] PYTHON_ARGUMENTS");
  let runtime;
  if (args[0] === "doctor") {
    const definition = await runtimeDefinition();
    runtime = await readActive(path.join(home, "environments", definition.fingerprint), definition);
    if (!runtime) throw new Error("Scientific runtime is not installed. Run runtime setup (or the python command).");
  } else runtime = await ensureRuntime({ home, repair: args[0] === "repair" });
  const checks = await checkRuntime(runtime, home);
  console.error("SpecDeck: runtime ready.");
  console.log(JSON.stringify({ status: "ready", home, ...runtime, ...checks }, null, 2));
}
