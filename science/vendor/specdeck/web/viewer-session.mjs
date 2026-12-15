// Presence owns browser-session lifetime; selections remain in the UI only.
export function createViewerSession({status}, environment = globalThis) {
  const client = environment.crypto.randomUUID();
  let source, stopped = false, starting;
  let resolveReady, rejectReady;
  const ready = new Promise((resolve, reject) => {resolveReady = resolve; rejectReady = reject;});
  void ready.catch(() => {});
  function disconnect() {source?.close(); source = undefined;}
  function connect() {
    if (stopped || source) return;
    source = new environment.EventSource('api/presence?client=' + client);
    source.addEventListener('connected', () => {resolveReady(); status('');});
    source.addEventListener('shutdown', () => {
      stopped = true;
      rejectReady(new Error('Viewer closed before connecting'));
      disconnect();
      status('Viewer closed. Reopen this report through SpecDeck.');
    });
    source.onerror = () => status('Reconnecting to viewer…');
  }
  return {
    start() {
      if (!starting) {
        connect();
        environment.window.addEventListener('pagehide', disconnect);
        environment.window.addEventListener('pageshow', connect);
        starting = ready;
      }
      return starting;
    },
    get closed() {return stopped;},
  };
}
