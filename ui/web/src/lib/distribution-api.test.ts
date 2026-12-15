import { expect, it } from "vitest";
import {
  readDistributionUpdate,
  readDistributionUpdateStatus,
  readRuntimeStats,
  readRuntimeStatus,
  requestDistributionUpdate,
} from "./distribution-api";

it("adapts native identity and handles distribution update check/start/status", async () => {
  const native = { hermes_home: "/owned/profile", can_update_hermes: true, gateway_running: false };
  const stats = { hermes_version: "2.3.4", cpu_count: 3 };
  const distribution = { current_version: "1.2.3", behind: 2, can_apply: true, update_available: true };
  const started = { ok: true, pid: 4321, name: "sci-distribution-update", status: "running" };
  const jobStatus = { ok: true, name: "sci-distribution-update", status: "succeeded", restart_required: true, log_tail: [] };
  const calls: Array<{ url: string; method: string }> = [];
  async function fetchJSON<T>(url: string, options?: RequestInit): Promise<T> {
    calls.push({ url, method: options?.method ?? "GET" });
    if (url === "/api/status") return native as T;
    if (url === "/api/system/stats") return stats as T;
    if (url.startsWith("/api/plugins/boltzmann/distribution/update/check")) return distribution as T;
    if (url === "/api/plugins/boltzmann/distribution/update/status") return jobStatus as T;
    if (url === "/api/plugins/boltzmann/distribution/update") return started as T;
    throw new Error("Unexpected endpoint: " + url);
  }
  expect(await readRuntimeStatus(fetchJSON)).toMatchObject({ sci_home: native.hermes_home, can_update_sci: false });
  expect(await readRuntimeStats(fetchJSON)).toMatchObject({ sci_version: distribution.current_version, runtime_version: stats.hermes_version });
  expect(await readDistributionUpdate(fetchJSON, true)).toBe(distribution);
  expect(await requestDistributionUpdate(fetchJSON)).toBe(started);
  expect(await readDistributionUpdateStatus(fetchJSON)).toBe(jobStatus);
  expect(calls.filter(row => row.method === "POST")).toEqual([{ url: "/api/plugins/boltzmann/distribution/update", method: "POST" }]);
  expect(calls.every(row => !row.url.includes("/api/hermes/update") && !row.url.includes("/api/sci/update"))).toBe(true);
});
