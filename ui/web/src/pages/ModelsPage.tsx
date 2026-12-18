import { useCallback, useEffect, useLayoutEffect, useState } from "react";
import { createPortal } from "react-dom";
import {
  Brain,
  Check,
  ChevronDown,
  Cpu,
  DollarSign,
  Eye,
  Layers,
  MessageSquare,
  RefreshCw,
  Settings2,
  Star,
  Wrench,
  X,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import type {
  AuxiliaryModelsResponse,
  AuxiliaryTaskAssignment,
  MoaConfigResponse,
  MoaModelSlot,
  ModelsAnalyticsModelEntry,
  ModelsAnalyticsResponse,
} from "@/lib/api";
import { timeAgo, cn, themedBody } from "@/lib/utils";
import {
  DASHBOARD_MODAL_BACKDROP,
  DASHBOARD_MODAL_PANEL,
  shouldCloseOuterModalOnEscape,
} from "@/lib/dashboard-modal-shell";
import { compactNumber } from "@sci/shared";
import { Button } from "@sci/ui/ui/components/button";
import { Spinner } from "@sci/ui/ui/components/spinner";
import { Card, CardContent } from "@sci/ui/ui/components/card";
import { Badge } from "@sci/ui/ui/components/badge";
import { Input } from "@sci/ui/ui/components/input";
import { Select, SelectOption } from "@sci/ui/ui/components/select";
import { Switch } from "@sci/ui/ui/components/switch";
import { StatGrid } from "@/components/boltzmann-ui/StatGrid";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { useModalBehavior } from "@/hooks/useModalBehavior";
import { usePageHeader } from "@/contexts/usePageHeader";
import { useI18n } from "@/i18n";
import { PluginSlot } from "@/plugins";
import { ModelPickerDialog } from "@/components/ModelPickerDialog";
import { ModelReloadConfirm } from "@/components/ModelReloadConfirm";
import { errorMessage } from "@/lib/api-error";

const PERIODS = [
  { label: "7d", days: 7 },
  { label: "30d", days: 30 },
  { label: "90d", days: 90 },
] as const;

// Must match _AUX_TASK_SLOTS in sci_cli/web_server.py.
const AUX_TASKS: readonly { key: string; label: string; hint: string }[] = [
  { key: "vision", label: "Vision", hint: "Image analysis" },
  { key: "compression", label: "Compression", hint: "Context compaction" },
  { key: "skills_hub", label: "Skills Hub", hint: "Skill search" },
  { key: "approval", label: "Approval", hint: "Smart auto-approve" },
  { key: "mcp", label: "MCP", hint: "MCP tool routing" },
  { key: "title_generation", label: "Title Gen", hint: "Session titles" },
  { key: "review", label: "Review", hint: "/review subagent" },
  { key: "triage_specifier", label: "Triage Specifier", hint: "Kanban spec fleshing" },
  { key: "kanban_decomposer", label: "Kanban Decomposer", hint: "Task decomposition" },
  { key: "profile_describer", label: "Profile Describer", hint: "Auto profile descriptions" },
  { key: "curator", label: "Curator", hint: "Skill-usage review" },
] as const;

function formatTokens(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return String(n);
}

function formatCost(n: number): string {
  if (n >= 1) return `$${n.toFixed(2)}`;
  if (n >= 0.01) return `$${n.toFixed(3)}`;
  if (n > 0) return `$${n.toFixed(4)}`;
  return "$0";
}

/** Short model name: strip vendor prefix like "openrouter/" or "anthropic/". */
function shortModelName(model: string): string {
  const slashIdx = model.indexOf("/");
  if (slashIdx > 0) return model.slice(slashIdx + 1);
  return model;
}

/** Extract vendor prefix from a model string like "anthropic/claude-opus-4.7" → "anthropic". */
function modelVendor(model: string, fallback?: string): string {
  const slashIdx = model.indexOf("/");
  if (slashIdx > 0) return model.slice(0, slashIdx);
  return fallback || "";
}

function TokenBar({
  input,
  output,
  cacheRead,
  reasoning,
}: {
  input: number;
  output: number;
  cacheRead: number;
  reasoning: number;
}) {
  const total = input + output + cacheRead + reasoning;
  if (total === 0) return null;

  // Segments carry a CSS color value (hex or `var(--token)`) rather than
  // a Tailwind class so the input/output series can pick up the active
  // theme's `--series-*-token` vars — see `themes/types.ts`
  // `ThemeSeriesColors`. The /60–/70 fade on the bar is applied via
  // color-mix on the same value so themes don't need to ship two
  // separate hex literals.
  const segments: Array<{ color: string; label: string; value: number }> = [
    { value: cacheRead, color: "var(--boltz-series-cache, #60a5fa)", label: "Cache Read" },
    { value: reasoning, color: "var(--boltz-series-reasoning, #c084fc)", label: "Reasoning" },
    { value: input, color: "var(--series-input-token)", label: "Input" },
    { value: output, color: "var(--series-output-token)", label: "Output" },
  ].filter((s) => s.value > 0);

  return (
    <div className="space-y-2.5">
      <div className="relative flex h-3 w-full items-stretch overflow-hidden rounded-full bg-muted/40 p-0.5">
        {segments.map((s, i) => (
          <div
            key={i}
            className="h-full transition-all duration-300 first:rounded-l-full last:rounded-r-full"
            style={{
              backgroundColor: `color-mix(in srgb, ${s.color} 84%, transparent)`,
              width: `${(s.value / total) * 100}%`,
            }}
          />
        ))}
      </div>

      {/* Legend */}
      <div className="flex flex-wrap gap-1.5 text-[11px] text-text-secondary">
        {segments.map((s, i) => (
          <span
            key={i}
            className="inline-flex items-center gap-1.5 rounded-full border border-border/60 bg-background/40 px-2 py-0.5 font-mono"
          >
            <span
              className="inline-block h-1.5 w-1.5 rounded-full"
              style={{ backgroundColor: s.color }}
            />
            {s.label} {formatTokens(s.value)}
          </span>
        ))}
      </div>
    </div>
  );
}

function CapabilityBadges({
  capabilities,
}: {
  capabilities: ModelsAnalyticsModelEntry["capabilities"];
}) {
  const hasAny =
    capabilities.supports_tools ||
    capabilities.supports_vision ||
    capabilities.supports_reasoning ||
    capabilities.model_family;
  if (!hasAny) return null;

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {capabilities.supports_tools && (
        <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-600 dark:text-emerald-300">
          <Wrench className="h-2.5 w-2.5" /> Tools
        </span>
      )}
      {capabilities.supports_vision && (
        <span className="inline-flex items-center gap-1 rounded-full border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-sky-600 dark:text-sky-300">
          <Eye className="h-2.5 w-2.5" /> Vision
        </span>
      )}
      {capabilities.supports_reasoning && (
        <span className="inline-flex items-center gap-1 rounded-full border border-purple-500/30 bg-purple-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-purple-600 dark:text-purple-300">
          <Brain className="h-2.5 w-2.5" /> Reasoning
        </span>
      )}
      {capabilities.model_family && (
        <span className="inline-flex items-center rounded-full border border-border bg-muted/60 px-2.5 py-0.5 text-[11px] font-medium text-text-secondary">
          {capabilities.model_family}
        </span>
      )}
    </div>
  );
}

/* ──────────────────────────────────────────────────────────────────── */
/*  Per-card "Use as" menu                                              */
/* ──────────────────────────────────────────────────────────────────── */

function UseAsMenu({
  provider,
  model,
  isMain,
  mainAuxTask,
  onAssigned,
  onOpenChange,
}: {
  provider: string;
  model: string;
  /** True when this card's model+provider match config.yaml's main slot. */
  isMain: boolean;
  /** If this model is assigned to a specific aux task, that task's key. */
  mainAuxTask: string | null;
  onAssigned(): void;
  onOpenChange?: (open: boolean) => void;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pendingConfirm, setPendingConfirm] = useState<{
    message: string;
    scope: "main" | "auxiliary";
    task: string;
  } | null>(null);

  const setMenuOpen = useCallback(
    (next: boolean | ((cur: boolean) => boolean)) => {
      setOpen((cur) => {
        const resolved = typeof next === "function" ? next(cur) : next;
        onOpenChange?.(resolved);
        return resolved;
      });
    },
    [onOpenChange],
  );

  const assign = async (
    scope: "main" | "auxiliary",
    task: string,
    confirmExpensiveModel = false,
  ) => {
    if (!provider || !model) {
      setError("Missing provider/model");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = await api.setModelAssignment({
        confirm_expensive_model: confirmExpensiveModel,
        scope,
        provider,
        model,
        task,
      });
      if (result.confirm_required) {
        setPendingConfirm({
          scope,
          task,
          message:
            result.confirm_message ||
            "This model has unusually high known pricing.",
        });
        return;
      }
      onAssigned();
      setMenuOpen(false);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  // Close on outside click.
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && !target.closest?.("[data-use-as-menu]")) setMenuOpen(false);
    };
    window.addEventListener("mousedown", onDown);
    return () => window.removeEventListener("mousedown", onDown);
  }, [open, setMenuOpen]);

  return (
    <div className="relative" data-use-as-menu>
      <Button
        size="sm"
        outlined
        onClick={() => setMenuOpen((v) => !v)}
        disabled={busy}
        className="h-8 rounded-full px-3 gap-1.5 text-xs font-semibold"
        prefix={busy ? <Spinner /> : null}
      >
        <span>Use as</span>
        <ChevronDown
          className={cn(
            "h-3.5 w-3.5 transition-transform duration-150",
            open && "rotate-180",
          )}
        />
      </Button>

      {open && (
        <div className="boltz-model-menu" role="menu">
          <div className="boltz-model-menu-label">Primary Routing</div>
          <button
            type="button"
            role="menuitem"
            onClick={() => assign("main", "")}
            disabled={busy}
            className={cn("boltz-model-menu-item", isMain && "is-current")}
          >
            <span className="flex items-center gap-2">
              <Star className="h-3.5 w-3.5 text-primary" />
              <span>Main model</span>
            </span>
            {isMain && <Check className="h-3.5 w-3.5 text-primary shrink-0" />}
          </button>

          <div className="my-1.5 border-t border-border/60" />

          <div className="boltz-model-menu-label">Auxiliary Task</div>

          <button
            type="button"
            role="menuitem"
            onClick={() => assign("auxiliary", "")}
            disabled={busy}
            className="boltz-model-menu-item font-medium"
          >
            <span>All auxiliary tasks</span>
          </button>

          {AUX_TASKS.map((t) => {
            const activeTask = mainAuxTask === t.key;
            return (
              <button
                key={t.key}
                type="button"
                role="menuitem"
                onClick={() => assign("auxiliary", t.key)}
                disabled={busy}
                className={cn("boltz-model-menu-item", activeTask && "is-current")}
              >
                <span className="flex min-w-0 flex-col">
                  <span className="truncate">{t.label}</span>
                  <span className="text-[10.5px] text-text-tertiary truncate">
                    {t.hint}
                  </span>
                </span>
                {activeTask && <Check className="h-3.5 w-3.5 text-primary shrink-0" />}
              </button>
            );
          })}

          {error && (
            <div className="mt-1 rounded-lg border border-destructive/40 bg-destructive/10 px-2.5 py-2 text-xs text-destructive">
              {error}
            </div>
          )}
        </div>
      )}
      <ConfirmDialog
        open={!!pendingConfirm}
        title="Expensive Model Warning"
        description={pendingConfirm?.message}
        destructive
        confirmLabel="Switch anyway"
        cancelLabel="Cancel"
        loading={busy}
        onCancel={() => setPendingConfirm(null)}
        onConfirm={() => {
          const pending = pendingConfirm;
          if (!pending) return;
          setPendingConfirm(null);
          void assign(pending.scope, pending.task, true);
        }}
      />
    </div>
  );
}

/* ──────────────────────────────────────────────────────────────────── */
/*  ModelCard                                                           */
/* ──────────────────────────────────────────────────────────────────── */

function ModelCard({
  entry,
  rank,
  main,
  aux,
  onAssigned,
  showTokens,
}: {
  entry: ModelsAnalyticsModelEntry;
  rank: number;
  main: { provider: string; model: string } | null;
  aux: AuxiliaryTaskAssignment[];
  onAssigned(): void;
  showTokens: boolean;
}) {
  const { t } = useI18n();
  const [menuOpen, setMenuOpen] = useState(false);
  const provider = entry.provider || modelVendor(entry.model);
  const totalTokens = entry.input_tokens + entry.output_tokens;
  const caps = entry.capabilities;

  const isMain =
    !!main &&
    main.provider === provider &&
    main.model === entry.model;

  // First aux task currently using this model (if any).
  const mainAuxTask =
    aux.find(
      (a) => a.provider === provider && a.model === entry.model,
    )?.task ?? null;

  return (
    <article
      className={cn(
        "boltz-model-card",
        isMain && "is-main",
        menuOpen && "z-30",
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={cn(
                "inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-mono font-bold",
                rank === 1
                  ? "border-amber-500/35 bg-amber-500/12 text-amber-600 dark:text-amber-300"
                  : rank === 2
                    ? "border-sky-500/35 bg-sky-500/12 text-sky-600 dark:text-sky-300"
                    : "border-purple-500/30 bg-purple-500/10 text-purple-700 dark:text-purple-300",
              )}
            >
              #{rank}
            </span>
            <h3 className="text-[15px] font-bold tracking-tight text-foreground font-mono-ui truncate">
              {shortModelName(entry.model)}
            </h3>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {provider && (
              <Badge tone="secondary" className="text-[11px]">
                {provider}
              </Badge>
            )}
            {isMain && (
              <Badge tone="success" className="text-[10.5px] gap-1">
                <Star className="h-2.5 w-2.5" /> Primary
              </Badge>
            )}
            {mainAuxTask && (
              <Badge tone="outline" className="text-[10.5px]">
                aux · {mainAuxTask}
              </Badge>
            )}
            {caps.context_window && caps.context_window > 0 && (
              <Badge tone="outline" className="text-[10.5px]">
                {compactNumber(caps.context_window)} ctx
              </Badge>
            )}
            {caps.max_output_tokens && caps.max_output_tokens > 0 && (
              <Badge tone="outline" className="text-[10.5px]">
                {compactNumber(caps.max_output_tokens)} out
              </Badge>
            )}
          </div>
        </div>

        <div className="shrink-0">
          <UseAsMenu
            provider={provider}
            model={entry.model}
            isMain={isMain}
            mainAuxTask={mainAuxTask}
            onAssigned={onAssigned}
            onOpenChange={setMenuOpen}
          />
        </div>
      </div>

      {showTokens ? (
        <div className="boltz-model-viz">
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-mono text-[10.5px] font-bold uppercase tracking-wider text-text-tertiary">
              {t.models.tokens}
            </span>
            <div className="flex items-baseline gap-2.5">
              {entry.estimated_cost > 0 && (
                <span className="inline-flex items-center gap-0.5 text-xs font-mono text-text-secondary">
                  <DollarSign className="h-3 w-3" />
                  {formatCost(entry.estimated_cost)}
                </span>
              )}
              <span className="text-base font-mono font-bold text-foreground tabular-nums">
                {formatTokens(totalTokens)}
              </span>
            </div>
          </div>

          <TokenBar
            input={entry.input_tokens}
            output={entry.output_tokens}
            cacheRead={entry.cache_read_tokens}
            reasoning={entry.reasoning_tokens}
          />
        </div>
      ) : (
        <div className="boltz-model-viz">
          <div className="flex items-center justify-between gap-2">
            <span className="font-mono text-[10.5px] font-bold uppercase tracking-wider text-text-tertiary">
              Session Activity
            </span>
            <span className="text-sm font-mono font-bold text-foreground tabular-nums">
              {entry.sessions} {t.models.sessions}
            </span>
          </div>
        </div>
      )}

      <div className="boltz-model-metrics">
        <div className="boltz-model-metric">
          <div className="font-mono text-sm font-bold text-foreground tabular-nums">
            {entry.sessions}
          </div>
          <div className="mt-0.5 font-mono text-[10px] uppercase tracking-wider text-text-tertiary">
            {t.models.sessions}
          </div>
        </div>
        <div className="boltz-model-metric">
          <div className="font-mono text-sm font-bold text-foreground tabular-nums">
            {showTokens ? formatTokens(entry.avg_tokens_per_session) : entry.api_calls > 0 ? formatTokens(entry.api_calls) : "—"}
          </div>
          <div className="mt-0.5 font-mono text-[10px] uppercase tracking-wider text-text-tertiary">
            {showTokens ? t.models.avgPerSession : t.models.apiCalls}
          </div>
        </div>
        <div className="boltz-model-metric">
          <div className="font-mono text-sm font-bold text-foreground tabular-nums">
            {showTokens
              ? entry.api_calls > 0
                ? formatTokens(entry.api_calls)
                : "—"
              : entry.tool_calls > 0
                ? formatTokens(entry.tool_calls)
                : "—"}
          </div>
          <div className="mt-0.5 font-mono text-[10px] uppercase tracking-wider text-text-tertiary">
            {showTokens ? t.models.apiCalls : t.models.toolCalls}
          </div>
        </div>
      </div>

      <div className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-3">
        <CapabilityBadges capabilities={entry.capabilities} />
        <div className="ml-auto flex items-center gap-3 text-[11.5px] font-mono text-text-tertiary">
          {showTokens && entry.tool_calls > 0 && (
            <span className="inline-flex items-center gap-1">
              <Zap className="h-3 w-3" />
              {entry.tool_calls}
            </span>
          )}
          {entry.last_used_at > 0 && <span>{timeAgo(entry.last_used_at)}</span>}
        </div>
      </div>
    </article>
  );
}

/* ──────────────────────────────────────────────────────────────────── */
/*  Model Settings panel (top of page)                                  */
/* ──────────────────────────────────────────────────────────────────── */

type PickerTarget =
  | { kind: "main" }
  | { kind: "aux"; task: string };

type MoaPickerTarget =
  | { kind: "reference"; index: number }
  | { kind: "aggregator" };

function AuxiliaryTasksModal({
  aux,
  refreshKey,
  onSaved,
  onClose,
}: {
  aux: AuxiliaryModelsResponse | null;
  refreshKey: number;
  onSaved(): void;
  onClose(): void;
}) {
  const [picker, setPicker] = useState<PickerTarget | null>(null);
  const [resetBusy, setResetBusy] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);
  const modalRef = useModalBehavior({ open: true, onClose });

  const resetAllAux = async () => {
    setConfirmReset(false);
    setResetBusy(true);
    try {
      await api.setModelAssignment({
        scope: "auxiliary",
        task: "__reset__",
        provider: "",
        model: "",
      });
      onSaved();
    } finally {
      setResetBusy(false);
    }
  };

  return createPortal(
    <div
      ref={modalRef}
      className="fixed inset-0 z-[100] flex items-center justify-center bg-background/85 p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
      role="dialog"
      aria-modal="true"
      aria-labelledby="aux-modal-title"
    >
      <div className={cn(themedBody, "relative w-full max-w-2xl max-h-[82vh] border border-border bg-card shadow-2xl flex flex-col overflow-hidden")}>
        <header className="shrink-0 px-6 pt-5 pb-4 border-b border-border bg-muted/20">
          <div className="flex items-center justify-between gap-3">
            <h2
              id="aux-modal-title"
              className="font-mondwest text-display text-base tracking-wider"
            >
              Auxiliary Tasks
            </h2>
            <div className="flex items-center gap-2 shrink-0">
              <Button
                size="sm"
                outlined
                onClick={() => setConfirmReset(true)}
                disabled={resetBusy}
                prefix={resetBusy ? <Spinner /> : null}
              >
                Reset all to auto
              </Button>
              <Button
                ghost
                size="icon"
                onClick={onClose}
                data-slot="dialog-close"
                className="text-muted-foreground hover:text-foreground"
                aria-label="Close"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          </div>
          <p className="text-xs text-text-secondary mt-2 leading-relaxed">
            Auxiliary tasks handle side-jobs like vision, session search, and
            compression. <span className="font-mono">auto</span> means
            &quot;use the main model&quot;. Override per-task when you want a
            cheap/fast model for a specific job.
          </p>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-6 py-4 space-y-2.5">
          {AUX_TASKS.map((t) => {
            const cur = aux?.tasks.find((a) => a.task === t.key);
            const isAuto =
              !cur || cur.provider === "auto" || !cur.provider;
            return (
              <div
                key={t.key}
                className="flex items-center justify-between gap-4 rounded-xl border border-border/40 bg-card/50 px-4 py-3 transition-colors hover:border-border"
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                    <span className="text-[13px] font-semibold text-foreground">{t.label}</span>
                    <span className="text-xs text-text-tertiary">
                      {t.hint}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 pt-0.5">
                    <span
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-mono truncate max-w-full",
                        isAuto
                          ? "border-border bg-muted/40 text-text-secondary"
                          : "border-purple-500/35 bg-purple-500/12 text-purple-700 dark:text-purple-300 font-medium",
                      )}
                    >
                      <span
                        className={cn(
                          "inline-block h-1.5 w-1.5 shrink-0 rounded-full",
                          isAuto ? "bg-muted-foreground/60" : "bg-primary",
                        )}
                      />
                      <span className="truncate">
                        {isAuto
                          ? "auto (use main model)"
                          : `${cur?.provider} · ${cur?.model || "(provider default)"}`}
                      </span>
                    </span>
                  </div>
                </div>
                <Button
                  size="sm"
                  outlined
                  onClick={() => setPicker({ kind: "aux", task: t.key })}
                  className="shrink-0"
                >
                  Change
                </Button>
              </div>
            );
          })}
        </div>

        {picker && picker.kind === "aux" && (
          <ModelPickerDialog
            key={`picker-${refreshKey}`}
            loader={api.getModelOptions}
            alwaysGlobal
            reasoningEffort={aux?.tasks.find(t => t.task === picker.task)?.reasoning_effort || undefined}
            title={`Set Auxiliary: ${
              AUX_TASKS.find((t) => t.key === picker.task)?.label ??
              picker.task
            }`}
            onApply={async ({ provider, model, confirmExpensiveModel, reasoningEffort }) => {
              const result = await api.setModelAssignment({
                confirm_expensive_model: confirmExpensiveModel,
                scope: "auxiliary",
                reasoning_effort: reasoningEffort,
                task: picker.task,
                provider,
                model,
              });
              if (!result.confirm_required) onSaved();
              return result;
            }}
            onClose={() => setPicker(null)}
          />
        )}
        <ConfirmDialog
          open={confirmReset}
          onCancel={() => setConfirmReset(false)}
          onConfirm={() => void resetAllAux()}
          title="Reset auxiliary models"
          description="Reset every auxiliary task to 'auto'? This overrides any per-task overrides you've set."
          destructive
          confirmLabel="Reset all"
          loading={resetBusy}
        />
      </div>
    </div>,
    document.body,
  );
}

function MoaModelsModal({
  config,
  refreshKey,
  onClose,
  onSaved,
}: {
  config: MoaConfigResponse;
  refreshKey: number;
  onClose(): void;
  onSaved(next: MoaConfigResponse): void;
}) {
  const [draft, setDraft] = useState<MoaConfigResponse>(config);
  const [selected, setSelected] = useState(config.default_preset || Object.keys(config.presets)[0] || "default");
  const [newName, setNewName] = useState("");
  const [picker, setPicker] = useState<MoaPickerTarget | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Nested ModelPickerDialog owns Escape while open — don't dismiss MoA too.
  const closeMoaUnlessPickerOpen = useCallback(() => {
    if (!shouldCloseOuterModalOnEscape(picker !== null)) return;
    onClose();
  }, [picker, onClose]);

  const modalRef = useModalBehavior({
    open: true,
    onClose: closeMoaUnlessPickerOpen,
  });

  const presetNames = Object.keys(draft.presets || {});
  const preset = draft.presets[selected] || draft.presets[presetNames[0]];
  const slotLabel = (slot: MoaModelSlot) => `${slot.provider || "(provider)"} · ${slot.model || "(model)"}`;

  const updateSelectedPreset = (updater: (preset: MoaConfigResponse["presets"][string]) => MoaConfigResponse["presets"][string]) => {
    setDraft((prev) => ({
      ...prev,
      presets: {
        ...prev.presets,
        [selected]: updater(prev.presets[selected]),
      },
    }));
  };

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      const saved = await api.saveMoaModels(draft);
      onSaved(saved);
      onClose();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const addPreset = () => {
    const name = newName.trim();
    if (!name || draft.presets[name]) return;
    const seed = preset || {
      reference_models: draft.reference_models,
      aggregator: draft.aggregator,
      reference_temperature: draft.reference_temperature,
      aggregator_temperature: draft.aggregator_temperature,
      reference_timeout: draft.reference_timeout,
      degraded_reference_policy: draft.degraded_reference_policy,

      enabled: draft.enabled,
    };
    setDraft((prev) => ({
      ...prev,
      default_preset: prev.default_preset || name,
      presets: { ...prev.presets, [name]: { ...seed, reference_models: [...seed.reference_models] } },
    }));
    setSelected(name);
    setNewName("");
  };

  const deletePreset = () => {
    if (presetNames.length <= 1) return;
    const remaining = presetNames.filter((name) => name !== selected);
    const nextSelected = remaining[0];
    setDraft((prev) => {
      const next = { ...prev.presets };
      delete next[selected];
      return {
        ...prev,
        presets: next,
        default_preset: prev.default_preset === selected ? nextSelected : prev.default_preset,
        active_preset: prev.active_preset === selected ? "" : prev.active_preset,
      };
    });
    setSelected(nextSelected);
  };

  if (!preset) return null;

  // Portal to document.body: the main dashboard column is `relative z-2`,
  // which traps fixed descendants below the sidebar (same as ModelPickerDialog).
  return createPortal(
    <div
      ref={modalRef}
      className={DASHBOARD_MODAL_BACKDROP}
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) closeMoaUnlessPickerOpen();
      }}
      role="dialog"
      aria-modal="true"
      aria-labelledby="moa-modal-title"
    >
      {/* Opaque panel — do not use <Card> here; Card defaults to bg-background-base/80. */}
      <div
        className={cn(
          themedBody,
          DASHBOARD_MODAL_PANEL,
          "max-h-[85vh] max-w-2xl overflow-hidden flex flex-col",
        )}
      >
        <header className="shrink-0 flex items-center justify-between gap-3 px-6 pt-5 pb-4 border-b border-border bg-muted/20">
          <h2
            id="moa-modal-title"
            className="font-mondwest text-display text-base tracking-wider"
          >
            Configure Mixture of Agents presets
          </h2>
          <Button
            ghost
            size="icon"
            onClick={onClose}
            data-slot="dialog-close"
            className="text-muted-foreground hover:text-foreground shrink-0"
            aria-label="Close"
          >
            <X className="h-4 w-4" />
          </Button>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto space-y-4 px-6 py-4">
          <p className="text-xs text-text-secondary leading-relaxed">
            Presets appear as models under the Mixture of Agents provider. References produce perspectives; the aggregator is the acting model that answers and calls tools.
          </p>

          <div className="flex flex-wrap items-center gap-2">
            <Select
              className="min-w-[160px]"
              value={selected}
              onValueChange={(next) => setSelected(next)}
            >
              {presetNames.map((name) => (
                <SelectOption key={name} value={name}>
                  {name}
                </SelectOption>
              ))}
            </Select>
            <Button size="sm" outlined onClick={() => setDraft((prev) => ({ ...prev, default_preset: selected }))}>Set default</Button>
            <Button size="sm" ghost disabled={presetNames.length <= 1} onClick={deletePreset}>Delete</Button>
            <Input
              className="h-8 w-44 text-xs"
              placeholder="new preset name"
              value={newName}
              onChange={(event) => setNewName(event.target.value)}
            />
            <Button size="sm" outlined disabled={!newName.trim() || !!draft.presets[newName.trim()]} onClick={addPreset}>Add preset</Button>
          </div>

          <div className="text-xs text-text-secondary">
            Default: <span className="font-mono">{draft.default_preset}</span>
          </div>

          <div className="space-y-2">
            <div className="text-display text-xs font-medium tracking-wider">Reference models</div>
            {preset.reference_models.map((slot, index) => (
              <div
                key={`${selected}-${slot.provider}-${slot.model}-${index}`}
                className={cn(
                  "flex items-center gap-3 rounded-xl border border-border/50 bg-muted/20 px-4 py-2.5",
                  slot.enabled === false && "opacity-60"
                )}
              >
                <Switch
                  checked={slot.enabled !== false}
                  onCheckedChange={(checked) =>
                    updateSelectedPreset((prev) => ({
                      ...prev,
                      reference_models: prev.reference_models.map((s, i) =>
                        i === index ? { ...s, enabled: checked === true } : s
                      ),
                    }))
                  }
                />
                <div className="min-w-0 flex-1 truncate font-mono text-xs text-text-secondary">{slotLabel(slot)}</div>
                <Button size="sm" outlined onClick={() => setPicker({ kind: "reference", index })}>Change</Button>
                <Button size="sm" ghost disabled={preset.reference_models.length <= 1} onClick={() => updateSelectedPreset((prev) => ({ ...prev, reference_models: prev.reference_models.filter((_, i) => i !== index) }))}>Remove</Button>
              </div>
            ))}
            <Button size="sm" outlined onClick={() => updateSelectedPreset((prev) => ({ ...prev, reference_models: [...prev.reference_models, { ...prev.aggregator, enabled: true }] }))}>Add reference model</Button>
          </div>

          <div className="space-y-2">
            <div className="text-display text-xs font-medium tracking-wider">Aggregator</div>
            <div className="flex items-center gap-3 rounded-xl border border-border/50 bg-muted/20 px-4 py-2.5">
              <div className="min-w-0 flex-1 truncate font-mono text-xs text-text-secondary">{slotLabel(preset.aggregator)}</div>
              <Button size="sm" outlined onClick={() => setPicker({ kind: "aggregator" })}>Change</Button>
            </div>
          </div>

          {error && <div className="text-xs text-destructive">{error}</div>}
        </div>
        <footer className="shrink-0 flex justify-end gap-2 px-6 py-3.5 border-t border-border bg-muted/20">
          <Button ghost onClick={onClose} disabled={busy}>Cancel</Button>
          <Button onClick={() => void save()} disabled={busy}>{busy ? "Saving…" : "Save"}</Button>
        </footer>
      </div>
      {picker && (
        <ModelPickerDialog
          key={`moa-picker-${refreshKey}-${selected}-${picker.kind}-${picker.kind === "reference" ? picker.index : "agg"}`}
          loader={api.getModelOptions}
          alwaysGlobal
          title="Select MoA Model"
          onApply={async ({ provider, model, reasoningEffort }) => {
            if ((provider || "").toLowerCase() === "moa") {
              setError("MoA presets can't reference or aggregate the Mixture of Agents provider (no recursive MoA).");
              return;
            }
            setError(null);
            updateSelectedPreset((prev) => {
              const effort = reasoningEffort ? { reasoning_effort: reasoningEffort } : {};
              if (picker.kind === "aggregator") return { ...prev, aggregator: { ...prev.aggregator, provider, model, ...effort } };
              return {
                ...prev,
                reference_models: prev.reference_models.map((slot, i) => i === picker.index ? { ...slot, provider, model, ...effort } : slot),
              };
            });
          }}
          onClose={() => setPicker(null)}
        />
      )}
    </div>,
    document.body,
  );
}

function ModelSettingsPanel({
  aux,
  refreshKey,
  onSaved,
}: {
  aux: AuxiliaryModelsResponse | null;
  refreshKey: number;
  onSaved(): void;
}) {
  const [auxModalOpen, setAuxModalOpen] = useState(false);
  const [moaModalOpen, setMoaModalOpen] = useState(false);
  const [moa, setMoa] = useState<MoaConfigResponse | null>(null);
  const [picker, setPicker] = useState<PickerTarget | null>(null);
  const [pendingReloadModel, setPendingReloadModel] = useState<string | null>(
    null,
  );

  const mainProv = aux?.main.provider ?? "";
  const mainModel = aux?.main.model ?? "";

  useEffect(() => {
    api.getMoaModels().then(setMoa).catch(() => setMoa(null));
  }, [refreshKey]);

  const applyAssignment = async ({
    scope,
    task,
    provider,
    model,
    confirmExpensiveModel,
    reasoningEffort,
  }: {
    confirmExpensiveModel?: boolean;
    reasoningEffort?: string;
    scope: "main" | "auxiliary";
    task: string;
    provider: string;
    model: string;
  }) => {
    const result = await api.setModelAssignment({
      confirm_expensive_model: confirmExpensiveModel,
      reasoning_effort: reasoningEffort,
      scope,
      task,
      provider,
      model,
    });
    if (!result.confirm_required) onSaved();
    return result;
  };

  // Count how many aux tasks have overrides
  const auxOverrideCount = aux?.tasks.filter(
    (a) => a.provider && a.provider !== "auto",
  ).length ?? 0;

  return (
    <section className="flex min-w-0 max-w-full flex-col gap-3">
      <div className="boltz-model-section-head">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="boltz-stat-ico is-purple h-8 w-8 rounded-xl">
            <Settings2 className="h-4 w-4" />
          </span>
          <h3 className="text-sm font-bold tracking-tight text-foreground">
            Model Routing
          </h3>
        </div>
        <span className="boltz-model-scope-pill">applies to new sessions</span>
      </div>

      <div className="boltz-model-settings-grid">
        <div className="boltz-model-slot is-primary">
          <div className="min-w-0 flex-1 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="boltz-stat-ico is-purple h-8 w-8 rounded-xl">
                  <Star className="h-4 w-4" />
                </span>
                <span className="text-xs font-bold tracking-wide text-foreground">
                  Main model
                </span>
              </div>
              <Badge tone="success" className="text-[10px]">primary</Badge>
            </div>
            <div className="boltz-model-slot-well">
              <span className="font-mono text-[10px] uppercase tracking-wider text-text-tertiary">
                {mainProv || "provider unset"}
              </span>
              <span className="font-mono text-xs font-semibold text-foreground truncate">
                {mainModel || "(unset)"}
              </span>
            </div>
          </div>
          <div className="flex items-center justify-end">
            <Button
              size="sm"
              onClick={() => setPicker({ kind: "main" })}
              className="w-full sm:w-auto text-xs"
            >
              Change
            </Button>
          </div>
        </div>

        <div className="boltz-model-slot">
          <div className="min-w-0 flex-1 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="boltz-stat-ico is-sky h-8 w-8 rounded-xl">
                  <Cpu className="h-4 w-4" />
                </span>
                <span className="text-xs font-bold tracking-wide text-foreground">
                  Auxiliary tasks
                </span>
              </div>
              <Badge tone={auxOverrideCount > 0 ? "success" : "secondary"} className="text-[10px]">
                {auxOverrideCount > 0 ? `${auxOverrideCount} custom` : "auto"}
              </Badge>
            </div>
            <div className="boltz-model-slot-well">
              <span className="font-mono text-[10px] uppercase tracking-wider text-text-tertiary">
                Task overrides
              </span>
              <span className="font-mono text-xs font-semibold text-foreground truncate">
                {auxOverrideCount > 0
                  ? `${auxOverrideCount} override${auxOverrideCount > 1 ? "s" : ""} · ${AUX_TASKS.length - auxOverrideCount} auto`
                  : `${AUX_TASKS.length} tasks · all auto`}
              </span>
            </div>
          </div>
          <div className="flex items-center justify-end">
            <Button
              size="sm"
              outlined
              onClick={() => setAuxModalOpen(true)}
              className="w-full sm:w-auto text-xs"
            >
              Configure
            </Button>
          </div>
        </div>

        <div className="boltz-model-slot">
          <div className="min-w-0 flex-1 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="boltz-stat-ico is-emerald h-8 w-8 rounded-xl">
                  <Brain className="h-4 w-4" />
                </span>
                <span className="text-xs font-bold tracking-wide text-foreground">
                  Mixture of Agents
                </span>
              </div>
              <Badge tone="outline" className="text-[10px]">
                {moa ? `${moa.reference_models.length} refs` : "pending"}
              </Badge>
            </div>
            <div className="boltz-model-slot-well">
              <span className="font-mono text-[10px] uppercase tracking-wider text-text-tertiary">
                Aggregator
              </span>
              <span className="font-mono text-xs font-semibold text-foreground truncate">
                {moa
                  ? `${moa.aggregator.provider}/${shortModelName(moa.aggregator.model)}`
                  : "not loaded"}
              </span>
            </div>
          </div>
          <div className="flex items-center justify-end">
            <Button
              size="sm"
              outlined
              onClick={() => setMoaModalOpen(true)}
              disabled={!moa}
              className="w-full sm:w-auto text-xs"
            >
              Configure
            </Button>
          </div>
        </div>
      </div>

      {picker && (
        <ModelPickerDialog
          key={`picker-${refreshKey}`}
          loader={api.getModelOptions}
          alwaysGlobal
          title="Set Main Model"
          reasoningEffort={aux?.main.reasoning_effort}
          onApply={async ({ provider, model, confirmExpensiveModel, reasoningEffort }) => {
            const result = await applyAssignment({
              confirmExpensiveModel,
              reasoningEffort,
              scope: "main",
              task: "",
              provider,
              model,
            });
            if (!result.confirm_required) {
              setPendingReloadModel(model.split("/").slice(-1)[0]);
            }
            return result;
          }}
          onClose={() => setPicker(null)}
        />
      )}

      {auxModalOpen && (
        <AuxiliaryTasksModal
          aux={aux}
          refreshKey={refreshKey}
          onSaved={onSaved}
          onClose={() => setAuxModalOpen(false)}
        />
      )}

      <ModelReloadConfirm
        model={pendingReloadModel}
        onCancel={() => setPendingReloadModel(null)}
      />
      {moaModalOpen && moa && (
        <MoaModelsModal
          config={moa}
          refreshKey={refreshKey}
          onSaved={(next) => {
            setMoa(next);
            onSaved();
          }}
          onClose={() => setMoaModalOpen(false)}
        />
      )}
    </section>
  );
}

/* ──────────────────────────────────────────────────────────────────── */
/*  Page                                                                */
/* ──────────────────────────────────────────────────────────────────── */

export default function ModelsPage() {
  const [days, setDays] = useState(30);
  const [data, setData] = useState<ModelsAnalyticsResponse | null>(null);
  const [aux, setAux] = useState<AuxiliaryModelsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saveKey, setSaveKey] = useState(0);
  // Gate the token/cost UI on `dashboard.show_token_analytics`.  See
  // sci_cli/config.py for the rationale: the numbers exclude auxiliary
  // calls and retries, so they're misleading next to provider billing.
  const [showTokens, setShowTokens] = useState(false);
  const { t } = useI18n();
  const { setAfterTitle, setEnd } = usePageHeader();

  useEffect(() => {
    api
      .getConfig()
      .then((cfg) => {
        const dash = (cfg?.dashboard ?? {}) as { show_token_analytics?: unknown };
        setShowTokens(dash.show_token_analytics === true);
      })
      .catch(() => {
        // Default to hidden on any failure — safer than showing wrong numbers.
        setShowTokens(false);
      });
  }, []);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    Promise.all([
      api.getModelsAnalytics(days),
      api.getAuxiliaryModels().catch(() => null),
    ])
      .then(([models, auxData]) => {
        setData(models);
        setAux(auxData);
      })
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, [days]);

  const refreshAux = useCallback(() => {
    api
      .getAuxiliaryModels()
      .then(setAux)
      .catch(() => {});
  }, []);

  const onAssigned = useCallback(() => {
    // Reload aux state after any assignment change.
    refreshAux();
    setSaveKey((k) => k + 1);
  }, [refreshAux]);

  useLayoutEffect(() => {
    // Period selector + refresh both live in afterTitle so the controls
    // sit immediately next to the page title instead of being pinned to
    // the far-right `end` slot. The active period is conveyed by the
    // filled (non-outlined) button — no redundant period badge.
    // setAfterTitle(
    //   <div className="flex flex-wrap items-center gap-1.5">
    //     {PERIODS.map((p) => (
    //       <button
    //         key={p.label}
    //         type="button"
    //         onClick={() => setDays(p.days)}
    //         className={cn("boltz-env-jump-pill uppercase", days === p.days && "is-active")}
    //       >
    //         {p.label}
    //       </button>
    //     ))}
    //     <Button
    //       type="button"
    //       ghost
    //       size="icon"
    //       className="text-muted-foreground hover:text-foreground"
    //       onClick={load}
    //       disabled={loading}
    //       aria-label={t.common.refresh}
    //     >
    //       {loading ? <Spinner /> : <RefreshCw />}
    //     </Button>
    //   </div>,
    // );
    setEnd(null);
    return () => {
      setAfterTitle(null);
      setEnd(null);
    };
  }, [days, loading, load, setAfterTitle, setEnd, t.common.refresh]);

  useEffect(() => {
    load();
  }, [load]);

  // Model assignments can change outside this page (config editor, chat
  // /model --global, CLI), so refetch them when the page regains focus.
  useEffect(() => {
    let last = 0;
    const onFocus = () => {
      if (document.visibilityState !== "visible") return;
      if (Date.now() - last < 1000) return;
      last = Date.now();
      refreshAux();
    };
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onFocus);
    return () => {
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onFocus);
    };
  }, [refreshAux]);

  const auxOverrideCount =
    aux?.tasks.filter((a) => a.provider && a.provider !== "auto").length ?? 0;

  return (
    <div className="boltz-models-page flex min-w-0 max-w-full flex-col gap-5">
      <PluginSlot name="models:top" />

      <div className="boltz-models-bar">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="boltz-stat-ico is-purple h-9 w-9 rounded-xl">
            <Cpu className="h-4 w-4" />
          </span>
          <div className="min-w-0">
            <div className="text-sm font-bold tracking-tight text-foreground truncate">
              Model Usage &amp; Routing
            </div>
            <div className="text-xs text-text-muted truncate">
              {aux?.main.model
                ? `Primary: ${shortModelName(aux.main.model)} · ${auxOverrideCount} auxiliary override${auxOverrideCount === 1 ? "" : "s"}`
                : "Inspect model telemetry and configure routing"}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="boltz-models-range" role="group" aria-label="Timeframe">
            {PERIODS.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => setDays(p.days)}
                className={cn(
                  "boltz-models-range-btn uppercase",
                  days === p.days && "is-active",
                )}
              >
                {p.label}
              </button>
            ))}
          </div>
          <Button
            type="button"
            outlined
            size="sm"
            onClick={load}
            disabled={loading}
            aria-label="Refresh models"
            prefix={loading ? <Spinner /> : <RefreshCw />}
          >
            {t.common.refresh}
          </Button>
        </div>
      </div>

      {data && (
        <StatGrid
          columns={showTokens ? 4 : 4}
          items={
            showTokens
              ? [
                  {
                    id: "models-used",
                    icon: Cpu,
                    tone: "purple",
                    label: t.models.modelsUsed,
                    value: data.totals.distinct_models,
                  },
                  {
                    id: "total-tokens",
                    icon: Zap,
                    tone: "sky",
                    label: t.analytics.totalTokens,
                    value: formatTokens(
                      data.totals.total_input + data.totals.total_output,
                    ),
                  },
                  {
                    id: "est-cost",
                    icon: DollarSign,
                    tone: "amber",
                    label: t.models.estimatedCost,
                    value: formatCost(data.totals.total_estimated_cost),
                  },
                  {
                    id: "total-sessions",
                    icon: MessageSquare,
                    tone: "emerald",
                    label: t.analytics.totalSessions,
                    value: data.totals.total_sessions,
                    valueClassName: "text-success",
                  },
                ]
              : [
                  {
                    id: "models-used",
                    icon: Cpu,
                    tone: "purple",
                    label: t.models.modelsUsed,
                    value: data.totals.distinct_models,
                  },
                  {
                    id: "total-sessions",
                    icon: MessageSquare,
                    tone: "emerald",
                    label: t.analytics.totalSessions,
                    value: data.totals.total_sessions,
                    valueClassName: "text-success",
                  },
                  {
                    id: "main-model",
                    icon: Star,
                    tone: "sky",
                    label: "Main model",
                    value: aux?.main.model ? shortModelName(aux.main.model) : "—",
                  },
                  {
                    id: "aux-overrides",
                    icon: Layers,
                    tone: "amber",
                    label: "Aux overrides",
                    value: auxOverrideCount,
                  },
                ]
          }
        />
      )}

      {data && !showTokens && (
        <p className="boltz-models-note">
          Token &amp; cost analytics are hidden because local counts exclude
          auxiliary calls and provider retries. Enable{" "}
          <span className="font-mono">dashboard.show_token_analytics</span> in{" "}
          <a href="/config" className="underline">
            Config
          </a>{" "}
          to show the local debug estimate anyway.
        </p>
      )}

      <ModelSettingsPanel
        aux={aux}
        refreshKey={saveKey}
        onSaved={onAssigned}
      />

      {loading && !data && (
        <div className="flex items-center justify-center py-24">
          <Spinner className="text-2xl text-primary" />
        </div>
      )}

      {error && (
        <Card>
          <CardContent className="py-6">
            <p className="text-sm text-destructive text-center">{error}</p>
          </CardContent>
        </Card>
      )}

      {data && (
        <>
          {data.models.length > 0 ? (
            <div className="grid min-w-0 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {data.models.map((m, i) => (
                <ModelCard
                  key={`${m.model}:${m.provider}`}
                  entry={m}
                  rank={i + 1}
                  main={aux?.main ?? null}
                  aux={aux?.tasks ?? []}
                  onAssigned={onAssigned}
                  showTokens={showTokens}
                />
              ))}
            </div>
          ) : (
            <Card>
              <CardContent className="py-12">
                <div className="flex flex-col items-center text-muted-foreground">
                  <Cpu className="h-8 w-8 mb-3 opacity-40" />
                  <p className="text-sm font-medium">{t.models.noModelsData}</p>
                  <p className="text-xs mt-1 text-text-tertiary">
                    {t.models.startSession}
                  </p>
                </div>
              </CardContent>
            </Card>
          )}
        </>
      )}

      <PluginSlot name="models:bottom" />
    </div>
  );
}
