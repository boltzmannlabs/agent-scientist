import { useContext, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  CheckCircle2,
  Compass,
  ExternalLink,
  Eye,
  EyeOff,
  FlaskConical,
  KeyRound,
  Search,
  ShieldCheck,
  Wrench,
  X,
} from "lucide-react";
import { ProfileContext } from "@/contexts/profile-context";
import { fetchJSON } from "@/lib/api";
import { BOLTZ_AUTH_UPDATED_EVENT, type BoltzmannAuthUpdatedDetail } from "@/lib/boltzmann-usage-footer";
import { BoltzmannHexLogo } from "./BoltzmannHexLogo";
import { StatGrid, type StatCardItem } from "./StatGrid";

interface WorkspaceTool {
  name: string;
  module: string;
  domain: string;
  status: string;
}

interface WorkspaceCatalog {
  tools: WorkspaceTool[];
  authorized: boolean;
}

interface WorkspaceAccount {
  available?: boolean;
  details?: string[];
}

export function ScientificWorkspace() {
  const { profile, currentProfile } = useContext(ProfileContext);
  const scopeProfile = profile || currentProfile || "default";
  const [query, setQuery] = useState("");
  const [activeDomain, setActiveDomain] = useState("All");
  const [catalog, setCatalog] = useState<WorkspaceCatalog>({
    tools: [],
    authorized: false,
  });
  const [error, setError] = useState("");
  const [key, setKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [account, setAccount] = useState<WorkspaceAccount | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const scope = encodeURIComponent(scopeProfile);
    fetchJSON<WorkspaceCatalog>(
      `/api/plugins/boltzmann/catalog?profile=${scope}&query=${encodeURIComponent(query)}`,
      { signal: controller.signal },
    )
      .then(setCatalog)
      .catch((err: unknown) => {
        if (err instanceof Error && err.name !== "AbortError") {
          setError(err.message);
        }
      });

    fetchJSON<WorkspaceAccount>(`/api/plugins/boltzmann/account?profile=${scope}`, {
      signal: controller.signal,
    })
      .then(setAccount)
      .catch((err: unknown) => {
        if (err instanceof Error && err.name !== "AbortError") {
          setError(err.message);
        }
      });

    return () => controller.abort();
  }, [query, refresh, scopeProfile]);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    const scope = encodeURIComponent(scopeProfile);
    try {
      const result = await fetchJSON<{
        authorized: boolean;
        message: string;
      }>(`/api/plugins/boltzmann/login?profile=${scope}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: key }),
      });
      setKey("");
      if (!result.authorized) {
        setError(result.message);
        return;
      }
      setNotice(result.message);
      setRefresh((count) => count + 1);
      window.dispatchEvent(
        new CustomEvent<BoltzmannAuthUpdatedDetail>(BOLTZ_AUTH_UPDATED_EVENT, {
          detail: { profile: scopeProfile, authorized: true, message: result.message },
        }),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const tools = useMemo(
    () => (Array.isArray(catalog.tools) ? catalog.tools : []),
    [catalog.tools],
  );

  const domainCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const tool of tools) {
      if (tool?.domain) {
        counts.set(tool.domain, (counts.get(tool.domain) ?? 0) + 1);
      }
    }
    return counts;
  }, [tools]);

  const domains = useMemo(
    () => ["All", ...Array.from(domainCounts.keys())],
    [domainCounts],
  );

  const visibleTools = useMemo(() => {
    if (activeDomain === "All") return tools;
    return tools.filter((tool) => tool.domain === activeDomain);
  }, [tools, activeDomain]);

  const activeCount = useMemo(
    () =>
      tools.filter(
        (tool) =>
          tool.status === "active" ||
          tool.status === "available" ||
          tool.status === "ready",
      ).length,
    [tools],
  );

  const statItems: StatCardItem[] = [
    {
      id: "catalog-total",
      icon: Wrench,
      label: "Tools in catalog",
      value: tools.length,
      tone: "purple",
    },
    {
      id: "active-tools",
      icon: CheckCircle2,
      label: "Active tools",
      value: activeCount,
      tone: "emerald",
      valueClassName: "text-success",
    },
    {
      id: "research-domains",
      icon: Compass,
      label: "Research domains",
      value: Math.max(0, domains.length - 1),
      tone: "sky",
    },
    {
      id: "account-status",
      icon: ShieldCheck,
      label: "Account status",
      value: account?.available
        ? "Connected"
        : catalog.authorized
          ? "Ready"
          : "Guest",
      tone: "indigo",
    },
  ];

  return (
    <section className="boltz-sw-page" aria-label="Scientific workspace">
      <header className="boltz-sw-hero">
        <div className="boltz-sw-hero-main">
          <div className="boltz-sw-emblem">
            <BoltzmannHexLogo className="h-8 w-8" />
          </div>
          <div className="min-w-0">
            {/* <span className="boltz-sw-eyebrow">
              <FlaskConical size={11} aria-hidden="true" />
              Boltzmann Scientific Workspace
            </span> */}
            <h1>Agent Scientist</h1>
            <p className="boltz-sw-sub">
              {catalog.authorized
                ? "Boltzmann is authorized for the selected profile."
                : "Connect Boltzmann to unlock this profile’s scientific tools and models."}
            </p>
          </div>
        </div>

        <span
          className={`boltz-sw-status-pill ${
            catalog.authorized ? "is-ok" : "is-warn"
          }`}
        >
          <span className="boltz-sw-dot" aria-hidden="true" />
          {catalog.authorized ? "Authorized profile" : "Authorization required"}
        </span>
      </header>

      <StatGrid items={statItems} columns={4} />

      <div className="boltz-sw-grid-top">
        <section className="boltz-sw-card">
          <div className="boltz-sw-card-head">
            <div className="boltz-sw-card-title-row">
              <span className="boltz-sw-card-ico" aria-hidden="true">
                <KeyRound size={16} />
              </span>
              <div>
                <h2 className="boltz-sw-card-title">Connect &amp; authorize</h2>
                <p className="boltz-sw-card-desc">
                  Enter your API key to enable Boltzmann scientific modules for
                  this profile.
                </p>
              </div>
            </div>
            <a
              href="https://app.boltzmann.co/user-profile"
              target="_blank"
              rel="noopener noreferrer"
              className="boltz-sw-ext-link"
            >
              Get your Boltzmann API key
              <ExternalLink size={12} aria-hidden="true" />
            </a>
          </div>

          <form onSubmit={login} className="boltz-sw-form">
            <div className="boltz-sw-input-wrap">
              <input
                type={showKey ? "text" : "password"}
                autoComplete="off"
                value={key}
                onChange={(e) => setKey(e.target.value)}
                placeholder="Boltzmann API key"
                className="boltz-sw-input"
                aria-label="Boltzmann API key"
                disabled={busy}
              />
              <button
                type="button"
                className="boltz-sw-eye-btn"
                aria-label={showKey ? "Hide API key" : "Show API key"}
                onClick={() => setShowKey((v) => !v)}
              >
                {showKey ? <EyeOff size={14} /> : <Eye size={14} />}
              </button>
            </div>
            <button
              type="submit"
              disabled={busy || !key.trim()}
              className="boltz-sw-submit"
            >
              <span className="boltz-sw-submit-logo" aria-hidden="true">
                <BoltzmannHexLogo />
              </span>
              {busy ? "Verifying…" : "Sign in to Boltzmann"}
            </button>
          </form>

          {notice && (
            <pre role="status" className="boltz-sw-notice">
              {notice}
            </pre>
          )}
          {error && (
            <p role="alert" className="boltz-sw-error">
              {error}
            </p>
          )}
        </section>

        <section className="boltz-sw-card">
          <div className="boltz-sw-card-title-row">
            <span className="boltz-sw-card-ico" aria-hidden="true">
              <ShieldCheck size={16} />
            </span>
            <div>
              <h2 className="boltz-sw-card-title">Account &amp; permission scope</h2>
              <p className="boltz-sw-card-desc">
                Snapshot of active provider details and conversation isolation.
              </p>
            </div>
          </div>

          {account?.available &&
            Array.isArray(account.details) &&
            account.details.length > 0 && (
              <ul className="boltz-sw-details-list">
                {account.details.map((line, i) => {
                  const text = String(line);
                  const sep = text.indexOf(":");
                  if (sep > 0 && sep < 28) {
                    const label = text.slice(0, sep).trim();
                    const value = text.slice(sep + 1).trim();
                    return (
                      <li key={i}>
                        <span className="boltz-sw-detail-key">{label}</span>
                        <span className="boltz-sw-detail-val">{value}</span>
                      </li>
                    );
                  }
                  return <li key={i}>{text}</li>;
                })}
              </ul>
            )}

          <p className="boltz-sw-note">
            Start a new conversation after changing tool permissions. Existing
            conversations retain their prompts and tool snapshots.
          </p>
        </section>
      </div>

      <section className="boltz-sw-card">
        <div className="boltz-sw-card-head">
          <div className="boltz-sw-card-title-row">
            <span className="boltz-sw-card-ico" aria-hidden="true">
              <FlaskConical size={16} />
            </span>
            <div>
              <h2 className="boltz-sw-card-title">Scientific tool catalog</h2>
              <p className="boltz-sw-card-desc">
                Filter by tool name, module identifier, or scientific domain.
              </p>
            </div>
          </div>
          <span className="boltz-sw-status-pill">
            {visibleTools.length}{" "}
            {visibleTools.length === 1 ? "tool" : "tools"}
          </span>
        </div>

        <div className="boltz-sw-catalog-bar">
          <div className="boltz-sw-search-wrap">
            <span className="boltz-sw-search-ico">
              <Search size={15} aria-hidden="true" />
            </span>
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search scientific tools"
              className="boltz-sw-input boltz-sw-search-input"
            />
            {query && (
              <button
                type="button"
                className="boltz-sw-search-clear"
                aria-label="Clear search"
                onClick={() => setQuery("")}
              >
                <X size={13} aria-hidden="true" />
              </button>
            )}
          </div>

          {domains.length > 2 && (
            <div
              className="boltz-sw-domains"
              role="group"
              aria-label="Filter by domain"
            >
              {domains.map((dom) => {
                const count =
                  dom === "All" ? tools.length : (domainCounts.get(dom) ?? 0);
                return (
                  <button
                    type="button"
                    key={dom}
                    className={`boltz-sw-domain-pill ${
                      activeDomain === dom ? "is-active" : ""
                    }`}
                    onClick={() => setActiveDomain(dom)}
                  >
                    <span>{dom}</span>
                    <span className="opacity-70 tabular-nums">{count}</span>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {visibleTools.length > 0 ? (
          <ul className="boltz-sw-tools-grid">
            {visibleTools.map((tool, i) => {
              const activeState =
                tool.status === "active" ||
                tool.status === "available" ||
                tool.status === "ready";
              const cleanName = tool.name.replace(/\s*\[[^\]]+\]\s*$/, "");
              return (
                <li
                  key={`${tool.module}-${tool.name}-${i}`}
                  className="boltz-sw-tool-card"
                >
                  <div className="boltz-sw-tool-head">
                    <span className="boltz-sw-tool-domain">{tool.domain}</span>
                    <span
                      className={`boltz-sw-tool-status ${
                        activeState ? "is-active" : ""
                      }`}
                    >
                      <span className="boltz-sw-dot" aria-hidden="true" />
                      {tool.status}
                    </span>
                  </div>
                  <div className="boltz-sw-tool-name">{cleanName}</div>
                  <span className="boltz-sw-tool-module">{tool.module}</span>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="boltz-sw-empty">No matching scientific tools found.</p>
        )}
      </section>
    </section>
  );
}
