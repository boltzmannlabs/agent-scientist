import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import { Plus, Search, Users, X } from "lucide-react";
import { Input } from "@sci/ui/ui/components/input";
import {
  Select,
  SelectOption,
} from "@sci/ui/ui/components/select";
import { useProfileScope } from "@/contexts/useProfileScope";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils";

function profileNameRank(name: string, needle: string): number {
  const aliases = name === "default" ? [name, "main"] : [name];
  return Math.min(...aliases.map(alias => {
    const value = alias.toLowerCase();
    if (value === needle) return 0;
    if (value.startsWith(needle)) return 1;
    return value.includes(needle) ? 2 : 3;
  }));
}

/**
 * The machine dashboard's single write-target selector.
 *
 * Rendered in the sidebar above the nav. Every management page (Config,
 * Keys, Skills, MCP, Models) reads/writes the selected profile via the
 * fetchJSON ?profile= injection. Hidden when only one profile exists.
 */
export function ProfileSwitcher({ collapsed, alwaysShow = false, showActiveLabel = false, onNavigate }: ProfileSwitcherProps) {
  const { profile, currentProfile, profiles, setProfile } = useProfileScope();
  const { t } = useI18n();
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState("");
  const container = useRef<HTMLDivElement>(null);
  const searchButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!searchOpen) return;
    function outside(event: MouseEvent) {
      if (!container.current?.contains(event.target as Node)) setSearchOpen(false);
    }
    document.addEventListener("mousedown", outside);
    return () => document.removeEventListener("mousedown", outside);
  }, [searchOpen]);

  const currentDashboardLabel = useMemo(
    () =>
      (t.app.currentProfileOption ?? "this dashboard ({name})").replace(
        "{name}",
        currentProfile || "default",
      ),
    [currentProfile, t.app.currentProfileOption],
  );

  if (!alwaysShow && profiles.length < 2) return null;

  const list = profiles.length > 0 ? profiles : [currentProfile || "default"];
  const managed = profile || currentProfile || "default";
  const selectValue = profile === currentProfile ? "" : profile;
  const isOther = !!profile && profile !== currentProfile;
  const managingLabel = t.app.managingProfile ?? "Managing profile";
  const needle = query.trim().toLowerCase();
  const matches = needle ? list
    .map(name => ({ name, rank: profileNameRank(name, needle) }))
    .filter(item => item.rank < 3)
    .sort((left, right) => left.rank - right.rank || left.name.localeCompare(right.name, undefined, { sensitivity: "base" }))
    .map(item => item.name) : list;
  function choose(name: string) {
    setProfile(name === currentProfile ? "" : name);
    setSearchOpen(false); setQuery(""); searchButton.current?.focus();
  }

  return (
    <div
      ref={container}
      className={cn(
        "relative flex items-center gap-2 rounded-lg border border-[var(--boltz-border)] bg-[var(--boltz-surface-alt)] px-2.5 py-1",
        collapsed && "lg:justify-center lg:px-0",
      )}
      title={managingLabel}
    >
      <Users
        className={cn(
          "h-3.5 w-3.5 shrink-0",
          isOther ? "text-[var(--boltz-purple-soft)]" : "text-[var(--boltz-text)]",
        )}
      />

      {showActiveLabel && (
        <span className="shrink-0 text-[11px] font-medium text-[var(--boltz-text-muted)]">
          Profile:
        </span>
      )}

      <Select
        className={cn(
          showActiveLabel ? "min-w-[150px] max-w-[260px]" : "min-w-0 flex-1",
          collapsed && "lg:hidden",
          "[&_button]:h-7 [&_button]:rounded-md [&_button]:border-0 [&_button]:bg-transparent [&_button]:px-1.5 [&_button]:text-[12.5px] [&_button]:font-medium",
          "[&_button]:font-sans [&_button]:normal-case [&_button]:tracking-normal [&_button]:text-[var(--boltz-text)]",
          "[&_[role=listbox]>div]:font-sans [&_[role=listbox]>div]:text-xs",
          "[&_[role=listbox]>div]:normal-case [&_[role=listbox]>div]:tracking-normal",
          isOther &&
            "[&_button]:text-[var(--boltz-purple-soft)]",
        )}
        id="sci-profile-switcher"
        placeholder={managed}
        onValueChange={setProfile}
        value={selectValue}
      >
        <SelectOption value="">{currentDashboardLabel}</SelectOption>

        {list
          .filter((name) => name !== currentProfile)
          .map((name) => (
            <SelectOption key={name} value={name}>
              {name}
            </SelectOption>
          ))}
      </Select>
      <button ref={searchButton} type="button" aria-label="Search profiles" title="Search profiles"
        aria-expanded={searchOpen} aria-controls="profile-name-search"
        className={cn("shrink-0 rounded p-1 text-text-secondary hover:bg-primary/10 hover:text-primary", collapsed && "lg:hidden")}
        onClick={() => { setQuery(""); setSearchOpen(open => !open); }}><Search size={14} /></button>
      <Link
        to="/profiles"
        onClick={onNavigate}
        aria-label="Open profiles page"
        title="Manage profiles"
        className={cn(
          "inline-flex shrink-0 items-center justify-center rounded p-1 text-text-secondary transition-colors hover:bg-primary/10 hover:text-primary",
          collapsed && "lg:hidden",
        )}
      >
        <Plus size={14} />
      </Link>
      {searchOpen && <div id="profile-name-search" role="dialog" aria-label="Search profile names"
        className="absolute right-0 top-full z-[120] mt-1.5 min-w-[260px] w-full max-w-[min(320px,calc(100vw-2rem))] rounded-xl border border-border bg-background-base p-2 shadow-lg"
        onKeyDown={event => { if (event.key === "Escape") { event.stopPropagation(); setSearchOpen(false); searchButton.current?.focus(); } }}>
        <div className="flex items-center gap-1">
          <Input autoFocus type="search" aria-label="Profile name" placeholder="Search profiles…" value={query}
            onChange={event => setQuery(event.target.value)}
            onKeyDown={event => { if (event.key === "Enter" && matches[0]) { event.preventDefault(); choose(matches[0]); } }} />
          <button type="button" aria-label="Close profile search" className="p-1 text-text-secondary hover:text-primary"
            onClick={() => { setSearchOpen(false); searchButton.current?.focus(); }}><X size={14} /></button>
        </div>
        <div className="mt-1 max-h-60 overflow-y-auto" role="listbox" aria-label="Matching profiles">
          {matches.map(name => <button type="button" key={name} role="option" aria-selected={name === managed}
            className="block w-full truncate rounded px-2 py-1.5 text-left text-xs text-primary hover:bg-primary/10"
            onClick={() => choose(name)}>{name === currentProfile ? currentDashboardLabel : name}</button>)}
          {!matches.length && <p className="px-2 py-3 text-xs text-text-secondary">{t.common.noResults}</p>}
        </div>
      </div>}

      {collapsed && <span className="sr-only">{managed}</span>}
    </div>
  );
}

interface ProfileSwitcherProps {
  collapsed?: boolean;
  alwaysShow?: boolean;
  showActiveLabel?: boolean;
  onNavigate?: () => void;
}
