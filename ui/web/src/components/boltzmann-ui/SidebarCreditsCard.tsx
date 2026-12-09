import { useContext, useEffect, useState } from "react";
import { Link } from "react-router";
import { Coins } from "lucide-react";
import { ProfileContext } from "@/contexts/profile-context";
import { fetchJSON } from "@/lib/api";
import {
  BOLTZ_AUTH_UPDATED_EVENT,
  BOLTZ_CREDITS_EVENT,
  type BoltzmannAuthUpdatedDetail,
} from "@/lib/boltzmann-usage-footer";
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

  useEffect(() => {
    setAccount(accountCache.get(scopeProfile) ?? null);
    setLiveCredits(liveCreditsCache.get(scopeProfile) ?? null);

    let active = true;
    const scope = encodeURIComponent(scopeProfile);
    void fetchJSON<SidebarCreditAccount>(
      `/api/plugins/boltzmann/status?profile=${scope}&verify=true`,
    )
      .then((res) => {
        if (!active) return;
        accountCache.set(scopeProfile, res);
        setAccount(res);
      })
      .catch(() => {});

    const onCreditsEvent = (event: Event) => {
      const detail = (event as CustomEvent<{ available?: string }>).detail;
      if (detail?.available) {
        liveCreditsCache.set(scopeProfile, detail.available);
        setLiveCredits(detail.available);
      }
    };
    const onAuthUpdated = (event: Event) => {
      const detail = (event as CustomEvent<BoltzmannAuthUpdatedDetail>).detail;
      if (!detail || (detail.profile && detail.profile !== scopeProfile)) return;
      const next: SidebarCreditAccount = {
        authorized: detail.authorized,
        verified: detail.verified,
        credits: detail.credits,
      };
      accountCache.set(scopeProfile, next);
      setAccount(next);
    };
    window.addEventListener(BOLTZ_CREDITS_EVENT, onCreditsEvent);
    window.addEventListener(BOLTZ_AUTH_UPDATED_EVENT, onAuthUpdated);
    return () => {
      active = false;
      window.removeEventListener(BOLTZ_CREDITS_EVENT, onCreditsEvent);
      window.removeEventListener(BOLTZ_AUTH_UPDATED_EVENT, onAuthUpdated);
    };
  }, [scopeProfile]);

  const isConnected = Boolean(
    liveCredits || (account?.authorized && account?.verified !== false),
  );

  const displayValue =
    liveCredits ??
    (account?.credits != null
      ? account.credits.toLocaleString(undefined, {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        })
      : isConnected
        ? "Ready"
        : "-");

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
