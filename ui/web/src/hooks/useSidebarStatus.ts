import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { StatusResponse } from "@/lib/api";

const POLL_MS = 10_000;
const FOLLOW_UP_MS = 2_500;
export const GATEWAY_STATUS_REFRESH_EVENT = "sci:gateway-status-refresh";

/** Notify the app shell to refresh gateway status immediately after lifecycle actions. */
export function notifyGatewayStatusChanged(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(GATEWAY_STATUS_REFRESH_EVENT));
  }
}

/**
 * Light-weight status poll for the app shell (sidebar). The Status page uses
 * its own faster interval; we keep this slower to avoid duplicate load, and
 * refresh immediately when gateway lifecycle actions fire.
 */
export function useSidebarStatus() {
  const [status, setStatus] = useState<StatusResponse | null>(null);

  useEffect(() => {
    let cancelled = false;
    let followUpTimer: ReturnType<typeof setTimeout> | undefined;
    const load = () => {
      api
        .getStatus()
        .then((next) => {
          if (!cancelled) setStatus(next);
        })
        .catch(() => {});
    };
    const onRefresh = () => {
      load();
      if (followUpTimer !== undefined) clearTimeout(followUpTimer);
      followUpTimer = setTimeout(load, FOLLOW_UP_MS);
    };
    load();
    const id = setInterval(load, POLL_MS);
    window.addEventListener(GATEWAY_STATUS_REFRESH_EVENT, onRefresh);
    return () => {
      cancelled = true;
      clearInterval(id);
      if (followUpTimer !== undefined) clearTimeout(followUpTimer);
      window.removeEventListener(GATEWAY_STATUS_REFRESH_EVENT, onRefresh);
    };
  }, []);

  return status;
}
