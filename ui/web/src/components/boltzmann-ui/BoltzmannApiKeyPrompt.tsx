import { useContext, useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowUpRight, Eye, EyeOff, KeyRound, LoaderCircle, X } from "lucide-react";
import { BrandEntranceActiveContext } from "@/components/brand-entrance-context";
import { ProfileContext } from "@/contexts/profile-context";
import { fetchJSON } from "@/lib/api";
import {
  BOLTZ_AUTH_UPDATED_EVENT,
  BOLTZ_CREDITS_EVENT,
  type BoltzmannAuthUpdatedDetail,
} from "@/lib/boltzmann-usage-footer";
import { BoltzmannHexLogo } from "./BoltzmannHexLogo";
import { CopyLinkButton } from "./CopyLinkButton";

interface BoltzmannStatusResponse {
  authorized?: boolean;
  verified?: boolean;
  message?: string;
  email?: string;
  credits?: number | null;
  frozen_credits?: number | null;
}

interface BoltzmannLoginResponse {
  ok?: boolean;
  authorized?: boolean;
  message?: string;
}

const DISMISS_STORAGE_PREFIX = "boltz-apikey-dismissed:";
const API_KEY_URL = "https://app.boltzmann.co/user-profile";

function readDismissed(profile: string): boolean {
  try {
    return window.sessionStorage.getItem(`${DISMISS_STORAGE_PREFIX}${profile}`) === "1";
  } catch {
    return false;
  }
}

function writeDismissed(profile: string, value: boolean): void {
  try {
    const key = `${DISMISS_STORAGE_PREFIX}${profile}`;
    if (value) {
      window.sessionStorage.setItem(key, "1");
    } else {
      window.sessionStorage.removeItem(key);
    }
  } catch {
    return;
  }
}

export function BoltzmannApiKeyPrompt() {
  const introActive = useContext(BrandEntranceActiveContext);
  const { profile, currentProfile } = useContext(ProfileContext);
  const scopeProfile = profile || currentProfile || "default";

  const [loaded, setLoaded] = useState(false);
  const [authorized, setAuthorized] = useState<boolean | null>(null);
  const [dismissed, setDismissed] = useState<boolean>(() => readDismissed(scopeProfile));
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setLoaded(false);
    setAuthorized(null);
    setError("");
    setApiKey("");
    setDismissed(readDismissed(scopeProfile));

    let active = true;
    const scope = encodeURIComponent(scopeProfile);
    void fetchJSON<BoltzmannStatusResponse>(`/api/plugins/boltzmann/status?profile=${scope}`)
      .then((res) => {
        if (!active || !res) return;
        setAuthorized(Boolean(res.authorized));
        setLoaded(true);
      })
      .catch(() => {
        if (!active) return;
        setAuthorized(null);
        setLoaded(true);
      });

    const onAuthUpdated = (event: Event) => {
      const detail = (event as CustomEvent<BoltzmannAuthUpdatedDetail>).detail;
      if (!detail || (detail.profile && detail.profile !== scopeProfile)) return;
      if (detail.authorized) {
        setAuthorized(true);
        writeDismissed(scopeProfile, false);
        setDismissed(false);
        setError("");
      }
    };
    window.addEventListener(BOLTZ_AUTH_UPDATED_EVENT, onAuthUpdated);

    return () => {
      active = false;
      window.removeEventListener(BOLTZ_AUTH_UPDATED_EVENT, onAuthUpdated);
    };
  }, [scopeProfile]);

  const shouldRenderPrompt = !introActive && loaded && authorized === false;
  const dialogOpen = shouldRenderPrompt && !dismissed;
  const launcherVisible = shouldRenderPrompt && dismissed;

  useEffect(() => {
    if (!dialogOpen) return;
    const focusTimer = window.setTimeout(() => {
      inputRef.current?.focus();
    }, 30);
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) {
        writeDismissed(scopeProfile, true);
        setDismissed(true);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.clearTimeout(focusTimer);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [dialogOpen, busy, scopeProfile]);

  function handleMinimize() {
    if (busy) return;
    writeDismissed(scopeProfile, true);
    setDismissed(true);
    setError("");
  }

  function handleReopen() {
    writeDismissed(scopeProfile, false);
    setDismissed(false);
    setError("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const secret = apiKey.trim();
    if (!secret || busy) return;

    setBusy(true);
    setError("");
    const scope = encodeURIComponent(scopeProfile);
    try {
      const result = await fetchJSON<BoltzmannLoginResponse>(
        `/api/plugins/boltzmann/login?profile=${scope}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ api_key: secret }),
        },
      );
      const ok = Boolean(result?.ok ?? result?.authorized);
      if (!ok) {
        setError(result?.message || "Invalid Boltzmann API key. Please check and try again.");
        return;
      }

      setApiKey("");
      let status: BoltzmannStatusResponse = { authorized: true, message: result?.message };
      try {
        status = await fetchJSON<BoltzmannStatusResponse>(
          `/api/plugins/boltzmann/status?profile=${scope}&verify=true`,
        );
      } catch {
        status = { authorized: true, message: result?.message };
      }

      const isAuth = status.authorized ?? true;
      setAuthorized(isAuth);
      writeDismissed(scopeProfile, false);
      setDismissed(false);

      window.dispatchEvent(
        new CustomEvent<BoltzmannAuthUpdatedDetail>(BOLTZ_AUTH_UPDATED_EVENT, {
          detail: {
            profile: scopeProfile,
            authorized: isAuth,
            verified: status.verified,
            email: status.email,
            credits: status.credits,
            frozen_credits: status.frozen_credits,
            message: status.message ?? result?.message,
          },
        }),
      );

      if (typeof status.credits === "number" && Number.isFinite(status.credits)) {
        window.dispatchEvent(
          new CustomEvent(BOLTZ_CREDITS_EVENT, {
            detail: {
              available: status.credits.toLocaleString(undefined, {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2,
              }),
            },
          }),
        );
      }
      if (isAuth) {
        window.dispatchEvent(new Event("boltz:play-b-intro"));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  if (!shouldRenderPrompt) return null;

  return (
    <>
      {dialogOpen && (
        <div
          className="boltz-connect-backdrop"
          role="presentation"
          onClick={handleMinimize}
        >
          <section
            className="boltz-connect-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="boltz-connect-title"
            onClick={(event) => event.stopPropagation()}
          >
            <header className="boltz-connect-head">
              <div className="boltz-connect-brand">
                <span className="boltz-connect-logo-badge" aria-hidden="true">
                  <BoltzmannHexLogo className="h-5 w-5" />
                </span>
                <div>
                  <h2 id="boltz-connect-title" className="boltz-connect-title">
                    Connect to Boltzmann
                  </h2>
                  <p className="boltz-connect-sub">
                    Enter your API key to unlock scientific tools and credits for{" "}
                    <strong>{scopeProfile}</strong>.
                  </p>
                </div>
              </div>
              <button
                type="button"
                className="boltz-connect-close"
                aria-label="Close API key dialog"
                title="Close (minimize to bottom-right)"
                onClick={handleMinimize}
                disabled={busy}
              >
                <X className="h-4 w-4" />
              </button>
            </header>

            <div className="boltz-connect-link-row">
              <a href={API_KEY_URL} target="_blank" rel="noreferrer" className="boltz-connect-ext-link">
                Get your API key
                <ArrowUpRight className="h-3.5 w-3.5" />
              </a>
              <CopyLinkButton value={API_KEY_URL} label="Copy link" />
            </div>

            <form className="boltz-connect-form" onSubmit={(e) => void handleSubmit(e)}>
              <label htmlFor="boltz-modal-api-key" className="boltz-connect-label">
                Boltzmann API key
              </label>
              <div className="boltz-connect-input-wrap">
                <KeyRound className="boltz-connect-input-ico h-4 w-4" aria-hidden="true" />
                <input
                  ref={inputRef}
                  id="boltz-modal-api-key"
                  type={showKey ? "text" : "password"}
                  autoComplete="off"
                  spellCheck={false}
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="Enter your API key"
                  required
                  disabled={busy}
                  className="boltz-connect-input"
                />
                <button
                  type="button"
                  className="boltz-connect-eye"
                  aria-label={showKey ? "Hide API key" : "Show API key"}
                  onClick={() => setShowKey((prev) => !prev)}
                  disabled={busy}
                >
                  {showKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>

              {error && (
                <p className="boltz-connect-error" role="alert">
                  {error}
                </p>
              )}

              <div className="boltz-connect-actions">
                <button
                  type="button"
                  className="boltz-connect-cancel"
                  onClick={handleMinimize}
                  disabled={busy}
                >
                  Later
                </button>
                <button
                  type="submit"
                  className="boltz-connect-submit"
                  disabled={busy || !apiKey.trim()}
                >
                  {busy && <LoaderCircle className="h-3.5 w-3.5 animate-spin" />}
                  {busy ? "Verifying…" : "Verify & connect"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      {launcherVisible && (
        <button
          type="button"
          className="boltz-connect-fab"
          onClick={handleReopen}
          aria-label="Connect Boltzmann API key"
          title="Connect Boltzmann API key"
        >
          <BoltzmannHexLogo className="h-5 w-5 shrink-0" />
          <span className="boltz-connect-fab-badge" aria-hidden="true">
            <KeyRound className="h-2.5 w-2.5" />
          </span>
        </button>
      )}
    </>
  );
}

