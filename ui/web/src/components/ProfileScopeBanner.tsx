import { useState } from "react";
import { RotateCcw, Users, X } from "lucide-react";
import { useProfileScope } from "@/contexts/useProfileScope";
import { useI18n } from "@/i18n";

/**
 * Theme-colored banner shown while the global switcher targets a profile
 * OTHER than the dashboard's own — every management write (config, keys,
 * skills, MCPs, model) and new Chat sessions land in that profile.
 */
export function ProfileScopeBanner() {
  const { profile, currentProfile, setProfile } = useProfileScope();
  const { t } = useI18n();
  const [dismissedProfile, setDismissedProfile] = useState<string | null>(null);

  if (!profile || profile === currentProfile || dismissedProfile === profile) return null;

  const homeLabel = currentProfile || "default";

  return (
    <div
      role="status"
      className="mx-3 mt-2.5 sm:mx-4 flex shrink-0 flex-wrap items-center gap-2.5 rounded-xl border border-[var(--boltz-purple)]/35 bg-[var(--boltz-purple-tint-subtle)] px-3.5 py-2 text-xs text-[var(--boltz-text)] shadow-sm"
    >
      <span
        aria-hidden="true"
        className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-[var(--boltz-purple-tint)] text-[var(--boltz-purple-soft)]"
      >
        <Users className="h-3.5 w-3.5" />
      </span>
      <span className="min-w-0 flex-1 leading-relaxed font-medium">
        {(
          t.app.managingProfileBanner ??
          "Managing profile “{name}” — config, keys, skills, MCPs, model, and new chats apply to that profile."
        ).replace("{name}", profile)}
      </span>
      <div className="ml-auto flex shrink-0 items-center gap-1.5">
        <button
          type="button"
          onClick={() => setProfile("")}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-[var(--boltz-border)] bg-[var(--boltz-surface-pill)] px-2.5 py-1 text-[11px] font-medium text-[var(--boltz-text-secondary)] transition-colors hover:border-[var(--boltz-purple)] hover:bg-[var(--boltz-purple-tint)] hover:text-[var(--boltz-text)] cursor-pointer"
        >
          <RotateCcw className="h-3 w-3" aria-hidden="true" />
          Switch back to {homeLabel}
        </button>
        <button
          type="button"
          onClick={() => setDismissedProfile(profile)}
          aria-label="Close profile banner"
          title="Close banner"
          className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border border-transparent text-[var(--boltz-text-secondary)] transition-colors hover:border-[var(--boltz-border)] hover:bg-[var(--boltz-surface-pill)] hover:text-[var(--boltz-text)] cursor-pointer"
        >
          <X className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
