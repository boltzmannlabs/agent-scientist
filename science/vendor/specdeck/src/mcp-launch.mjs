// Keep the complete running implementation independent of removable plugin caches.
import fs from "node:fs/promises";
import { applicationDataRoot } from "./paths.mjs";
import path from "node:path";
import { createHash } from "node:crypto";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const base = process.env.SPECDECK_MCP_HOME ||
  path.join(process.env.PLUGIN_DATA || applicationDataRoot(), "mcp-runtimes");
const files = [];
async function collect(relative) {
  const absolute = path.join(root, relative),
    stat = await fs.lstat(absolute);
  if (stat.isSymbolicLink())
    throw new Error("Plugin runtime must not contain symlinks: " + relative);
  if (stat.isDirectory()) {
    for (const name of (await fs.readdir(absolute)).sort()) {
      if (name === "__pycache__" || name.endsWith(".pyc")) continue;
      await collect(path.join(relative, name));
    }
  } else if (stat.isFile()) files.push([relative, await fs.readFile(absolute)]);
}
for (const entry of [
  "LICENSE",
  "src",
  "web",
  "runtime",
  "assets",
  "skills",
  "scripts",
  "hosts",
])
  await collect(entry);
const hash = createHash("sha256");
for (const [name, bytes] of files)
  hash.update(JSON.stringify([name, bytes.length])).update(bytes);
const destination = path.join(base, hash.digest("hex"));
await fs.mkdir(base, { recursive: true });
try {
  await fs.access(path.join(destination, ".complete"));
} catch {
  const staging = await fs.mkdtemp(path.join(base, ".pending-"));
  try {
    for (const [name, bytes] of files) {
      const file = path.join(staging, name);
      await fs.mkdir(path.dirname(file), { recursive: true });
      await fs.writeFile(file, bytes, { mode: 0o600 });
    }
    await fs.writeFile(path.join(staging, ".complete"), "ready\n");
    try {
      await fs.rename(staging, destination);
    } catch (error) {
      if (!["EEXIST", "ENOTEMPTY"].includes(error.code)) throw error;
      await fs.access(path.join(destination, ".complete"));
    }
  } finally {
    await fs.rm(staging, { recursive: true, force: true });
  }
}
await import(
  pathToFileURL(path.join(destination, "src", "mcp-server.mjs")).href
);
