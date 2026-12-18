import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useLocation, useSearchParams } from "react-router";
import { api, setManagementProfile } from "@/lib/api";
import { notifyGatewayStatusChanged } from "@/hooks/useSidebarStatus";
import { ProfileContext } from "@/contexts/profile-context";
import {
  dashboardInitialProfile,
  initialProfileScope,
} from "@/lib/profile-bootstrap";

/**
 * Machine-level management-profile scope.
 *
 * One switcher (rendered in the sidebar) decides which profile every
 * management page reads/writes. React STATE is the source of truth; the
 * URL (`?profile=<name>`) is a synchronized projection of it so deep links
 * land scoped and refresh survives. The selection is mirrored into the api
 * module so `fetchJSON` transparently appends it to the profile-scoped
 * endpoint families. "" = the dashboard's own profile.
 *
 * Why state-first instead of URL-first: sidebar nav links are bare paths
 * (`/config`, `/skills`). A URL-derived scope would silently reset to the
 * dashboard's own profile on every nav click — the switcher would LOOK
 * global while normal navigation dropped the write target. With state as
 * truth, the effect below re-asserts `?profile=` onto the new location
 * after each navigation, so the scope survives nav and stays deep-linkable.
 *
 * This exists because "Set as active" on the Profiles page historically only
 * flipped the sticky active_profile file (future CLI/gateway runs). The
 * switcher is the dashboard's write-target selector for Chat and management
 * pages. Initial scope comes from the explicit URL, launch selection or serving
 * profile; the sticky CLI selection does not retarget an open dashboard.
 * ProfilesPage updates the switcher when you click "Set as active".
 */
export function ProfileProvider({ children }: { children: ReactNode }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const { pathname } = useLocation();
  const [profiles, setProfiles] = useState<string[]>([]);
  const [currentProfile, setCurrentProfile] = useState("default");
  const bootstrapProfile = dashboardInitialProfile();

  // An explicit URL wins; profile-less deep links inherit the unified-launch
  // preselection injected by the server. Afterwards state leads and the URL
  // follows.
  const [profile, setProfileState] = useState(
    () => initialProfileScope(searchParams, bootstrapProfile),
  );

  // A profile param that CHANGED (e.g. the Profiles page's "Manage skills &
  // tools" linking to /skills?profile=X) is an explicit scope request and
  // wins over current state. Adopt it during render, before any effect runs,
  // so the URL sync below never sees the old state next to the new URL and
  // writes it back.
  const urlProfile = searchParams.get("profile");
  const [seenUrlProfile, setSeenUrlProfile] = useState(urlProfile);
  if (urlProfile !== seenUrlProfile) {
    setSeenUrlProfile(urlProfile);
    if (urlProfile !== null && urlProfile !== profile) {
      setProfileState(urlProfile);
    }
  }

  // Mirror into the api module synchronously on every render where it
  // changed, so fetches fired by child effects in the same commit see it.
  setManagementProfile(profile);

  // Refresh the sidebar gateway indicator immediately whenever the selected
  // profile scope changes (either from the ProfileSwitcher or a ?profile= link).
  const lastNotifiedProfile = useRef(profile);
  useEffect(() => {
    if (lastNotifiedProfile.current === profile) return;
    lastNotifiedProfile.current = profile;
    notifyGatewayStatusChanged();
  }, [profile]);

  // Re-assert ?profile= after navigations that dropped it (bare nav links)
  // and after state-only changes. No-ops when already in sync.
  // Commit before child redirect effects: otherwise this render's stale path
  // can overwrite their destination and leave the dashboard on an empty route.
  useLayoutEffect(() => {
    if ((profile || "") === (urlProfile ?? "")) return;
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (profile) next.set("profile", profile);
        else next.delete("profile");
        return next;
      },
      { replace: true },
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname, urlProfile, profile]);

  useEffect(() => {
    let cancelled = false;
    Promise.all([api.getProfiles(), api.getActiveProfile()])
      .then(([profilesRes, info]) => {
        if (cancelled) return;

        setProfiles(profilesRes.profiles.map((p) => p.name));

        const current = info.current || "default";
        setCurrentProfile(current);
      })
      .catch(() => {});

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const setProfile = useCallback(
    (name: string) => {
      setManagementProfile(name);
      setProfileState(name);
      setProfiles((previous) => previous.includes(name) || !name
        ? previous
        : [...previous, name]);
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (name) next.set("profile", name);
          else next.delete("profile");
          return next;
        },
        { replace: true },
      );
    },
    [setSearchParams],
  );

  const value = useMemo(
    () => ({ profile, currentProfile, profiles, setProfile }),
    [profile, currentProfile, profiles, setProfile],
  );

  return (
    <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>
  );
}
