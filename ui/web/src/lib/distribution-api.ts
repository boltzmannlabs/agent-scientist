import type { ActionResponse, StatusResponse, SystemStats, UpdateCheckResponse } from "./api";

interface JsonFetcher {
  <T>(url: string, options?: RequestInit): Promise<T>;
}
interface NativeStatus extends Omit<StatusResponse, "sci_home" | "can_update_sci"> {
  hermes_home: string;
}
interface NativeStats extends Omit<SystemStats, "sci_version"> {
  hermes_version: string;
}

const distributionPath = "/api/plugins/boltzmann/distribution";

export async function readRuntimeStatus(fetchJSON: JsonFetcher): Promise<StatusResponse> {
  const status = await fetchJSON<NativeStatus>("/api/status");
  // The assembled runtime is disposable output. Its outer SCI distribution
  // owns pin changes; the native in-place updater must not replace that output.
  return { ...status, sci_home: status.hermes_home, can_update_sci: false };
}

export function readDistributionUpdate(fetchJSON: JsonFetcher, force = false): Promise<UpdateCheckResponse> {
  return fetchJSON(`${distributionPath}/update/check${force ? "?force=true" : ""}`);
}

export async function readRuntimeStats(fetchJSON: JsonFetcher): Promise<SystemStats> {
  const [native, distribution] = await Promise.all([
    fetchJSON<NativeStats>("/api/system/stats"), readDistributionUpdate(fetchJSON),
  ]);
  return { ...native, sci_version: distribution.current_version, runtime_version: native.hermes_version };
}

export function requestDistributionUpdate(fetchJSON: JsonFetcher): Promise<ActionResponse> {
  return fetchJSON(`${distributionPath}/update`, { method: "POST" });
}
