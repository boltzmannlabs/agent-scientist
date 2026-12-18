// @vitest-environment jsdom
// The management scope and its ?profile= URL param stay in sync. A link that
// changes the path AND the param together (Profiles > "Manage skills & tools"
// goes to /skills?profile=X) must switch the scope to X.

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import {
  MemoryRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
  type NavigateFunction,
} from "react-router";

const profileApi = vi.hoisted(() => ({ getProfiles: vi.fn(), getActiveProfile: vi.fn() }));
vi.mock("@/lib/api", () => ({
  api: profileApi,
  setManagementProfile: () => {},
}));

import { ProfileProvider } from "./ProfileProvider";
import { useProfileScope } from "./useProfileScope";
import { GATEWAY_STATUS_REFRESH_EVENT } from "@/hooks/useSidebarStatus";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT =
  true;

let container: HTMLDivElement;
let root: Root;
const router: { navigate?: NavigateFunction } = {};

function Probe() {
  const navigate = useNavigate();
  const { profile, setProfile } = useProfileScope();
  const { pathname, search } = useLocation();
  useEffect(() => {
    router.navigate = navigate;
  }, [navigate]);
  return (
    <button
      data-profile={profile}
      data-url={pathname + search}
      onClick={() => setProfile("gamma")}
    />
  );
}

function seen() {
  const probe = container.querySelector("button")!;
  return { profile: probe.dataset.profile, url: probe.dataset.url };
}

async function mount(initialEntry: string, redirect = false) {
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () =>
    root.render(
      <MemoryRouter initialEntries={[initialEntry]}>
        <ProfileProvider>
          <Probe />
          {redirect && (
            <Routes>
              <Route path="/" element={<Navigate to="/sessions" replace />} />
              <Route path="/sessions" element={<p>Session list ready</p>} />
            </Routes>
          )}
        </ProfileProvider>
      </MemoryRouter>,
    ),
  );
}

beforeEach(() => {
  profileApi.getProfiles.mockImplementation(() => new Promise(() => {}));
  profileApi.getActiveProfile.mockImplementation(() => new Promise(() => {}));
});
afterEach(async () => {
  await act(async () => root?.unmount());
  container?.remove();
  delete window.__HERMES_DASHBOARD_PROFILE__;
});

describe("ProfileProvider URL sync", () => {
  it.each([["/chat", "default"], ["/chat?profile=beta", "beta"]])(
    "keeps the intended dashboard scope when the CLI sticky profile differs: %s", async (url, expected) => {
      window.__HERMES_DASHBOARD_PROFILE__ = "default";
      profileApi.getProfiles.mockResolvedValue({ profiles: [{ name: "default" }, { name: "beta" }] });
      profileApi.getActiveProfile.mockResolvedValue({ current: "default", active: "beta" });
      await mount(url);
      expect(seen().profile).toBe(expected);
    },
  );
  it("preserves a child route redirect while adding the backend profile scope", async () => {
    window.__HERMES_DASHBOARD_PROFILE__ = "default";
    await mount("/", true);

    expect(seen()).toEqual({
      profile: "default",
      url: "/sessions?profile=default",
    });
    expect(container.textContent).toContain("Session list ready");
  });

  it("adopts ?profile= from a link that also changes the path", async () => {
    await mount("/profiles?profile=alpha");
    expect(seen()).toEqual({ profile: "alpha", url: "/profiles?profile=alpha" });

    await act(async () => router.navigate!("/skills?profile=beta"));

    expect(seen()).toEqual({ profile: "beta", url: "/skills?profile=beta" });
  });

  it("keeps the scope on the URL after a bare nav link and after the switcher", async () => {
    const onRefresh = vi.fn();
    window.addEventListener(GATEWAY_STATUS_REFRESH_EVENT, onRefresh);
    try {
      await mount("/profiles?profile=alpha");
      expect(onRefresh).not.toHaveBeenCalled();

      await act(async () => router.navigate!("/config"));
      expect(seen()).toEqual({ profile: "alpha", url: "/config?profile=alpha" });
      expect(onRefresh).not.toHaveBeenCalled();

      await act(async () => container.querySelector("button")!.click());
      expect(seen()).toEqual({ profile: "gamma", url: "/config?profile=gamma" });
      expect(onRefresh).toHaveBeenCalledTimes(1);
    } finally {
      window.removeEventListener(GATEWAY_STATUS_REFRESH_EVENT, onRefresh);
    }
  });
});
