import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useNavigate, useSearchParams } from "react-router";
import {
  ArrowLeft,
  Check,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  FlaskConical,
  Pencil,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import type { SessionInfo, SessionSearchResult } from "@/lib/api";
import { shouldRefreshSessions } from "@/lib/session-refresh";
import { readStoredWorkspace } from "@/lib/chat-workspaces";
import { timeAgo } from "@/lib/utils";
import { Button } from "@sci/ui/ui/components/button";
import { Badge } from "@sci/ui/ui/components/badge";
import { Input } from "@sci/ui/ui/components/input";
import { Spinner } from "@sci/ui/ui/components/spinner";
import { Toast } from "@sci/ui/ui/components/toast";
import { DeleteConfirmDialog } from "@/components/DeleteConfirmDialog";
import { useConfirmDelete } from "@sci/ui/hooks/use-confirm-delete";
import { useToast } from "@sci/ui/hooks/use-toast";
import { useI18n } from "@/i18n";
import { useProfileScope } from "@/contexts/useProfileScope";
import { PluginSlot } from "@/plugins";
import { ChatConversation } from "@/pages/ChatPage";
import { BoltzmannHexLogo } from "@/components/boltzmann-ui/BoltzmannHexLogo";
import { readChatSession, rememberSession } from "@/components/chat/useWebChat";

const PAGE_SIZE = 20;

function SnippetHighlight({ snippet }: { snippet: string }) {
  const parts: React.ReactNode[] = [];
  const regex = />>>(.*?)<<</g;
  let last = 0;
  let match: RegExpExecArray | null;
  let i = 0;
  while ((match = regex.exec(snippet)) !== null) {
    if (match.index > last) {
      parts.push(snippet.slice(last, match.index));
    }
    parts.push(
      <mark key={i++} className="bg-warning/30 text-warning px-0.5">
        {match[1]}
      </mark>,
    );
    last = regex.lastIndex;
  }
  if (last < snippet.length) {
    parts.push(snippet.slice(last));
  }
  return (
    <p className="font-mondwest normal-case mt-0.5 min-w-0 max-w-full truncate text-xs text-text-secondary">
      {parts}
    </p>
  );
}

interface SessionSidebarRowProps {
  session: SessionInfo;
  snippet?: string;
  isActive: boolean;
  onSelect: () => void;
  onRename: (id: string, title: string) => Promise<void>;
  onDelete: () => void;
}

function SessionSidebarRow({
  session,
  snippet,
  isActive,
  onSelect,
  onRename,
  onDelete,
}: SessionSidebarRowProps) {
  const [renaming, setRenaming] = useState(false);
  const [renameValue, setRenameValue] = useState(session.title ?? "");
  const [renameSaving, setRenameSaving] = useState(false);
  const { t } = useI18n();
  const hasTitle = Boolean(session.title && session.title !== "Untitled");

  const submitRename = async () => {
    const value = renameValue.trim();
    if (!value || value === session.title) {
      setRenaming(false);
      return;
    }
    setRenameSaving(true);
    try {
      await onRename(session.id, value);
      setRenaming(false);
    } finally {
      setRenameSaving(false);
    }
  };

  return (
    <div className={`boltz-sess-nav-item ${isActive ? "is-active" : ""}`}>
      <div className="boltz-sess-nav-hit" onClick={onSelect}>
        <div className="boltz-sess-nav-ico" aria-hidden="true">
          <FlaskConical className="h-3.5 w-3.5" />
        </div>

        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <div className="flex min-w-0 items-center gap-1.5">
            {renaming ? (
              <div
                className="flex min-w-0 flex-1 items-center gap-1"
                onClick={(e) => e.stopPropagation()}
              >
                <Input
                  autoFocus
                  value={renameValue}
                  onChange={(e) => setRenameValue(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") void submitRename();
                    else if (e.key === "Escape") setRenaming(false);
                  }}
                  placeholder="Session title"
                  className="h-7 min-w-0 flex-1 py-0 text-xs"
                  disabled={renameSaving}
                />
                <Button
                  ghost
                  size="icon"
                  className="h-6 w-6 text-muted-foreground hover:text-success"
                  aria-label="Save title"
                  title="Save title"
                  disabled={renameSaving}
                  onClick={() => void submitRename()}
                >
                  {renameSaving ? <Spinner className="text-xs" /> : <Check />}
                </Button>
                <Button
                  ghost
                  size="icon"
                  className="h-6 w-6 text-muted-foreground hover:text-foreground"
                  aria-label="Cancel rename"
                  title="Cancel rename"
                  disabled={renameSaving}
                  onClick={() => setRenaming(false)}
                >
                  <X />
                </Button>
              </div>
            ) : (
              <>
                <span
                  className={`min-w-0 flex-1 truncate text-[13.5px] leading-snug ${
                    hasTitle
                      ? "font-semibold text-foreground"
                      : "font-medium italic text-muted-foreground"
                  }`}
                >
                  {hasTitle
                    ? session.title
                    : session.preview
                      ? session.preview.slice(0, 60)
                      : t.sessions.untitledSession}
                </span>
                {session.is_active && (
                  <span
                    className="inline-block h-2 w-2 shrink-0 animate-pulse rounded-full bg-success"
                    title={t.common.live}
                  />
                )}
              </>
            )}
          </div>

          <div className="flex min-w-0 items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-1.5 text-[11px] text-muted-foreground truncate">
              <span className="shrink-0 font-mono-ui">{timeAgo(session.last_active)}</span>
              <span aria-hidden="true">·</span>
              <span className="shrink-0 tabular-nums">
                {session.message_count} {t.common.msgs}
              </span>
            </div>

            {!renaming && (
              <div className="boltz-sess-nav-actions">
                <Button
                  ghost
                  size="icon"
                  className="h-6 w-6 text-muted-foreground hover:text-foreground"
                  aria-label="Rename session"
                  title="Rename session"
                  onClick={(e) => {
                    e.stopPropagation();
                    setRenameValue(hasTitle ? session.title! : "");
                    setRenaming(true);
                  }}
                >
                  <Pencil className="h-3 w-3" />
                </Button>
                <Button
                  ghost
                  destructive
                  size="icon"
                  className="h-6 w-6"
                  aria-label={t.sessions.deleteSession}
                  title={t.sessions.deleteSession}
                  onClick={(e) => {
                    e.stopPropagation();
                    onDelete();
                  }}
                >
                  <Trash2 className="h-3 w-3" />
                </Button>
              </div>
            )}
          </div>

          {snippet && (
            <div className="mt-0.5 rounded-lg border border-warning/25 bg-warning/[0.08] px-2 py-1">
              <SnippetHighlight snippet={snippet} />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function SessionsPagination({
  onPageChange,
  page,
  total,
}: {
  onPageChange: (page: number) => void;
  page: number;
  total: number;
}) {
  const { t } = useI18n();
  const pageCount = Math.ceil(total / PAGE_SIZE);

  return (
    <div className="flex items-center justify-between gap-2">
      <Button
        outlined
        size="icon"
        disabled={page === 0}
        onClick={() => onPageChange(page - 1)}
        aria-label={t.sessions.previousPage}
      >
        <ChevronLeft />
      </Button>
      <span className="px-2 text-xs text-muted-foreground tabular-nums">
        {t.common.page} {page + 1} {t.common.of} {pageCount}
      </span>
      <Button
        outlined
        size="icon"
        disabled={(page + 1) * PAGE_SIZE >= total}
        onClick={() => onPageChange(page + 1)}
        aria-label={t.sessions.nextPage}
      >
        <ChevronRight />
      </Button>
    </div>
  );
}

export default function SessionsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedSession =
    searchParams.get("session") || searchParams.get("resume") || null;

  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [searchResults, setSearchResults] = useState<SessionSearchResult[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(
    requestedSession,
  );
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobilePaneOpen, setMobilePaneOpen] = useState(
    Boolean(requestedSession),
  );

  useEffect(() => {
    if (!requestedSession) return;
    setActiveSessionId(requestedSession);
    setMobilePaneOpen(true);
  }, [requestedSession]);

  const debounceRef = useRef<ReturnType<typeof setTimeout>>(null);
  const searchRequestRef = useRef(0);
  const sessionsRequestRef = useRef(0);
  const newestSeenRef = useRef<string | null>(null);
  const pageRef = useRef(page);

  const { toast, showToast } = useToast();
  const { t } = useI18n();
  const navigate = useNavigate();
  const { currentProfile } = useProfileScope();

  const loadSessions = useCallback((p: number, silent = false) => {
    const requestId = silent
      ? sessionsRequestRef.current
      : sessionsRequestRef.current + 1;
    if (!silent) sessionsRequestRef.current = requestId;
    if (!silent) setLoading(true);
    api
      .getSessions(PAGE_SIZE, p * PAGE_SIZE)
      .then((resp) => {
        if (requestId !== sessionsRequestRef.current) return;
        setSessions(resp.sessions);
        setTotal(resp.total);
      })
      .catch(() => {})
      .finally(() => {
        if (requestId !== sessionsRequestRef.current) return;
        if (!silent) setLoading(false);
      });
  }, []);

  const clearSearch = useCallback(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    searchRequestRef.current += 1;
    setSearch("");
    setSearchResults(null);
    setSearching(false);
    loadSessions(pageRef.current);
  }, [loadSessions]);

  useEffect(() => {
    pageRef.current = page;
  }, [page]);

  useEffect(() => {
    let cancelled = false;
    queueMicrotask(() => {
      if (cancelled) return;
      loadSessions(page);
    });
    return () => {
      cancelled = true;
    };
  }, [loadSessions, page]);

  useEffect(() => {
    let cancelled = false;
    const pollNewest = () => {
      api
        .getSessions(10, 0)
        .then((r) => {
          if (cancelled) return;
          const newest = r.sessions[0]?.id ?? null;
          if (shouldRefreshSessions(newestSeenRef.current, newest)) {
            loadSessions(pageRef.current, true);
          }
          newestSeenRef.current = newest;
        })
        .catch(() => {});
    };
    pollNewest();
    const id = setInterval(pollNewest, 5000);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [loadSessions]);

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    const requestId = ++searchRequestRef.current;

    if (!search.trim()) {
      setSearchResults(null);
      setSearching(false);
      return;
    }

    debounceRef.current = setTimeout(() => {
      setSearching(true);
      api
        .searchSessions(search.trim())
        .then((resp) => {
          if (requestId === searchRequestRef.current) {
            setSearchResults(resp.results);
          }
        })
        .catch(() => {
          if (requestId === searchRequestRef.current) setSearchResults(null);
        })
        .finally(() => {
          if (requestId === searchRequestRef.current) setSearching(false);
        });
    }, 300);

    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [search]);

  const rowProfile = useCallback(
    (id: string) => (searchResults ?? sessions).find((s) => s.id === id)?.profile,
    [searchResults, sessions],
  );

  const sessionDelete = useConfirmDelete({
    onDelete: useCallback(
      async (id: string) => {
        try {
          const owner = rowProfile(id);
          await api.deleteSession(id, owner);
          const storageProfile = owner || currentProfile || "default";
          if (readChatSession(storageProfile) === id) {
            rememberSession(storageProfile, "");
          }
          setActiveSessionId((prev) => (prev === id ? null : prev));
          setSessions((prev) => prev.filter((s) => s.id !== id));
          setSearchResults((prev) =>
            prev ? prev.filter((s) => s.id !== id) : prev,
          );
          setTotal((prev) => Math.max(0, prev - 1));
          showToast(t.sessions.sessionDeleted, "success");
        } catch (err) {
          const message =
            err instanceof Error && err.message
              ? err.message
              : t.sessions.failedToDelete;
          showToast(message, "error");
          throw new Error(message);
        }
      },
      [
        currentProfile,
        rowProfile,
        showToast,
        t.sessions.sessionDeleted,
        t.sessions.failedToDelete,
      ],
    ),
  });

  const handleRename = useCallback(
    async (id: string, title: string) => {
      try {
        await api.renameSession(id, title, rowProfile(id));
        setSessions((prev) =>
          prev.map((s) => (s.id === id ? { ...s, title } : s)),
        );
        setSearchResults((prev) =>
          prev ? prev.map((s) => (s.id === id ? { ...s, title } : s)) : prev,
        );
        showToast("Session renamed", "success");
      } catch (err) {
        const message =
          err instanceof Error && err.message
            ? err.message
            : "Failed to rename session";
        showToast(message, "error");
      }
    },
    [rowProfile, showToast],
  );

  const pendingSession = sessionDelete.pendingId
    ? ((searchResults ?? sessions).find((s) => s.id === sessionDelete.pendingId) ?? null)
    : null;

  const snippetMap = useMemo(() => {
    const map = new Map<string, string>();
    if (searchResults) {
      for (const r of searchResults) {
        map.set(r.session_id, r.snippet);
        map.set(r.id, r.snippet);
      }
    }
    return map;
  }, [searchResults]);

  const filtered = searchResults ?? sessions;
  const isSearching = Boolean(search.trim());
  const showPagination = !isSearching && total > PAGE_SIZE;

  const activeSession = useMemo(() => {
    if (filtered.length === 0) return null;
    if (activeSessionId) {
      const match = filtered.find((s) => s.id === activeSessionId);
      if (match) return match;
    }
    return filtered[0] ?? null;
  }, [activeSessionId, filtered]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <Spinner className="text-2xl text-primary" />
      </div>
    );
  }

  return (
    <div className="boltz-sessions">
      <PluginSlot name="sessions:top" />
      <Toast toast={toast} />

      <DeleteConfirmDialog
        open={sessionDelete.isOpen}
        onCancel={sessionDelete.cancel}
        onConfirm={sessionDelete.confirm}
        title={t.sessions.confirmDeleteTitle}
        description={
          pendingSession?.title && pendingSession.title !== "Untitled"
            ? `"${pendingSession.title}" — ${t.sessions.confirmDeleteMessage}`
            : t.sessions.confirmDeleteMessage
        }
        loading={sessionDelete.isDeleting}
      />

      {filtered.length === 0 && !isSearching ? (
        <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
          <FlaskConical className="h-8 w-8 mb-3 opacity-40" />
          <p className="text-sm font-medium">
            {t.sessions.noSessions}
          </p>
          <p className="text-xs mt-1 text-text-tertiary">
            {t.sessions.startConversation}
          </p>
        </div>
      ) : (
        <div
          className={`boltz-sess-workspace${
            mobilePaneOpen && activeSession ? " is-mobile-chat" : ""
          }${sidebarCollapsed ? " is-sidebar-collapsed" : ""}`}
        >
          <aside
            className={`boltz-sess-sidebar${
              sidebarCollapsed ? " is-collapsed" : ""
            }`}
            aria-label={t.sessions.history}
          >
            <div className="boltz-sess-sidebar-head">
              {sidebarCollapsed ? (
                <button
                  type="button"
                  onClick={() => setSidebarCollapsed(false)}
                  className="boltz-sess-collapsed-logo"
                  aria-label="Expand chats sidebar"
                  title="Expand chats sidebar"
                >
                  <BoltzmannHexLogo />
                </button>
              ) : (
                <>
                  <div className="flex items-center justify-between gap-2">
                    <span className="boltz-sess-sidebar-title">
                      <FlaskConical className="h-3.5 w-3.5" />
                      Chats
                    </span>
                    <Badge tone="secondary" className="text-[11px] tabular-nums">
                      {filtered.length}
                    </Badge>
                  </div>

                  <div className="relative min-w-0 w-full">
                    {searching ? (
                      <Spinner className="absolute left-2.5 top-1/2 -translate-y-1/2 text-[0.875rem] text-primary" />
                    ) : (
                      <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
                    )}
                    <Input
                      placeholder={t.sessions.searchPlaceholder}
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      className="h-8 py-0 pr-7 pl-8 text-xs leading-none"
                    />
                    {search && (
                      <Button
                        ghost
                        size="icon"
                        className="absolute right-1.5 top-1/2 h-6 w-6 -translate-y-1/2 rounded-full text-muted-foreground transition-colors hover:bg-primary/10 hover:text-primary"
                        onClick={clearSearch}
                        aria-label="Clear search"
                        title="Clear search"
                      >
                        <X className="h-3.5 w-3.5" />
                      </Button>
                    )}
                  </div>
                </>
              )}
            </div>

            <div className="boltz-sess-sidebar-list">
              {filtered.length === 0 ? (
                !sidebarCollapsed && (
                  <div className="flex flex-col items-center gap-2 px-3 py-8 text-center text-muted-foreground">
                    <p className="text-xs font-medium">{t.sessions.noMatch}</p>
                    <Button outlined size="xs" type="button" onClick={clearSearch}>
                      Clear search
                    </Button>
                  </div>
                )
              ) : sidebarCollapsed
                ? filtered.map((s) => {
                    const label =
                      (s.title && s.title !== "Untitled"
                        ? s.title
                        : s.preview?.slice(0, 60)) || t.sessions.untitledSession;
                    return (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => {
                          setActiveSessionId(s.id);
                          setSearchParams((prev) => {
                            const next = new URLSearchParams(prev);
                            next.set("session", s.id);
                            next.delete("resume");
                            return next;
                          }, { replace: true });
                          setMobilePaneOpen(true);
                        }}
                        aria-label={label}
                        title={label}
                        className={`boltz-sess-nav-mini${
                          activeSession?.id === s.id ? " is-active" : ""
                        }`}
                      >
                        <FlaskConical className="h-3.5 w-3.5" />
                      </button>
                    );
                  })
                : filtered.map((s) => (
                    <SessionSidebarRow
                      key={s.id}
                      session={s}
                      snippet={snippetMap.get(s.id)}
                      isActive={activeSession?.id === s.id}
                      onSelect={() => {
                        setActiveSessionId(s.id);
                        setSearchParams((prev) => {
                          const next = new URLSearchParams(prev);
                          next.set("session", s.id);
                          next.delete("resume");
                          return next;
                        }, { replace: true });
                        setMobilePaneOpen(true);
                      }}
                      onRename={handleRename}
                      onDelete={() => sessionDelete.requestDelete(s.id)}
                    />
                  ))}
            </div>

            <div className="boltz-sess-sidebar-foot">
              {!sidebarCollapsed && showPagination ? (
                <div className="min-w-0 flex-1">
                  <SessionsPagination
                    page={page}
                    total={total}
                    onPageChange={setPage}
                  />
                </div>
              ) : (
                !sidebarCollapsed && (
                  <span className="text-[11px] text-muted-foreground font-mono-ui">
                    {filtered.length} {filtered.length === 1 ? "chat" : "chats"}
                  </span>
                )
              )}

              <button
                type="button"
                onClick={() => setSidebarCollapsed((c) => !c)}
                aria-label={sidebarCollapsed ? t.common.expand : t.common.collapse}
                title={sidebarCollapsed ? "Open chats sidebar" : "Close chats sidebar"}
                className="boltz-sb-collapse boltz-sess-collapse"
              >
                {sidebarCollapsed ? (
                  <ChevronsRight className="h-3.5 w-3.5" />
                ) : (
                  <ChevronsLeft className="h-3.5 w-3.5" />
                )}
              </button>
            </div>
          </aside>

          <section className="boltz-sess-chat-pane" aria-label="Session chat">
            <div className="boltz-sess-mobile-bar">
              <Button
                outlined
                size="xs"
                className="shrink-0 gap-1"
                onClick={() => setMobilePaneOpen(false)}
                aria-label="Back to chats"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Chats
              </Button>
              {activeSession && (
                <span className="min-w-0 truncate text-xs font-medium text-muted-foreground">
                  {activeSession.title && activeSession.title !== "Untitled"
                    ? activeSession.title
                    : t.sessions.untitledSession}
                </span>
              )}
            </div>

            {activeSession ? (
              <ChatConversation
                key={`${activeSession.profile || currentProfile}:${activeSession.id}`}
                active
                profile={activeSession.profile || currentProfile}
                resume={activeSession.id}
                workspace={readStoredWorkspace(activeSession.profile || currentProfile)}
                onNew={() => navigate("/chat")}
              />
            ) : isSearching ? (
              <div className="boltz-sess-chat-empty">
                <FlaskConical className="h-7 w-7 opacity-40" />
                <p className="text-sm font-medium text-foreground">{t.sessions.noMatch}</p>
                <Button outlined size="sm" type="button" onClick={clearSearch}>
                  Back to all chats
                </Button>
              </div>
            ) : (
              <div className="boltz-sess-chat-empty">
                <FlaskConical className="h-7 w-7 opacity-40" />
                <p className="text-sm font-medium text-foreground">Select a session</p>
              </div>
            )}
          </section>
        </div>
      )}

      <PluginSlot name="sessions:bottom" />
    </div>
  );
}
