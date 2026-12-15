import { fileURLToPath } from "node:url";
import { ensureRuntime } from "./science-runtime.mjs";

// MCP work must not hide a multi-minute dependency installation inside a call.
// The external launcher owns provisioning; a prepared runtime remains reusable.
export async function readyRuntime() {
  try {
    return await ensureRuntime({ offline: true });
  } catch (cause) {
    const setup = fileURLToPath(new URL("../scripts/science.mjs", import.meta.url));
    throw Object.assign(new Error("Scientific runtime unavailable: " + cause.message, { cause }), {
      code: "runtime_unavailable",
      recovery: "Run setup_command through the host execution tool, with its normal permissions, then retry. If an existing environment fails verification, use runtime doctor and runtime repair through the same launcher.",
      setup_command: { command: process.execPath, args: [setup, "runtime", "setup"] },
    });
  }
}
