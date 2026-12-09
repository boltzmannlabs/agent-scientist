import { useContext, useEffect, useState, type ReactNode } from "react";
import { useNavigate } from "react-router";
import {
  FileCode2,
  FileSpreadsheet,
  FileText,
  FlaskConical,
  FolderOpen,
  History,
  Hexagon,
  Mail,
  Orbit,
  User,
} from "lucide-react";
import { api, fetchJSON, type ManagedFileEntry, type SessionInfo } from "@/lib/api";
import {
  BOLTZ_AUTH_UPDATED_EVENT,
  type BoltzmannAuthUpdatedDetail,
} from "@/lib/boltzmann-usage-footer";
import { timeAgo, cn } from "@/lib/utils";
import { BrandEntranceContext } from "../brand-entrance-context";
import AnimatedB from "./AnimatedB";

interface BoltzmannAccountStatus {
  authorized: boolean;
  verified: boolean;
  message: string;
  email?: string;
  credits?: number | null;
  frozen_credits?: number | null;
}

interface ChatLaunchpadBentoProps {
  profile: string;
  onSuggestion: (text: string) => void;
  onOpenSession?: (sessionId: string) => void;
}

interface ChatLaunchpadProps extends ChatLaunchpadBentoProps {
  composer: ReactNode;
}

const COMMAND_PILLS = [
  { cmd: "/plan", label: "Protocol mode" },
  { cmd: "/side", label: "Branch hypothesis" },
  { cmd: "/goal", label: "Autonomous loop" },
  { cmd: "/compact", label: "Compress context" },
] as const;

function formatBytes(size: number | null): string {
  if (size === null) return "DIR";
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

function fileExtension(name: string, isDir: boolean): string {
  if (isDir) return "DIR";
  const idx = name.lastIndexOf(".");
  if (idx < 0 || idx === name.length - 1) return "FILE";
  return name.slice(idx + 1).toUpperCase();
}

function FileRowIcon({ name, isDir }: { name: string; isDir: boolean }) {
  const ext = fileExtension(name, isDir);
  if (isDir) return <FolderOpen className="h-3.5 w-3.5" />;
  if (ext === "CSV" || ext === "TSV") return <FileSpreadsheet className="h-3.5 w-3.5" />;
  if (ext === "PY" || ext === "TS" || ext === "JS" || ext === "SMI" || ext === "SDF") {
    return <FileCode2 className="h-3.5 w-3.5" />;
  }
  return <FileText className="h-3.5 w-3.5" />;
}

export function ChatLaunchpadHero() {
  const entering = useContext(BrandEntranceContext);

  return (
    <div className="boltz-hero-split">
      <div className="boltz-hero-copy">
        <h1 className="boltz-lp-title">
          Hypothesis to <em className="boltz-hl-text">validated discovery</em>, in one continuous loop.
        </h1>
        <p className="boltz-lp-sub">
          Synthesize peer-reviewed literature, inspect molecular and omics datasets, run verifiable code, and orchestrate autonomous scientific workflows.
        </p>
      </div>

      <div className="boltz-hero-orbit">
        <div className="boltz-lp-halo" aria-hidden="true" />
        <div className="boltz-orbit-mark">
          <AnimatedB key={entering ? "entering" : "banner"} size={176} />
        </div>
      </div>
    </div>
  );
}

export function ChatLaunchpadBento({
  profile,
  onSuggestion,
  onOpenSession,
}: ChatLaunchpadBentoProps) {
  const navigate = useNavigate();
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [files, setFiles] = useState<ManagedFileEntry[]>([]);
  const [account, setAccount] = useState<BoltzmannAccountStatus | null>(null);

  useEffect(() => {
    let active = true;
    const scopeProfile = profile || "default";

    api
      .getSessions(3, 0, scopeProfile, "recent")
      .then((res) => {
        if (active && Array.isArray(res?.sessions)) {
          setSessions(res.sessions.slice(0, 3));
        }
      })
      .catch(() => {});

    api
      .listFiles(undefined, { profile: scopeProfile })
      .then((res) => {
        if (active && Array.isArray(res?.entries)) {
          const visible = res.entries.filter((entry) => !entry.name.startsWith("."));
          const sorted = [...visible].sort(
            (a, b) => Number(a.is_directory) - Number(b.is_directory),
          );
          setFiles(sorted.slice(0, 3));
        }
      })
      .catch(() => {});

    fetchJSON<BoltzmannAccountStatus>(
      `/api/plugins/boltzmann/status?profile=${encodeURIComponent(scopeProfile)}`,
    )
      .then((val) => {
        if (!active || !val) return;
        setAccount(val);
        if (val.authorized && !val.verified && val.credits == null) {
          fetchJSON<BoltzmannAccountStatus>(
            `/api/plugins/boltzmann/status?profile=${encodeURIComponent(scopeProfile)}&verify=true`,
          )
            .then((verifiedVal) => {
              if (active && verifiedVal) setAccount(verifiedVal);
            })
            .catch(() => {});
        }
      })
      .catch(() => {});

    const onAuthUpdated = (event: Event) => {
      const detail = (event as CustomEvent<BoltzmannAuthUpdatedDetail>).detail;
      if (!detail || (detail.profile && detail.profile !== scopeProfile)) return;
      setAccount({
        authorized: detail.authorized,
        verified: detail.verified ?? false,
        message: detail.message ?? "",
        email: detail.email,
        credits: detail.credits,
        frozen_credits: detail.frozen_credits,
      });
    };
    window.addEventListener(BOLTZ_AUTH_UPDATED_EVENT, onAuthUpdated);

    return () => {
      active = false;
      window.removeEventListener(BOLTZ_AUTH_UPDATED_EVENT, onAuthUpdated);
    };
  }, [profile]);

  const openSession = (id: string) => {
    if (onOpenSession) {
      onOpenSession(id);
      return;
    }
    navigate(`/chat?resume=${encodeURIComponent(id)}`);
  };

  const credits = account?.credits;
  const hasCredits = typeof credits === "number" && Number.isFinite(credits);

  return (
    <>
      <div className="boltz-cmd-pills">
        {COMMAND_PILLS.map((pill) => (
          <button
            key={pill.cmd}
            type="button"
            className="boltz-cmd-pill"
            onClick={() => onSuggestion(`${pill.cmd} `)}
          >
            <code>{pill.cmd}</code>
            <span>{pill.label}</span>
          </button>
        ))}
      </div>

      <div className="boltz-bento-strip">
        <div className="boltz-bento-card">
          <div className="boltz-bento-head">
            <span className="boltz-bento-title">
              <History className="h-3 w-3" />
              RECENT SESSIONS
            </span>
            <button
              type="button"
              className="boltz-bento-tag"
              onClick={() => navigate("/sessions")}
            >
              View all ↗
            </button>
          </div>

          <div className="boltz-bento-list">
            {sessions.length > 0 ? (
              sessions.map((s, idx) => {
                const label =
                  (s.title?.trim() && s.title !== "Untitled" ? s.title : s.preview?.trim()) ||
                  "Untitled session";
                return (
                  <button
                    key={s.id}
                    type="button"
                    className={cn("boltz-bento-row", idx === 0 && "is-first")}
                    onClick={() => openSession(s.id)}
                  >
                    <span className={cn("boltz-row-ico", idx === 0 && "is-accent")}>
                      {idx === 0 ? (
                        <Hexagon className="h-3 w-3" />
                      ) : idx === 1 ? (
                        <Orbit className="h-3 w-3" />
                      ) : (
                        <FlaskConical className="h-3 w-3" />
                      )}
                    </span>
                    <span className="boltz-b-main">{label}</span>
                    <span className="boltz-b-meta">
                      {timeAgo(s.last_active)} · {s.message_count}m
                    </span>
                  </button>
                );
              })
            ) : (
              <div className="py-3 text-xs text-[var(--boltz-text-muted)]">
                No recent sessions yet. Start a new research thread above.
              </div>
            )}
          </div>
        </div>

        <div className="boltz-bento-card">
          <div className="boltz-bento-head">
            <span className="boltz-bento-title">
              <FolderOpen className="h-3 w-3" />
              WORKSPACE FILES
            </span>
            <button
              type="button"
              className="boltz-bento-tag"
              onClick={() => navigate("/files")}
            >
              Browse files ↗
            </button>
          </div>

          <div className="boltz-bento-list">
            {files.length > 0 ? (
              files.map((file) => {
                const ext = fileExtension(file.name, file.is_directory);
                const isHighlight = ext === "CSV" || ext === "SMI" || ext === "PDB";
                return (
                  <button
                    key={file.path}
                    type="button"
                    className="boltz-bento-row"
                    onClick={() => navigate("/files")}
                  >
                    <span className={cn("boltz-row-ico", isHighlight && "is-accent")}>
                      <FileRowIcon name={file.name} isDir={file.is_directory} />
                    </span>
                    <span className="boltz-b-main">{file.name}</span>
                    <span className="boltz-b-meta">
                      {formatBytes(file.size)} · {ext}
                    </span>
                  </button>
                );
              })
            ) : (
              <div className="py-3 text-xs text-[var(--boltz-text-muted)]">
                Workspace directory is empty. Upload or generate artifacts in Files.
              </div>
            )}
          </div>
        </div>

        <div className="boltz-bento-card">
          <div className="boltz-bento-head">
            <span className="boltz-bento-title">
              <User className="h-3 w-3" />
              ACCOUNT &amp; CREDITS
            </span>
            <button
              type="button"
              className="boltz-bento-tag"
              onClick={() => navigate("/science")}
            >
              {account?.authorized ? "Manage ↗" : "+ Connect ↗"}
            </button>
          </div>

          <div className="boltz-acct-strip">
            <span className="boltz-acct-ico">
              <Mail className="h-3 w-3" />
            </span>
            <span className="boltz-acct-email">
              {account?.email || (profile || "default")}
            </span>
            <span className="boltz-acct-pro">
              {account?.verified ? "Verified" : account?.authorized ? "Linked" : "Not linked"}
            </span>
          </div>

          <div className="boltz-cred-box">
            <div className="boltz-cred-head">
              <div className="boltz-cred-balance">
                <strong>
                  {hasCredits
                    ? credits.toLocaleString(undefined, { maximumFractionDigits: 2 })
                    : "—"}
                </strong>
                <span>credits</span>
              </div>
              <span className="boltz-cred-usd">
                {account?.frozen_credits != null && account.frozen_credits > 0
                  ? `${account.frozen_credits.toLocaleString()} frozen`
                  : account?.authorized
                    ? "Active"
                    : "Not connected"}
              </span>
            </div>
          </div>

          <div className="boltz-bento-foot">
            {account?.message || `Profile: ${profile || "default"}`}
          </div>
        </div>
      </div>

      <p className="chat-footnote">
        Agent Scientist can make mistakes. Verify critical equations, assays, and sources.
      </p>
    </>
  );
}

export function ChatLaunchpad({
  profile,
  composer,
  onSuggestion,
  onOpenSession,
}: ChatLaunchpadProps) {
  return (
    <div className="boltz-launchpad">
      <div className="boltz-hero-card">
        <ChatLaunchpadHero />
        {composer}
      </div>
      <ChatLaunchpadBento
        profile={profile}
        onSuggestion={onSuggestion}
        onOpenSession={onOpenSession}
      />
    </div>
  );
}
