import os from "node:os";
import path from "node:path";

// One default root for viewer state, prepared arrays and managed runtimes.
// Preserve the existing SpecDeck2 storage name so reports and runtimes stay in place.
// Per-component overrides remain independent of this default.
export function applicationDataRoot(env = process.env, platform = process.platform, home = os.homedir()) {
  const base = platform === "darwin"
    ? path.join(home, "Library", "Application Support")
    : platform === "win32"
      ? env.LOCALAPPDATA || path.join(home, "AppData", "Local")
      : env.XDG_DATA_HOME || path.join(home, ".local", "share");
  return path.join(base, "SpecDeck2");
}
