import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Download,
  RotateCw,
  Terminal,
} from "lucide-react";
import { Badge } from "@sci/ui/ui/components/badge";
import { Button } from "@sci/ui/ui/components/button";
import { Spinner } from "@sci/ui/ui/components/spinner";
import {
  api,
  type DistributionUpdateJobStatus,
  type UpdateCheckResponse,
} from "@/lib/api";
import {
  SCI_UPDATE_FINISHED_EVENT,
  SCI_UPDATE_STARTED_EVENT,
} from "@/lib/distribution-api";
import { errorMessage } from "@/lib/api-error";
import { reloadDashboardWindow } from "@/lib/dashboard-auth-reload";

const POLL_INTERVAL_MS = 2500;

interface DistributionUpdatePanelProps {
  updateInfo: UpdateCheckResponse | null;
  onUpdateInfoChange: (info: UpdateCheckResponse) => void;
  checking: boolean;
  onCheck: (force?: boolean) => Promise<UpdateCheckResponse | null>;
  onToast?: (message: string, type: "success" | "error") => void;
}

export function DistributionUpdatePanel({
  updateInfo,
  onUpdateInfoChange,
  checking,
  onCheck,
  onToast,
}: DistributionUpdatePanelProps) {
  const [jobStatus, setJobStatus] = useState<DistributionUpdateJobStatus | null>(
    null,
  );
  const [polling, setPolling] = useState(false);
  const [starting, setStarting] = useState(false);
  const [hasChecked, setHasChecked] = useState(false);
  const [logExpanded, setLogExpanded] = useState(false);
  const [panelError, setPanelError] = useState<string | null>(null);
  const [unmanagedMessage, setUnmanagedMessage] = useState<string | null>(null);

  const isJobTerminal =
    jobStatus?.status === "succeeded" || jobStatus?.status === "failed";
  const shouldPoll =
    polling ||
    ((updateInfo?.updating === true || updateInfo?.update_status === "running") &&
      !isJobTerminal);
  const isRunning = shouldPoll || jobStatus?.status === "running";
  const canApply = updateInfo?.can_apply === true;
  const showUpdateButton =
    canApply &&
    (updateInfo?.update_available === true || hasChecked || isRunning);

  useEffect(() => {
    const onExternalStart = () => {
      setPanelError(null);
      setUnmanagedMessage(null);
      setJobStatus(null);
      setPolling(true);
    };
    window.addEventListener(SCI_UPDATE_STARTED_EVENT, onExternalStart);
    return () => {
      window.removeEventListener(SCI_UPDATE_STARTED_EVENT, onExternalStart);
    };
  }, []);

  useEffect(() => {
    if (!shouldPoll) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const poll = async () => {
      try {
        const next = await api.getSciUpdateStatus();
        if (cancelled) return;
        setJobStatus(next);

        if (next.status === "running") {
          timer = setTimeout(() => {
            void poll();
          }, POLL_INTERVAL_MS);
          return;
        }

        setPolling(false);

        if (next.status === "succeeded") {
          window.dispatchEvent(new Event(SCI_UPDATE_FINISHED_EVENT));
          onToast?.(
            next.message || "Update complete.",
            "success",
          );
          const refreshed = await api.checkSciUpdate(true).catch(() => null);
          if (refreshed && !cancelled) onUpdateInfoChange(refreshed);
          return;
        }

        if (next.status === "failed") {
          setLogExpanded(true);
          window.dispatchEvent(new Event(SCI_UPDATE_FINISHED_EVENT));
          onToast?.(
            next.error || next.message || "Update failed.",
            "error",
          );
        }
      } catch (err) {
        if (cancelled) return;
        setPolling(false);
        setPanelError(errorMessage(err));
      }
    };

    void poll();

    return () => {
      cancelled = true;
      if (timer !== undefined) clearTimeout(timer);
    };
  }, [onToast, onUpdateInfoChange, shouldPoll]);

  const handleCheck = async () => {
    setHasChecked(true);
    setPanelError(null);
    setUnmanagedMessage(null);
    if (isJobTerminal) setJobStatus(null);
    await onCheck(true);
  };

  const handleStartUpdate = async () => {
    if (starting || isRunning) return;
    setStarting(true);
    setPanelError(null);
    setUnmanagedMessage(null);
    try {
      const res = await api.updateSci();
      if (!res.ok) {
        const msg =
          res.message ?? "Updates cannot be applied from this dashboard.";
        setUnmanagedMessage(msg);
        onToast?.(msg, "error");
        return;
      }
      if (res.status === "running") {
        setJobStatus({
          ok: true,
          name: res.name,
          status: "running",
          pid: res.pid ?? null,
          mode: res.mode ?? null,
          started_at: res.started_at ?? null,
          finished_at: null,
          exit_code: null,
          restart_required: false,
          log_path: res.log_path ?? null,
          log_tail: [],
          message: res.message ?? "Update started in the background.",
          error: null,
        });
        setPolling(true);
        window.dispatchEvent(new Event(SCI_UPDATE_STARTED_EVENT));
        onToast?.(
          res.already_running
            ? "Update already running in the background."
            : res.message ?? "Update started in the background.",
          "success",
        );
      }
    } catch (err) {
      const msg = errorMessage(err);
      setPanelError(msg);
      onToast?.(`Update failed: ${msg}`, "error");
    } finally {
      setStarting(false);
    }
  };

  const statusBadge = isRunning ? (
    <Badge tone="warning">updating</Badge>
  ) : jobStatus?.status === "succeeded" ? (
    <Badge tone="success">updated</Badge>
  ) : jobStatus?.status === "failed" ? (
    <Badge tone="destructive">update failed</Badge>
  ) : updateInfo?.update_available ? (
    <Badge tone="warning">
      {updateInfo.behind && updateInfo.behind > 0
        ? `${updateInfo.behind} commit${updateInfo.behind === 1 ? "" : "s"} behind`
        : "update available"}
    </Badge>
  ) : updateInfo?.behind === 0 ? (
    <Badge tone="success">up to date</Badge>
  ) : null;

  const hasLog =
    Boolean(jobStatus) &&
    ((jobStatus?.log_tail?.length ?? 0) > 0 ||
      Boolean(jobStatus?.log_path) ||
      isRunning);
  const logLines = jobStatus?.log_tail ?? [];

  return (
    <div className="mt-4 flex flex-col gap-3 border-t border-border pt-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-foreground">
            Sci {updateInfo?.current_version ? `v${updateInfo.current_version}` : "distribution"}
          </span>
          {statusBadge}
          {updateInfo?.branch && (
            <span className="rounded-md border border-border bg-background/40 px-2 py-0.5 font-mono text-xs text-muted-foreground">
              {updateInfo.branch}
            </span>
          )}
          {updateInfo?.currentSha && (
            <span
              className="rounded-md border border-border bg-background/40 px-2 py-0.5 font-mono text-xs text-muted-foreground"
              title={updateInfo.currentSha}
            >
              {updateInfo.currentSha.slice(0, 7)}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            ghost
            disabled={checking || isRunning}
            prefix={
              checking ? (
                <Spinner className="h-3.5 w-3.5" />
              ) : (
                <RotateCw className="h-3.5 w-3.5" />
              )
            }
            onClick={() => void handleCheck()}
          >
            Check for updates
          </Button>

          {showUpdateButton && (
            <Button
              size="sm"
              disabled={!canApply || starting || isRunning || checking}
              prefix={
                starting || isRunning ? (
                  <Spinner className="h-3.5 w-3.5" />
                ) : (
                  <Download className="h-3.5 w-3.5" />
                )
              }
              onClick={() => void handleStartUpdate()}
            >
              {isRunning ? "Updating…" : starting ? "Starting…" : "Update Sci"}
            </Button>
          )}
        </div>
      </div>

      {isRunning && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3.5 py-2.5 text-xs text-warning"
        >
          <div className="flex min-w-0 items-center gap-2">
            <Spinner className="h-3.5 w-3.5 shrink-0" />
            <span className="font-medium">
              {jobStatus?.message || "Update running in the background…"}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2 font-mono">
            {jobStatus?.mode && <span>mode: {jobStatus.mode}</span>}
            {jobStatus?.pid != null && <span>pid: {jobStatus.pid}</span>}
          </div>
        </div>
      )}

      {jobStatus?.status === "succeeded" && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-success/30 bg-success/10 px-3.5 py-2.5 text-xs text-success"
        >
          <div className="flex min-w-0 items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span className="font-medium">{jobStatus.message}</span>
          </div>
          {jobStatus.restart_required && (
            <Button
              size="sm"
              onClick={() => reloadDashboardWindow()}
              prefix={<RotateCw className="h-3.5 w-3.5" />}
            >
              Reload page
            </Button>
          )}
        </div>
      )}

      {(jobStatus?.status === "failed" || panelError) && (
        <div
          role="alert"
          className="flex flex-col gap-1 rounded-xl border border-destructive/30 bg-destructive/10 px-3.5 py-2.5 text-xs text-destructive"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <div className="min-w-0 flex-1">
              <div className="font-medium">
                {panelError ?? jobStatus?.message ?? "Update failed."}
              </div>
              {jobStatus?.error && jobStatus.error !== jobStatus.message && (
                <div className="mt-0.5 break-words">{jobStatus.error}</div>
              )}
              {jobStatus?.log_path && (
                <div className="mt-1 break-all font-mono">
                  Log: {jobStatus.log_path}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {unmanagedMessage && (
        <p className="text-xs text-muted-foreground">{unmanagedMessage}</p>
      )}

      {!isRunning &&
        !unmanagedMessage &&
        jobStatus?.status !== "succeeded" &&
        jobStatus?.status !== "failed" &&
        updateInfo &&
        (!canApply || updateInfo.message) && (
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
            {updateInfo.message && <span>{updateInfo.message}</span>}
            {!canApply && updateInfo.update_command && (
              <span>
                Run{" "}
                <code className="font-mono text-foreground">
                  {updateInfo.update_command}
                </code>
              </span>
            )}
          </div>
        )}

      {hasLog && (
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <button
              type="button"
              onClick={() => setLogExpanded((open) => !open)}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
              aria-expanded={logExpanded}
            >
              {logExpanded ? (
                <ChevronDown className="h-3.5 w-3.5" />
              ) : (
                <ChevronRight className="h-3.5 w-3.5" />
              )}
              <Terminal className="h-3.5 w-3.5" />
              <span>Update log</span>
              {logLines.length > 0 && (
                <span className="font-mono">({logLines.length} lines)</span>
              )}
            </button>
            {jobStatus?.log_path && (
              <span
                className="max-w-full truncate font-mono text-xs text-muted-foreground"
                title={jobStatus.log_path}
              >
                {jobStatus.log_path}
              </span>
            )}
          </div>

          {logExpanded && (
            <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words border border-border bg-background/50 p-3 font-mono text-xs text-muted-foreground">
              {logLines.length > 0
                ? logLines.join("\n")
                : "Waiting for update output…"}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}
