#!/usr/bin/env node
// Scientific execution stays outside MCP and uses the host's execution permissions.
import { scienceCommand } from "../src/science-runtime.mjs";
const [command, ...args] = process.argv.slice(2);
try {
  if (!["python", "runtime"].includes(command))
    throw new Error(
      "Usage: science.mjs python SCRIPT_OR_ARGUMENTS | runtime setup|doctor|repair",
    );
  await scienceCommand(command, args);
} catch (error) {
  console.error(JSON.stringify({ error: error.message }));
  process.exitCode = 1;
}
