import { errorDetails } from "./errors.mjs";
import { startServer } from "./server.mjs";
try {
  const [packagePath, stateDir, port = "0"] = process.argv.slice(2);
  const running = await startServer({
    packagePath,
    stateDir,
    port: Number(port),
  });
  process.send?.(running.info);
  for (const signal of ["SIGINT", "SIGTERM"])
    process.on(signal, () => running.shutdown());
} catch (error) {
  process.send?.({ ...errorDetails(error), syscall: error.syscall });
  console.error(error.stack);
  process.exitCode = 1;
}
