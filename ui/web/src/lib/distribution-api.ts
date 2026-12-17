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

export interface DistributionUpdateStartResponse extends ActionResponse {
  status?: "idle" | "running" | "succeeded" | "failed" | "unavailable";
  already_running?: boolean;
  mode?: "managed" | "checkout" | null;
  started_at?: string | null;
  log_path?: string | null;
}

export interface DistributionUpdateJobStatus {
  ok: boolean;
  name: string;
  status: "idle" | "running" | "succeeded" | "failed";
  pid: number | null;
  mode: "managed" | "checkout" | null;
  started_at: string | null;
  finished_at: string | null;
  exit_code: number | null;
  restart_required: boolean;
  log_path: string | null;
  log_tail: string[];
  message: string;
  error: string | null;
}

export function requestDistributionUpdate(
  fetchJSON: JsonFetcher,
  body?: { url?: string; branch?: string },
): Promise<DistributionUpdateStartResponse> {
  if (body && (body.url || body.branch)) {
    return fetchJSON(`${distributionPath}/update`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  }
  return fetchJSON(`${distributionPath}/update`, { method: "POST" });
}

export const SCI_UPDATE_STARTED_EVENT = "sci:distribution-update-started";
export const SCI_UPDATE_FINISHED_EVENT = "sci:distribution-update-finished";

export function readDistributionUpdateStatus(fetchJSON: JsonFetcher): Promise<DistributionUpdateJobStatus> {
  return fetchJSON(`${distributionPath}/update/status`);
}
