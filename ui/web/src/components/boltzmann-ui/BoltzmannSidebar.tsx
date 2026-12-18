import {
  useEffect,
  useMemo,
  useState,
  type FocusEvent,
  type MouseEvent,
  type RefObject,
} from "react";
import { createPortal } from "react-dom";
import { Link, NavLink, useNavigate } from "react-router";
import {
  ChevronsLeft,
  ChevronsRight,
  Download,
  Moon,
  RotateCw,
  Sun,
  X,
} from "lucide-react";
import { Button } from "@sci/ui/ui/components/button";
import { ConfirmDialog } from "@sci/ui/ui/components/confirm-dialog";
import { Spinner } from "@sci/ui/ui/components/spinner";
import { AuthWidget } from "@/components/AuthWidget";
import { ProfileSwitcher } from "@/components/ProfileSwitcher";
import { gatewayLine } from "@/components/SidebarStatusStrip";
import { useSystemActions } from "@/contexts/useSystemActions";
import type { SystemAction } from "@/contexts/system-actions-context";
import { useI18n } from "@/i18n";
import type { Translations } from "@/i18n/types";
import { api, type StatusResponse, type UpdateCheckResponse } from "@/lib/api";
import { SCI_UPDATE_FINISHED_EVENT } from "@/lib/distribution-api";
import { sharedGatewayProfiles, sharedGatewayRestartDescription } from "@/lib/shared-gateway";
import { cn } from "@/lib/utils";
import { PluginSlot } from "@/plugins";
import { useTheme } from "@/themes";
import { BoltzmannHexLogo } from "./BoltzmannHexLogo";
import { groupCoreNavItems, type ShellNavItem } from "./navGroups";
import { SidebarCreditsCard } from "./SidebarCreditsCard";
import { SidebarNavIcon, SidebarNavIconStyles } from "./SidebarNavIcons";

function triggerNewChat() {
  if (typeof window !== "undefined") {
    (window as { __boltzNewChatRequested?: boolean }).__boltzNewChatRequested = true;
    window.dispatchEvent(new Event("boltz:new-chat"));
  }
}

interface BoltzmannSidebarProps {
  collapsed: boolean;
  isDesktopCollapsed: boolean;
  mobileOpen: boolean;
  onToggleCollapsed: () => void;
  onCloseMobile: () => void;
  coreItems: ShellNavItem[];
  pluginItems: ShellNavItem[];
  status: StatusResponse | null;
  tooltipWarmRef: RefObject<number>;
}

export function BoltzmannSidebar({
  collapsed,
  isDesktopCollapsed,
  mobileOpen,
  onToggleCollapsed,
  onCloseMobile,
  coreItems,
  pluginItems,
  status,
  tooltipWarmRef,
}: BoltzmannSidebarProps) {
  const { t } = useI18n();
  const { colorMode, setColorMode } = useTheme();
  const groupedCore = useMemo(() => groupCoreNavItems(coreItems), [coreItems]);

  return (
    <aside
      id="app-sidebar"
      aria-label={t.app.navigation}
      className={cn(
        "boltz-sidebar",
        isDesktopCollapsed && "is-collapsed",
        mobileOpen && "is-mobile-open",
      )}
      style={{
        background: "var(--component-sidebar-background, var(--boltz-sidebar-bg))",
        clipPath: "var(--component-sidebar-clip-path)",
        borderImage: "var(--component-sidebar-border-image)",
      }}
    >
      <SidebarNavIconStyles />
      <div className="boltz-sb-header">
        <div className={cn("boltz-sb-brand", isDesktopCollapsed && "lg:hidden")}>
          <div className="boltz-sb-emblem">
            <BoltzmannHexLogo />
          </div>
          <div className="boltz-sb-brand-copy">
            <span className="boltz-sb-title">{t.app.brand}</span>
            <span className="boltz-sb-sub">Boltzmann · Sci</span>
          </div>
        </div>

        {isDesktopCollapsed && (
          <Link
            to="/chat"
            onClick={triggerNewChat}
            className="boltz-sb-collapsed-logo boltz-desktop-only"
            aria-label={t.app.brand}
            title={t.app.brand}
          >
            <BoltzmannHexLogo />
          </Link>
        )}

        <Button
          ghost
          size="icon"
          onClick={onCloseMobile}
          aria-label={t.app.closeNavigation}
          className="boltz-sb-collapse boltz-mobile-only"
        >
          <X className="h-3.5 w-3.5" />
        </Button>
      </div>

      <nav className="boltz-sb-nav" aria-label={t.app.navigation}>
        <div className={cn("shrink-0", isDesktopCollapsed && "lg:hidden")}>
          <SidebarCreditsCard onNavigate={onCloseMobile} />
        </div>
        {groupedCore.map((group) => (
          <div className="boltz-nav-grp" key={group.id} role="group" aria-label={group.title}>
            {!isDesktopCollapsed && (
              <div className="boltz-nav-grp-title">{group.title}</div>
            )}
            {group.items.map((item) => (
              <SidebarNavLink
                key={item.path}
                item={item}
                collapsed={isDesktopCollapsed}
                closeMobile={onCloseMobile}
                t={t}
                tooltipWarmRef={tooltipWarmRef}
              />
            ))}
          </div>
        ))}

        {pluginItems.length > 0 && (
          <div
            aria-labelledby="sci-sidebar-plugin-nav-heading"
            className="boltz-nav-grp"
            role="group"
          >
            {!isDesktopCollapsed && (
              <div className="boltz-nav-grp-title" id="sci-sidebar-plugin-nav-heading">
                {t.app.pluginNavSection}
              </div>
            )}
            {pluginItems.map((item) => (
              <SidebarNavLink
                key={item.path}
                item={item}
                collapsed={isDesktopCollapsed}
                closeMobile={onCloseMobile}
                t={t}
                tooltipWarmRef={tooltipWarmRef}
              />
            ))}
          </div>
        )}
      </nav>

      <SidebarGatewayDock
        collapsed={isDesktopCollapsed}
        onNavigate={onCloseMobile}
        status={status}
        tooltipWarmRef={tooltipWarmRef}
      />

      <div className={cn("shrink-0", isDesktopCollapsed && "lg:hidden")}>
        <ProfileSwitcher collapsed={isDesktopCollapsed} onNavigate={onCloseMobile} />
      </div>

      <div className={cn("shrink-0", isDesktopCollapsed && "lg:hidden")}>
        <AuthWidget />
      </div>

      <div
        className={cn(
          "boltz-sb-bottom",
          isDesktopCollapsed && "lg:flex-col lg:items-center lg:gap-2 lg:py-2",
        )}
      >
        <div
          className={cn(
            "boltz-sb-mini-toggles",
            isDesktopCollapsed && "lg:flex-col",
          )}
        >
          <div className="boltz-theme-switch" role="group" aria-label="Theme mode">
            <button
              type="button"
              className={cn("boltz-theme-opt", colorMode === "dark" && "is-on")}
              title="Dark Mode"
              aria-label="Dark Mode"
              aria-pressed={colorMode === "dark"}
              onClick={() => setColorMode("dark")}
            >
              <Moon className="h-2.5 w-2.5" />
            </button>
            <button
              type="button"
              className={cn("boltz-theme-opt", colorMode === "light" && "is-on")}
              title="Light Mode"
              aria-label="Light Mode"
              aria-pressed={colorMode === "light"}
              onClick={() => setColorMode("light")}
            >
              <Sun className="h-2.5 w-2.5" />
            </button>
          </div>

          <PluginSlot name="header-right" />
        </div>

        {!isDesktopCollapsed && (
          <span className="boltz-foot-meta">
            <span className="truncate">
              Boltzmann Labs{status?.version != null ? ` · v${status.version}` : ""}
            </span>
          </span>
        )}

        <button
          type="button"
          onClick={onToggleCollapsed}
          aria-label={collapsed ? t.common.expand : t.common.collapse}
          title={collapsed ? t.common.expand : t.common.collapse}
          className="boltz-sb-collapse boltz-desktop-only"
        >
          {collapsed ? (
            <ChevronsRight className="h-3.5 w-3.5" />
          ) : (
            <ChevronsLeft className="h-3.5 w-3.5" />
          )}
        </button>
      </div>
    </aside>
  );
}

function SidebarNavLink({
  closeMobile,
  collapsed,
  item,
  tooltipWarmRef,
  t,
}: {
  closeMobile: () => void;
  collapsed: boolean;
  item: ShellNavItem;
  t: Translations;
  tooltipWarmRef: RefObject<number>;
}) {
  const { path, label, labelKey, icon: Icon, iconName } = item;
  const [hovered, setHovered] = useState(false);
  const [tooltipAnchor, setTooltipAnchor] = useState<HTMLElement | null>(null);
  const [clickTick, setClickTick] = useState(0);

  const navLabel = labelKey
    ? ((t.app.nav as Record<string, string>)[labelKey] ?? label)
    : label;

  const showTooltip = (event: MouseEvent<HTMLElement> | FocusEvent<HTMLElement>) => {
    setHovered(true);
    setTooltipAnchor(event.currentTarget);
  };
  const hideTooltip = () => {
    setHovered(false);
    setTooltipAnchor(null);
  };

  return (
    <div
      onMouseEnter={collapsed ? showTooltip : undefined}
      onMouseLeave={collapsed ? hideTooltip : undefined}
    >
      <NavLink
        to={path}
        end={path === "/sessions"}
        onClick={() => {
          setClickTick((n) => n + 1);
          if (path === "/chat") triggerNewChat();
          closeMobile();
        }}
        aria-label={collapsed ? navLabel : undefined}
        onFocus={collapsed ? showTooltip : undefined}
        onBlur={collapsed ? hideTooltip : undefined}
        data-nav={path.slice(1) || "chat"}
        className={({ isActive }) =>
          cn("boltz-nav-row", isActive && "is-active")
        }
      >
        {({ isActive }) => (
          <>
            <span className="boltz-nav-ico">
              <SidebarNavIcon
                path={path}
                iconName={iconName}
                animTick={clickTick}
                fallbackIcon={Icon}
              />
            </span>

            {!collapsed && <span className="boltz-nav-lbl">{navLabel}</span>}

            {isActive && !collapsed && (
              <span className="boltz-nav-edge-shine" aria-hidden="true" />
            )}
          </>
        )}
      </NavLink>

      {collapsed && hovered && tooltipAnchor && (
        <SidebarTooltip anchor={tooltipAnchor} label={navLabel} warmRef={tooltipWarmRef} />
      )}
    </div>
  );
}

function SidebarGatewayDock({
  collapsed,
  onNavigate,
  status,
  tooltipWarmRef,
}: {
  collapsed: boolean;
  onNavigate: () => void;
  status: StatusResponse | null;
  tooltipWarmRef: RefObject<number>;
}) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const { activeAction, isBusy, isRunning, pendingAction, runAction, statusMessage } =
    useSystemActions();
  const sharedGateway = sharedGatewayProfiles(status);
  const [restartConfirmOpen, setRestartConfirmOpen] = useState(false);
  const [updateConfirmOpen, setUpdateConfirmOpen] = useState(false);
  const [updateConfirmInfo, setUpdateConfirmInfo] =
    useState<UpdateCheckResponse | null>(null);
  const [updateConfirmChecking, setUpdateConfirmChecking] = useState(false);
  const [sidebarUpdateInfo, setSidebarUpdateInfo] =
    useState<UpdateCheckResponse | null>(null);

  const restartBusy =
    pendingAction === "restart" || (activeAction === "restart" && isRunning);
  const updateBusy =
    pendingAction === "update" || (activeAction === "update" && isRunning);
  const canUpdateSci =
    sidebarUpdateInfo?.can_apply === true &&
    (sidebarUpdateInfo.update_available || sidebarUpdateInfo.updating === true || updateBusy);

  useEffect(() => {
    let cancelled = false;
    const refreshCheck = () => {
      if (typeof api.checkSciUpdate !== "function") return;
      api
        .checkSciUpdate(false)
        .then((info) => {
          if (!cancelled) setSidebarUpdateInfo(info);
        })
        .catch(() => {
          if (!cancelled) setSidebarUpdateInfo(null);
        });
    };
    refreshCheck();
    window.addEventListener(SCI_UPDATE_FINISHED_EVENT, refreshCheck);
    return () => {
      cancelled = true;
      window.removeEventListener(SCI_UPDATE_FINISHED_EVENT, refreshCheck);
    };
  }, []);

  useEffect(() => {
    if (!updateConfirmOpen) {
      return;
    }
    let cancelled = false;
    const loadConfirmInfo = async () => {
      setUpdateConfirmChecking(true);
      try {
        const info = await api.checkSciUpdate(false);
        if (!cancelled) setUpdateConfirmInfo(info);
      } catch {
        if (!cancelled) setUpdateConfirmInfo(null);
      } finally {
        if (!cancelled) setUpdateConfirmChecking(false);
      }
    };
    void loadConfirmInfo();
    return () => {
      cancelled = true;
    };
  }, [updateConfirmOpen]);

  const updateConfirmDescription = useMemo(() => {
    const cmd = updateConfirmInfo?.update_command || "sci update";
    if (updateConfirmInfo?.behind && updateConfirmInfo.behind > 0) {
      const n = updateConfirmInfo.behind;
      return `This will run '${cmd}' and pull ${n} new commit${n === 1 ? "" : "s"}. Restart Agent Scientist after the update finishes to use the new release.`;
    }
    return (
      t.status.updateSciConfirmMessage ??
      `This will run '${cmd}' in the background. Restart Agent Scientist after the update finishes to use the new release.`
    );
  }, [t.status.updateSciConfirmMessage, updateConfirmInfo]);

  const handleClick = (action: SystemAction) => {
    if (isBusy) return;
    if (action === "restart") {
      setRestartConfirmOpen(true);
      return;
    }
    if (action === "update") {
      setUpdateConfirmOpen(true);
      return;
    }
    void runAction(action);
    navigate("/sessions");
    onNavigate();
  };

  const confirmRestart = () => {
    setRestartConfirmOpen(false);
    void runAction("restart");
    onNavigate();
  };

  const confirmUpdate = () => {
    setUpdateConfirmOpen(false);
    void runAction("update");
    navigate("/system");
    onNavigate();
  };

  const gw = status ? gatewayLine(status, t) : null;
  const gwLabel = restartBusy
    ? "Restarting…"
    : gw
      ? gw.label
      : t.common.loading;
  const gwClass = restartBusy
    ? "is-warn"
    : !gw
      ? "is-muted"
      : gw.tone === "text-success"
        ? ""
        : gw.tone === "text-warning"
          ? "is-warn"
          : gw.tone === "text-destructive"
            ? "is-err"
            : "is-muted";
  const gwTooltip =
    status?.gateway_running && status.gateway_pid != null
      ? `${t.status.gateway} ${gwLabel} (PID ${status.gateway_pid}) — open System`
      : `${t.status.gateway} ${gwLabel} — open System`;

  return (
    <>
      {collapsed ? (
        <div className="flex flex-col items-center gap-2 py-2 border-t border-[var(--boltz-border)]">
          <GatewayDot collapsed={collapsed} status={status} tooltipWarmRef={tooltipWarmRef} />
          <button
            type="button"
            onClick={() => handleClick("restart")}
            disabled={isBusy && !restartBusy}
            aria-label={t.status.restartGateway}
            title={t.status.restartGateway}
            className="boltz-sb-collapse"
          >
            {restartBusy ? <Spinner className="h-3 w-3" /> : <RotateCw className="h-3 w-3" />}
          </button>
          {canUpdateSci ? (
            <button
              type="button"
              onClick={() => handleClick("update")}
              disabled={isBusy && !updateBusy}
              aria-label={t.status.updateSci}
              title={t.status.updateSci}
              className={cn("boltz-sb-collapse", sidebarUpdateInfo?.update_available && "is-update")}
            >
              {updateBusy ? <Spinner className="h-3 w-3" /> : <Download className="h-3 w-3" />}
            </button>
          ) : sidebarUpdateInfo?.update_available ? (
            <Link
              to="/system"
              onClick={onNavigate}
              aria-label={
                sidebarUpdateInfo.behind && sidebarUpdateInfo.behind > 0
                  ? `Update available (${sidebarUpdateInfo.behind} behind)`
                  : "Update available"
              }
              title={
                sidebarUpdateInfo.behind && sidebarUpdateInfo.behind > 0
                  ? `${sidebarUpdateInfo.behind} behind · ${sidebarUpdateInfo.update_command || "sci update"}`
                  : "Update available"
              }
              className="boltz-sb-collapse is-update"
            >
              <Download className="h-3 w-3" />
            </Link>
          ) : null}
        </div>
      ) : (
        <div className="boltz-sb-dock">
          <Link
            to="/system"
            title={gwTooltip}
            onClick={onNavigate}
            className="boltz-sb-dock-top"
          >
            <span className={cn("boltz-sys-gw", gwClass)}>
              <span className="boltz-gw-dot" />
              {`${t.status.gateway} · ${gwLabel}`}
            </span>
            <span className="boltz-dock-sess">
              {status ? `${status.active_sessions} sess` : "—"}
            </span>
          </Link>

          {sidebarUpdateInfo?.update_available && (
            <Link
              to="/system"
              onClick={onNavigate}
              className="boltz-sb-update"
              title={sidebarUpdateInfo.message || undefined}
            >
              <span className="flex min-w-0 items-center gap-1.5 truncate">
                <Download className="h-3 w-3 shrink-0" />
                <span className="truncate">
                  {sidebarUpdateInfo.behind && sidebarUpdateInfo.behind > 0
                    ? `${sidebarUpdateInfo.behind} commit${sidebarUpdateInfo.behind === 1 ? "" : "s"} behind`
                    : "Update available"}
                </span>
              </span>
              <span className="boltz-sb-update-cmd">
                {sidebarUpdateInfo.update_command || "sci update"}
              </span>
            </Link>
          )}

          <div
            className={cn(
              "boltz-sb-dock-actions",
              !canUpdateSci && "!grid-cols-1",
            )}
          >
            <button
              type="button"
              className="boltz-dock-btn"
              title={t.status.restartGateway}
              disabled={isBusy && !restartBusy}
              aria-busy={restartBusy}
              onClick={() => handleClick("restart")}
            >
              {restartBusy ? (
                <Spinner className="h-3 w-3 shrink-0" />
              ) : (
                <RotateCw className="h-3 w-3 shrink-0" />
              )}
              <span>
                {activeAction === "restart" && isRunning && statusMessage
                  ? statusMessage
                  : "Restart"}
              </span>
            </button>

            {canUpdateSci && (
              <button
                type="button"
                className={cn(
                  "boltz-dock-btn min-w-0",
                  sidebarUpdateInfo?.update_available && "is-update",
                )}
                title={t.status.updateSci}
                disabled={isBusy && !updateBusy}
                aria-busy={updateBusy}
                onClick={() => handleClick("update")}
              >
                {updateBusy ? (
                  <Spinner className="h-3 w-3 shrink-0" />
                ) : (
                  <Download className="h-3 w-3 shrink-0" />
                )}
                <span className="truncate">
                  {activeAction === "update" && isRunning && statusMessage
                    ? statusMessage
                    : t.status.updateSci}
                </span>
              </button>
            )}
          </div>
        </div>
      )}

      <ConfirmDialog
        cancelLabel={t.common.cancel}
        confirmLabel={sharedGateway ? "Restart all" : t.status.restartGateway}
        description={
          sharedGateway
            ? sharedGatewayRestartDescription(sharedGateway)
            : (t.status.restartGatewayConfirmMessage ??
              "This restarts the Sci gateway process. Connected channels and active sessions will reconnect afterward.")
        }
        loading={pendingAction === "restart"}
        onCancel={() => setRestartConfirmOpen(false)}
        onConfirm={confirmRestart}
        open={restartConfirmOpen}
        title={
          sharedGateway
            ? "Restart the shared gateway?"
            : (t.status.restartGatewayConfirmTitle ?? `${t.status.restartGateway}?`)
        }
      />

      <ConfirmDialog
        cancelLabel={t.common.cancel}
        confirmLabel={t.status.updateSciConfirmNow ?? "Update now"}
        description={
          updateConfirmChecking ? t.common.loading : updateConfirmDescription
        }
        loading={pendingAction === "update" || updateConfirmChecking}
        onCancel={() => setUpdateConfirmOpen(false)}
        onConfirm={confirmUpdate}
        open={updateConfirmOpen}
        title={t.status.updateSciConfirmTitle ?? `${t.status.updateSci}?`}
      />
    </>
  );
}

function GatewayDot({
  collapsed,
  status,
  tooltipWarmRef,
}: {
  collapsed: boolean;
  status: StatusResponse | null;
  tooltipWarmRef: RefObject<number>;
}) {
  const { t } = useI18n();
  const [hovered, setHovered] = useState(false);
  const [tooltipAnchor, setTooltipAnchor] = useState<HTMLElement | null>(null);

  const toneToColor: Record<string, string> = {
    "text-success": "bg-emerald-500",
    "text-warning": "bg-amber-400",
    "text-destructive": "bg-rose-500",
    "text-muted-foreground": "bg-zinc-500",
  };

  let color = "bg-zinc-500";
  let label = t.status.gateway;
  if (status) {
    const gw = gatewayLine(status, t);
    color = toneToColor[gw.tone] ?? "bg-zinc-500";
    label = `${t.status.gateway} ${gw.label}`;
  }

  return (
    <div
      className="hidden lg:flex py-1"
      role="status"
      aria-label={label}
      tabIndex={collapsed ? 0 : -1}
      onMouseEnter={(e) => {
        setHovered(true);
        setTooltipAnchor(e.currentTarget);
      }}
      onMouseLeave={() => {
        setHovered(false);
        setTooltipAnchor(null);
      }}
    >
      <span aria-hidden className={cn("h-2 w-2 rounded-full", color)} />
      {collapsed && hovered && tooltipAnchor && (
        <SidebarTooltip anchor={tooltipAnchor} label={label} warmRef={tooltipWarmRef} />
      )}
    </div>
  );
}

function SidebarTooltip({
  anchor,
  label,
  warmRef,
}: {
  anchor: HTMLElement;
  label: string;
  warmRef?: RefObject<number>;
}) {
  const rect = anchor.getBoundingClientRect();
  const sidebar = document.getElementById("app-sidebar");
  const sidebarRight = sidebar?.getBoundingClientRect().right ?? rect.right;
  const [isWarm, setIsWarm] = useState(false);

  useEffect(() => {
    if (!warmRef) {
      setIsWarm(false);
      return;
    }
    const now = Date.now();
    setIsWarm(now - warmRef.current < 300);
    warmRef.current = now;
    return () => {
      if (warmRef) warmRef.current = Date.now();
    };
  }, [warmRef]);

  return createPortal(
    <span
      className="fixed z-[100] pointer-events-none px-2.5 py-1 rounded-md border border-[var(--boltz-border)] bg-[var(--boltz-surface)] text-[var(--boltz-text)] shadow-lg text-xs font-medium"
      style={{
        top: rect.top + rect.height / 2,
        left: sidebarRight + 8,
        transform: "translateY(-50%)",
        opacity: isWarm ? 1 : undefined,
        animation: isWarm ? "none" : "sidebar-tooltip-in 120ms ease-out",
      }}
    >
      {label}
    </span>,
    document.body,
  );
}
