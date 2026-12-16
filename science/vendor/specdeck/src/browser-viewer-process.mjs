import {ReportLibrary} from './report-library.mjs';
import {startBrowserViewer} from './browser-viewer-server.mjs';
import {errorDetails} from './errors.mjs';

let running;
process.once('disconnect', () => running?.releaseOwner());
// IPC must not keep an explicitly stopped viewer process alive either.
process.channel?.unref();
const notify = message => {
  // The parent may exit during startup; a failed notification is harmless.
  if (process.connected) process.send(message, () => {});
};
try {
  // This worker is always forked for an MCP owner. Its IPC may have already
  // closed while imports loaded, so even that startup race gets the short grace.
  running = await startBrowserViewer(new ReportLibrary(process.argv[2]), {ownerConnected:true});
  if (!process.connected) running.releaseOwner();
  notify({url:running.url});
  for (const signal of ['SIGINT','SIGTERM']) process.on(signal, () => running.close());
} catch (error) {
  notify(errorDetails(error));
  process.exitCode = 1;
}
