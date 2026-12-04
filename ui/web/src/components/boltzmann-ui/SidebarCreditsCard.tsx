import { useContext, useEffect, useState } from "react";
import { Link } from "react-router";
import { Coins } from "lucide-react";
import { ProfileContext } from "@/contexts/profile-context";
import { fetchJSON } from "@/lib/api";
import { BOLTZ_CREDITS_EVENT } from "@/lib/boltzmann-usage-footer";
import { cn } from "@/lib/utils";

interface SidebarCreditAccount {
  authorized?: boolean;
  verified?: boolean;
  credits?: number | null;
}

const accountCache = new Map<string, SidebarCreditAccount>();
const liveCreditsCache = new Map<string, string>();

export function SidebarCreditsCard({
  onNavigate,
}: {
  onNavigate: () => void;
}) {
  const { profile, currentProfile } = useContext(ProfileContext);
  const scopeProfile = profile || currentProfile || "default";
  const [account, setAccount] = useState<SidebarCreditAccount | null>(
    () => accountCache.get(scopeProfile) ?? null,
  );
  const [liveCredits, setLiveCredits] = useState<string | null>(
    () => liveCreditsCache.get(scopeProfile) ?? null,
  );
  const [loaded, setLoaded] = useState(() => accountCache.has(scopeProfile));

  useEffect(() => {
    setAccount(accountCache.get(scopeProfile) ?? null);
    setLiveCredits(liveCreditsCache.get(scopeProfile) ?? null);
    setLoaded(accountCache.has(scopeProfile));

    let active = true;
    const scope = encodeURIComponent(scopeProfile);
    void fetchJSON<SidebarCreditAccount>(
      `/api/plugins/boltzmann/status?profile=${scope}&verify=true`,
    )
      .then((res) => {
        if (!active) return;
        accountCache.set(scopeProfile, res);
        setAccount(res);
        setLoaded(true);
      })
      .catch(() => {
        if (!active) return;
        setLoaded(true);
      });

    const onCreditsEvent = (event: Event) => {
      const detail = (event as CustomEvent<{ available?: string }>).detail;
      if (detail?.available) {
        liveCreditsCache.set(scopeProfile, detail.available);
        setLiveCredits(detail.available);
      }
    };
    window.addEventListener(BOLTZ_CREDITS_EVENT, onCreditsEvent);
    return () => {
      active = false;
      window.removeEventListener(BOLTZ_CREDITS_EVENT, onCreditsEvent);
    };
  }, [scopeProfile]);

  const displayValue =
    liveCredits ??
    (account?.credits != null
      ? account.credits.toLocaleString(undefined, {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        })
      : account?.authorized
        ? "Ready"
        : loaded
          ? "Connect"
          : "—");

  const isConnected = Boolean(
    liveCredits || account?.authorized || account?.verified,
  );

  return (
    <Link
      to="/science"
      onClick={onNavigate}
      className="boltz-sb-credits"
      aria-label={`Available credits: ${displayValue}`}
      title="View Boltzmann account & credits"
    >
      <span className="boltz-sb-credits-left">
        <span className="boltz-sb-credits-ico" aria-hidden="true">
          <Coins className="h-3 w-3" />
        </span>
        <span className="boltz-sb-credits-lbl">Credits</span>
      </span>
      <span className={cn("boltz-sb-credits-val", isConnected && "is-live")}>
        {displayValue}
      </span>
    </Link>
  );
}
