/** Conversation navigation for native browser chat. Session selection updates
 * ?resume; the owning ChatPage resumes it through the scoped gateway. */

import { Button } from "@sci/ui/ui/components/button";
import { ListItem } from "@sci/ui/ui/components/list-item";
import { Spinner } from "@sci/ui/ui/components/spinner";
import { Input } from "@sci/ui/ui/components/input";
import { AlertCircle, MessageSquarePlus, Pin, RefreshCw, Search, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";

import { ChatSessionActions } from "@/components/ChatSessionActions";
import { useI18n } from "@/i18n";
import { api, type SessionInfo } from "@/lib/api";
import { rememberSession } from "@/components/chat/useWebChat";
import { cn, timeAgo } from "@/lib/utils";

const SESSION_LIMIT = 30;
interface ChatSessionListProps {
  /** Active resume target (the conversation currently shown). */
  activeSessionId: string | null;
  /** Management profile from the dashboard switcher — scopes the listing. */
  profile?: string;
  className?: string;
  refreshKey?: number;
  /** Optional callback fired after a row is picked (e.g. close mobile sheet). */
  onPicked?: () => void;
  /**
   * Starts a fresh chat. ChatPage supplies its `startFreshDashboardChat`,
   * which clears `?resume` AND bumps the reconnect nonce so a brand-new conversation
   * spawns even when the user is already on an unsaved fresh session. When
   * omitted, we fall back to clearing the resume param ourselves.
   */
  onNewChat?: () => void;
}

function rowLabel(session: SessionInfo, untitled: string): string {
  const title = session.title?.trim();
  if (title && title !== "Untitled") return title;
  const preview = session.preview?.trim();
  if (preview) return preview;
  return untitled;
}

export function ChatSessionList({
  activeSessionId,
  profile,
  className,
  refreshKey,
  onPicked,
  onNewChat,
}: ChatSessionListProps) {
  const { t } = useI18n();
  const [, setSearchParams] = useSearchParams();
  const [sessions, setSessions] = useState<SessionInfo[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState("");
  const searchButton = useRef<HTMLButtonElement>(null);
  // Bumped to force a refetch (after switching, on Refresh, on mount).
  const [reloadNonce, setReloadNonce] = useState(0);

  // `profile` is read inside the fetch; it's part of the scope key so a
  // profile switch refetches. The empty-string fallback keeps the dep
  // stable when no profile is selected (default profile).
  const scopeKey = profile ?? "";

  // Monotonic request token: only the most recent fetch is allowed to
  // commit state, so a fast profile switch (or Refresh spam) can't land a
  // stale list out of order.
  const reqRef = useRef(0);

  const load = useCallback(() => {
    const myReq = ++reqRef.current;
    setLoading(true);
    setError(null);
    (query.trim()
      ? api.searchSessions(query.trim(), scopeKey, { scope: "titles", limit: SESSION_LIMIT }).then(res => ({ sessions: res.results }))
      : api.getSessions(SESSION_LIMIT, 0, scopeKey, "recent"))
      .then((res) => {
        if (reqRef.current !== myReq) return;
        setSessions(res.sessions);
      })
      .catch((e: Error) => {
        if (reqRef.current !== myReq) return;
        setError(e.message || "failed to load sessions");
      })
      .finally(() => {
        if (reqRef.current === myReq) setLoading(false);
      });
  }, [scopeKey, query]);

  useEffect(() => {
    const timer = setTimeout(load, query.trim() ? 250 : 0);
    return () => { clearTimeout(timer); reqRef.current += 1; };
    // `reloadNonce` is a manual refetch trigger (Refresh button / row pick).
  }, [load, reloadNonce, refreshKey, query]);

  const reload = useCallback(() => setReloadNonce((n) => n + 1), []);

  // Picking a row sets `/chat?resume=<id>`. Re-picking the row already in
  // the conversation is a no-op (avoids a needless resume).
  const pick = useCallback(
    (id: string) => {
      onPicked?.();
      if (id === activeSessionId) return;
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set("resume", id);
          return next;
        },
        { replace: false },
      );
    },
    [activeSessionId, onPicked, setSearchParams],
  );

  // "New chat" prefers ChatPage's robust handler (clears resume + forces a
  // fresh session even from an already-fresh session). Fallback: clear the
  // resume param ourselves, which creates a fresh conversation whenever one was being
  // resumed. Session management (delete/rename/export) lives on the Sessions
  // page; this panel only switches and starts conversations.
  const startNew = useCallback(() => {
    onPicked?.();
    if (onNewChat) {
      onNewChat();
      return;
    }
    rememberSession("default", "");
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.set("profile", "default");
        next.delete("resume");
        return next;
      },
      { replace: false },
    );
  }, [onNewChat, onPicked, setSearchParams]);

  const content = useMemo(() => {
    if (loading && sessions === null) {
      return (
        <div className="flex items-center justify-center gap-2 px-2 py-6 text-xs text-text-secondary">
          <Spinner /> {t.common.loading}
        </div>
      );
    }
    if (error) {
      return (
        <div className="flex flex-col items-start gap-2 px-2 py-4 text-xs">
          <div className="flex items-start gap-2 text-destructive">
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span className="wrap-break-word">{error}</span>
          </div>
          <Button size="sm" outlined onClick={reload} prefix={<RefreshCw />}>
            {t.common.retry}
          </Button>
        </div>
      );
    }
    if (!sessions || sessions.length === 0) {
      return (
        <div className="px-2 py-6 text-center text-xs text-text-secondary">
          {query.trim() ? t.common.noResults : t.sessions.noSessions}
        </div>
      );
    }
    // Search is ranked before pagination by the backend; pins and recency must
    // not move weaker name matches ahead of exact/prefix matches.
    const visibleSessions = query.trim() ? sessions : [...sessions].sort((left, right) =>
      Number(Boolean(right.pinned)) - Number(Boolean(left.pinned))
      || right.last_active - left.last_active,
    );
    return (
      <div className="flex flex-col gap-1">
        {visibleSessions.map((s) => {
          const isActive = s.id === activeSessionId;
          return (
            <div className="chat-session-row" key={s.id}>
              <ListItem
                onClick={() => pick(s.id)}
                aria-current={isActive ? "true" : undefined}
                className={cn(
                  "sd-row flex-col items-start gap-0.5 rounded-[10px] px-2.5 py-2 pr-10",
                  "normal-case tracking-normal border transition-colors",
                  isActive
                    ? "sd-row is-focused text-[var(--boltz-text)]"
                    : "border-transparent text-[var(--boltz-text-secondary)] hover:bg-[var(--boltz-surface-alt)] hover:text-[var(--boltz-text)]",
                )}
              >
                <span className="w-full truncate text-[12.5px] font-semibold">
                  {rowLabel(s, t.sessions.untitledSession)}
                </span>
                {Boolean(s.pinned) && <Pin className="chat-session-pinned-icon" aria-label="Pinned conversation" />}
                <span className="sd-meta flex w-full items-center gap-1.5 text-[10.5px] text-[var(--boltz-text-muted)]">
                  <span>{timeAgo(s.last_active)}</span>
                  {s.message_count > 0 && <><span aria-hidden>·</span><span>{s.message_count} msgs</span></>}
                  {s.source && s.source !== "cli" && <><span aria-hidden>·</span><span className="truncate">{s.source}</span></>}
                </span>
              </ListItem>
              <ChatSessionActions
                session={s}
                profile={profile}
                onUpdated={(updates) => setSessions((previous) => previous?.map((row) => row.id === s.id ? { ...row, ...updates } : row) ?? previous)}
                onRemoved={() => {
                  setSessions((previous) => previous?.filter((row) => row.id !== s.id) ?? previous);
                  if (s.id === activeSessionId) {
                    rememberSession(profile || "default", "");
                    startNew();
                  }
                }}
                onForked={(id) => {
                  onPicked?.();
                  setSearchParams((previous) => {
                    const next = new URLSearchParams(previous);
                    next.set("resume", id);
                    return next;
                  }, { replace: false });
                }}
              />
            </div>
          );
        })}
      </div>
    );
  }, [activeSessionId, error, loading, pick, reload, sessions, t, query, onPicked, profile, setSearchParams]);

  return (
    <aside
      className={cn(
        "flex h-full w-full min-w-0 shrink-0 flex-col overflow-hidden gap-2",
        className,
      )}
    >
      <div className="sd-head flex items-center justify-between gap-2 px-1">
        <span className="font-mono-ui text-[11px] font-semibold uppercase tracking-[0.12em] text-[var(--boltz-text-muted)]">
          {t.sessions.title}
        </span>
        <div className="ml-auto flex items-center gap-1">
        <button ref={searchButton} type="button" aria-label="Search chats" title="Search chats by name or ID"
          aria-expanded={searchOpen} aria-controls="chat-name-search"
          className="rounded-md p-1 text-[var(--boltz-text-muted)] hover:bg-[var(--boltz-purple-tint)] hover:text-[var(--boltz-text)]"
          onClick={() => { setSearchOpen(open => !open); setQuery(""); }}><Search size={13} /></button>
        <button
          type="button"
          onClick={reload}
          aria-label={t.common.refresh}
          title={t.common.refresh}
          className="sd-ref rounded-md p-1 text-[var(--boltz-text-muted)] hover:bg-[var(--boltz-purple-tint)] hover:text-[var(--boltz-text)]"
        >
          <RefreshCw size={13} className={cn(loading && "animate-spin")} />
        </button>
        </div>
      </div>
      {searchOpen && <div className="flex items-center gap-1" id="chat-name-search">
        <Input autoFocus type="search" value={query} aria-label="Chat name" placeholder="Search chat names…"
          onChange={event => setQuery(event.target.value)}
          onKeyDown={event => { if (event.key === "Escape") { setSearchOpen(false); setQuery(""); searchButton.current?.focus(); } }} />
        <button type="button" aria-label="Close chat search" title="Close search" className="p-1 text-[var(--boltz-text-muted)] hover:text-[var(--boltz-text)]"
          onClick={() => { setSearchOpen(false); setQuery(""); searchButton.current?.focus(); }}><X size={14} /></button>
      </div>}

      <button
        type="button"
        onClick={startNew}
        className="sd-new"
      >
        <MessageSquarePlus size={14} />
        <span>{t.sessions.newChat}</span>
      </button>

      <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden pr-0.5 pb-1">
        {content}
      </div>
    </aside>
  );
}
