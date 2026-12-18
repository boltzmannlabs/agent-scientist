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

export function SidebarCreditsCard({
  onNavigate,
}: {
  onNavigate: () => void;
}) {
  const { profile, currentProfile } = useContext(ProfileContext);
  const scopeProfile = profile || currentProfile || "default";
  return (
    <SidebarCreditsCardView
      key={scopeProfile}
      scopeProfile={scopeProfile}
      onNavigate={onNavigate}
    />
  );
}

function SidebarCreditsCardView({
  scopeProfile,
  onNavigate,
}: {
  scopeProfile: string;
  onNavigate: () => void;
}) {
  const [account, setAccount] = useState<SidebarCreditAccount | null>(
    () => accountCache.get(scopeProfile) ?? null,
  );

  useEffect(() => {
    let active = true;
    const scope = encodeURIComponent(scopeProfile);
    const refreshFromStatusEndpoint = () => {
      void fetchJSON<SidebarCreditAccount>(
        `/api/plugins/boltzmann/status?profile=${scope}&verify=true`,
      )
        .then((res) => {
          if (!active || !res) return;
          accountCache.set(scopeProfile, res);
          setAccount(res);
        })
        .catch(() => {});
    };

    refreshFromStatusEndpoint();

    const onCreditsEvent = () => {
      refreshFromStatusEndpoint();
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
    account?.authorized && account?.verified !== false,
  );
  const hasCredits =
    typeof account?.credits === "number" && Number.isFinite(account.credits);

  const displayValue = hasCredits
    ? account.credits!.toLocaleString(undefined, {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })
    : isConnected
      ? "Ready"
      : "-";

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
