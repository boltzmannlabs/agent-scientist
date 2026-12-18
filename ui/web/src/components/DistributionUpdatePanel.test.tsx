// @vitest-environment jsdom
import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { DistributionUpdatePanel } from "./DistributionUpdatePanel";
import {
  api,
  type DistributionUpdateJobStatus,
  type UpdateCheckResponse,
} from "@/lib/api";
import { reloadDashboardWindow } from "@/lib/dashboard-auth-reload";

vi.mock("@/lib/api", () => ({
  api: {
    checkSciUpdate: vi.fn(),
    updateSci: vi.fn(),
    getSciUpdateStatus: vi.fn(),
  },
}));
vi.mock("@/lib/dashboard-auth-reload", () => ({
  reloadDashboardWindow: vi.fn(),
}));

let root: Root;
let container: HTMLDivElement;

function Harness({ initial }: { initial: UpdateCheckResponse }) {
  const [info, setInfo] = useState<UpdateCheckResponse | null>(initial);
  const [checking, setChecking] = useState(false);

  const onCheck = async (force = false) => {
    setChecking(true);
    try {
      const next = await api.checkSciUpdate(force);
      setInfo(next);
      return next;
    } finally {
      setChecking(false);
    }
  };

  return (
    <DistributionUpdatePanel
      updateInfo={info}
      onUpdateInfoChange={setInfo}
      checking={checking}
      onCheck={onCheck}
    />
  );
}

function buttonByText(label: string): HTMLButtonElement | undefined {
  return Array.from(container.querySelectorAll("button")).find((btn) =>
    btn.textContent?.includes(label),
  );
}

async function click(label: string) {
  const btn = buttonByText(label);
  if (!btn) throw new Error(`Missing button: ${label}`);
  await act(async () => {
    btn.click();
  });
}

beforeEach(() => {
  vi.useFakeTimers();
  vi.clearAllMocks();
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => root.unmount());
  container.remove();
  vi.useRealTimers();
});

it("starts update, polls status with log tail, stops on succeeded, and refreshes check", async () => {
  const initial: UpdateCheckResponse = {
    install_method: "sci-distribution",
    current_version: "0.2.3",
    behind: 3,
    update_available: true,
    can_apply: true,
    updating: false,
    branch: "main",
    currentSha: "abcdef123456",
    update_command: "sci update",
    message: "Update available (3 new commits).",
  };
  const runningJob: DistributionUpdateJobStatus = {
    ok: true,
    name: "sci-distribution-update",
    status: "running",
    pid: 12345,
    mode: "managed",
    started_at: "2026-12-15T07:29:00Z",
    finished_at: null,
    exit_code: null,
    restart_required: false,
    log_path: "~/.sci/logs/dashboard-update.log",
    log_tail: ["Pulling commits...", "Building release..."],
    message: "Update running...",
    error: null,
  };
  const succeededJob: DistributionUpdateJobStatus = {
    ...runningJob,
    status: "succeeded",
    finished_at: "2026-12-15T07:31:15Z",
    exit_code: 0,
    restart_required: true,
    log_tail: ["Pulling commits...", "Building release...", "Done."],
    message: "Update complete. Restart Agent Scientist to use the new release.",
  };

  vi.mocked(api.updateSci).mockResolvedValue({
    ok: true,
    name: "sci-distribution-update",
    status: "running",
    already_running: false,
    pid: 12345,
    mode: "managed",
    started_at: "2026-12-15T07:29:00Z",
    log_path: "~/.sci/logs/dashboard-update.log",
    message: "Update started in the background.",
  });
  vi.mocked(api.getSciUpdateStatus)
    .mockResolvedValueOnce(runningJob)
    .mockResolvedValueOnce(succeededJob);
  vi.mocked(api.checkSciUpdate).mockResolvedValue({
    ...initial,
    behind: 0,
    update_available: false,
    message: "Up to date.",
  });

  await act(async () => root.render(<Harness initial={initial} />));
  expect(buttonByText("Update Sci")).toBeTruthy();

  await click("Update Sci");
  expect(api.updateSci).toHaveBeenCalledTimes(1);
  expect(api.getSciUpdateStatus).toHaveBeenCalledTimes(1);
  expect(container.textContent).toContain("mode: managed");

  await click("Update log");
  expect(container.textContent).toContain("Building release...");

  await act(async () => vi.advanceTimersByTimeAsync(2500));
  expect(api.getSciUpdateStatus).toHaveBeenCalledTimes(2);
  expect(api.checkSciUpdate).toHaveBeenCalledWith(true);
  expect(container.textContent).toContain("Reload page");
  expect(container.textContent).not.toContain("Restart required");
  expect(container.textContent).toContain("updated");
  expect(container.textContent).not.toContain("commits behind");

  await click("Reload page");
  expect(reloadDashboardWindow).toHaveBeenCalledTimes(1);
});

it("resumes polling on load when updating is true and shows failure details", async () => {
  const initial: UpdateCheckResponse = {
    install_method: "sci-distribution",
    current_version: "0.2.3",
    behind: 1,
    update_available: true,
    can_apply: true,
    updating: true,
    update_status: "running",
    update_command: "sci update",
    message: null,
  };
  vi.mocked(api.getSciUpdateStatus).mockResolvedValueOnce({
    ok: false,
    name: "sci-distribution-update",
    status: "failed",
    pid: 99,
    mode: "checkout",
    started_at: "2026-12-15T07:29:00Z",
    finished_at: "2026-12-15T07:30:00Z",
    exit_code: 1,
    restart_required: false,
    log_path: "~/.sci/logs/dashboard-update.log",
    log_tail: ["fatal: cannot fast-forward"],
    message: "Update failed (exit 1).",
    error: "fatal: cannot fast-forward",
  });

  await act(async () => root.render(<Harness initial={initial} />));
  expect(api.getSciUpdateStatus).toHaveBeenCalledTimes(1);
  expect(container.textContent).toContain("Update failed (exit 1).");
  expect(container.textContent).toContain("fatal: cannot fast-forward");
});

it("shows Update button after manual check when can_apply is true and surfaces managed_distribution refusal", async () => {
  const initial: UpdateCheckResponse = {
    install_method: "sci-distribution",
    current_version: "0.2.3",
    behind: 0,
    update_available: false,
    can_apply: true,
    updating: false,
    update_command: "sci update",
    message: "Up to date.",
  };
  vi.mocked(api.checkSciUpdate).mockResolvedValue(initial);
  vi.mocked(api.updateSci).mockResolvedValue({
    ok: false,
    pid: null,
    name: "sci-distribution-update",
    status: "unavailable",
    error: "managed_distribution",
    message: "This assembled runtime cannot be updated in place.",
  });

  await act(async () => root.render(<Harness initial={initial} />));
  expect(buttonByText("Update Sci")).toBeUndefined();

  await click("Check for updates");
  expect(api.checkSciUpdate).toHaveBeenCalledWith(true);
  expect(buttonByText("Update Sci")).toBeTruthy();

  await click("Update Sci");
  expect(container.textContent).toContain("This assembled runtime cannot be updated in place.");
  expect(api.getSciUpdateStatus).not.toHaveBeenCalled();
});
