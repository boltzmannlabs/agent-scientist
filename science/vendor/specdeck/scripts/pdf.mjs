#!/usr/bin/env node
// File-based PDF authoring stays outside the live MCP server.
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {ensureRuntime, runtimeHome, scienceEnvironment} from '../src/science-runtime.mjs';
const scripts = new URL('../skills/create-scientific-report/scripts/', import.meta.url);
const [command, ...args] = process.argv.slice(2);
try {
  const files = {build: 'build.py', figures: 'figures/figure.mjs', molecules: 'molecules/molecule.py'};
  if (!Object.hasOwn(files, command)) throw Error('Usage: pdf build REPORT.typ | figures FIGURES.json | figures views EXPORT | molecules EXPORT [IDs...]');
  let executable = process.execPath, env = process.env;
  if (command !== 'figures') {
    const home = runtimeHome();
    executable = (await ensureRuntime({home})).python;
    env = await scienceEnvironment(home);
  }
  const child = spawn(executable, [fileURLToPath(new URL(files[command], scripts)), ...args], {env, stdio: 'inherit', windowsHide: true});
  // A stuck compiler must not keep running after cancellation or indefinitely.
  let timedOut = false;
  const timer = setTimeout(() => {timedOut = true; child.kill('SIGKILL');}, 180_000);
  const interrupt = () => child.kill('SIGKILL');
  process.once('SIGINT', interrupt);
  process.once('SIGTERM', interrupt);
  try {
    process.exitCode = await new Promise((resolve, reject) => {
      child.once('error', reject);
      child.once('exit', (code, signal) => resolve(code ?? (signal ? 130 : 1)));
    });
    if (timedOut) {console.error('PDF command exceeded three minutes; reduce the figure batch or document size and retry.'); process.exitCode = 1;}
  } finally {
    clearTimeout(timer);
    process.removeListener('SIGINT', interrupt);
    process.removeListener('SIGTERM', interrupt);
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
