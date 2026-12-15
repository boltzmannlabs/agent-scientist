// Loaded pages and an optional originating MCP connection own the viewer.
// EventSource uses ordinary HTTP: no host bridge or additional dependency.
export function createViewerLifecycle({
  stop,
  now = Date.now,
  disconnectMs = 90_000,
  unopenedMs = 600_000,
  heartbeatMs = 15_000,
  resumeMs = 90_000,
  ownerConnected = false,
} = {}) {
  const clients = new Map();
  let active = 0, connected = ownerConnected, emptySince = now(), lastTick = now();
  let resumeUntil = 0, timer, stopping = false, stopped = false;
  function finishStop() {
    if (!stopping || stopped || active) return;
    stopped = true;
    stop();
  }
  function shutdown() {
    if (!stopping) {
      stopping = true;
      clearInterval(timer);
      for (const res of clients.values()) {
        res.end('event: shutdown\ndata: {}\n\n');
      }
      clients.clear();
    }
    finishStop();
  }
  function tick() {
    const time = now();
    // Sleep/event-loop suspension is not evidence that a person closed a page.
    if (time - lastTick > heartbeatMs * 3 || time < lastTick) {
      resumeUntil = time + resumeMs;
      emptySince = time;
    }
    lastTick = time;
    for (const res of clients.values()) {
      // Bound buffering if a client stops consuming. TCP keepalive and these
      // writes detect broken local connections without hidden-tab JS timers.
      if (res.writableLength > 65536) res.destroy();
      else res.write(': heartbeat\n\n');
    }
    if (!stopping && !ownerConnected && !clients.size && !active && time >= resumeUntil &&
        time - emptySince >= (connected ? disconnectMs : unopenedMs)) shutdown();
  }
  return {
    get stopping() { return stopping; },
    releaseOwner() {
      if (!ownerConnected) return;
      ownerConnected = false;
      emptySince = now();
    },
    begin() {
      active++;
      let ended = false;
      return () => {
        if (ended) return;
        ended = true;
        active--;
        if (!active) emptySince = now();
        finishStop();
      };
    },
    attach(id, res) {
      const previous = clients.get(id);
      clients.set(id, res);
      connected = true;
      previous?.end();
      res.socket?.setKeepAlive(true, heartbeatMs);
      res.writeHead(200, {
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff',
      });
      res.write('retry: 1000\nevent: connected\ndata: {}\n\n');
      res.on('error', () => res.destroy());
      res.on('close', () => {
        if (clients.get(id) !== res) return;
        clients.delete(id);
        if (!clients.size) emptySince = now();
      });
    },
    start() { timer = setInterval(tick, heartbeatMs); timer.unref(); },
    tick,
    shutdown,
    dispose() { clearInterval(timer); for (const res of clients.values()) res.destroy(); clients.clear(); },
  };
}
