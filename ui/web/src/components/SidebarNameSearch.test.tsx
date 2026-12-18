// @vitest-environment jsdom
import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ProfileContext } from "@/contexts/profile-context";
import { I18nProvider } from "@/i18n";

const mocks = vi.hoisted(() => ({ getSessions: vi.fn(), searchSessions: vi.fn(), setProfile: vi.fn() }));
vi.mock("@/lib/api", () => ({ api: { getSessions: mocks.getSessions, searchSessions: mocks.searchSessions } }));
vi.mock("@/components/ChatSessionActions", () => ({ ChatSessionActions: () => null }));
import { ProfileSwitcher } from "./ProfileSwitcher";
import { ChatSessionList } from "./ChatSessionList";

let root: Root;
let host: HTMLDivElement;
function ProfileHarness({ current }: { current: string }) {
  const [profile, update] = useState("Omics");
  const location = useLocation();
  return <ProfileContext.Provider value={{ profile, currentProfile: current,
    profiles: ["default", "tes_webapp", "MyAntibody", "Antibody notes", "Antibody", "Omics"], setProfile: name => { mocks.setProfile(name); update(name); } }}>
    <output data-path={location.pathname} />
    <ProfileSwitcher />
  </ProfileContext.Provider>;
}
function ChatHarness({ profile }: { profile: string }) {
  const location = useLocation();
  return <><output data-url={location.search} /><ChatSessionList profile={profile} activeSessionId="current" /></>;
}
async function mount(node: React.ReactNode) {
  await act(async () => root.render(<MemoryRouter initialEntries={["/chat?resume=current"]}><I18nProvider>{node}</I18nProvider></MemoryRouter>));
}
async function click(label: string) {
  await act(async () => host.querySelector<HTMLButtonElement>(`[aria-label="${label}"]`)!.click());
}
async function type(label: string, value: string) {
  const field = host.querySelector<HTMLInputElement>(`[aria-label="${label}"]`)!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
  });
}
beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
  mocks.setProfile.mockReset(); mocks.getSessions.mockReset(); mocks.searchSessions.mockReset();
});
afterEach(async () => {
  await act(async () => root.unmount()); host.remove(); vi.useRealTimers(); vi.restoreAllMocks();
});

it.each([false, true, 0, 1])("renders pin state %s without exposing the raw flag as text", async pinned => {
  vi.useFakeTimers();
  const session = { id: "workflow", title: "Boltzmann workflow continuation", pinned,
    last_active: Date.now() / 1000, message_count: 0, source: "cron" };
  mocks.getSessions.mockResolvedValue({ sessions: [session] });
  mocks.searchSessions.mockResolvedValue({ results: [session] });
  await mount(<ChatHarness profile="a" />);
  await act(async () => vi.advanceTimersByTimeAsync(0));
  for (const search of [false, true]) {
    if (search) {
      await click("Search chats");
      await type("Chat name", "bo");
      await act(async () => vi.advanceTimersByTimeAsync(250));
    }
    const row = host.querySelector('.chat-session-row')!;
    expect(Boolean(row.querySelector('[aria-label="Pinned conversation"]'))).toBe(Boolean(pinned));
    const text = document.createTreeWalker(row, NodeFilter.SHOW_TEXT);
    while (text.nextNode()) expect(text.currentNode.textContent?.trim()).not.toBe("0");
    expect(row.textContent).toContain(session.title);
    expect(row.textContent).toContain("cron");
  }
});

it.each(["default", "tes_webapp"])("filters profile names and changes scope only after selection (dashboard=%s)", async current => {
  await mount(<ProfileHarness current={current} />);
  await click("Search profiles");
  expect(document.activeElement).toBe(host.querySelector('[aria-label="Profile name"]'));
  for (const query of ["a", "aNTI", "Antibody"]) {
    await type("Profile name", query);
    expect(Array.from(host.querySelectorAll('[role="option"]')).map(node => node.textContent))
      .toEqual(["Antibody", "Antibody notes", ...(query === "a" ? ["default"] : []), "MyAntibody", ...(query === "a" ? ["tes_webapp"] : [])]
        .map(name => name === current ? `this dashboard (${name})` : name));
  }
  expect(mocks.setProfile).not.toHaveBeenCalled();
  await type("Profile name", "no-such-profile");
  expect(host.querySelector('[role="listbox"]')?.textContent).toContain("No results");
  await click("Close profile search");
  expect(host.querySelector('[role="combobox"]')?.textContent).toContain("Omics");
  await click("Search profiles");
  await type("Profile name", "main");
  await act(async () => host.querySelector('[aria-label="Profile name"]')!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })));
  expect(mocks.setProfile).toHaveBeenCalledWith(current === "default" ? "" : "default");
  expect(host.querySelector('[role="dialog"]')).toBeNull();
  const profilesLink = host.querySelector<HTMLAnchorElement>('a[aria-label="Open profiles page"]');
  expect(profilesLink?.getAttribute("href")).toBe("/profiles");
  await act(async () => profilesLink!.click());
  expect(host.querySelector("output")?.getAttribute("data-path")).toBe("/profiles");
});

it.each(["a", "b"])("searches older chat titles in profile %s, rejects stale responses and resumes only on selection", async profile => {
  vi.useFakeTimers();
  const recent = { id: "current", title: "Recent chat", last_active: 10, message_count: 2, source: "web" };
  const older = { id: "older", title: "Old Enzyme Review", last_active: 1, message_count: 2, source: "web", profile };
  const lowerMatch = { ...recent, title: "Discuss Old Enzyme Review", pinned: true };
  mocks.getSessions.mockResolvedValue({ sessions: [recent] });
  let releaseStale!: (value: unknown) => void;
  mocks.searchSessions.mockImplementation((query: string) => query === "enz"
    ? new Promise(resolve => { releaseStale = resolve; }) : Promise.resolve({ results: [older, lowerMatch] }));
  await mount(<ChatHarness profile={profile} />);
  await act(async () => vi.advanceTimersByTimeAsync(0));
  await click("Search chats");
  expect(document.activeElement).toBe(host.querySelector('[aria-label="Chat name"]'));
  await type("Chat name", "enz");
  expect(mocks.searchSessions).not.toHaveBeenCalled();
  await act(async () => vi.advanceTimersByTimeAsync(250));
  await type("Chat name", "ENZYME");
  await act(async () => vi.advanceTimersByTimeAsync(250));
  expect(mocks.searchSessions).toHaveBeenLastCalledWith("ENZYME", profile, { scope: "titles", limit: 30 });
  expect(host.textContent).toContain("Old Enzyme Review");
  expect(Array.from(host.querySelectorAll('.chat-session-row')).map(row => row.textContent))
    .toEqual([expect.stringContaining("Old Enzyme Review"), expect.stringContaining("Discuss Old Enzyme Review")]);
  await act(async () => releaseStale({ results: [{ ...recent, title: "Stale match" }] }));
  expect(host.textContent).not.toContain("Stale match");
  expect(host.querySelector('output')?.getAttribute('data-url')).toBe("?resume=current");
  await act(async () => Array.from(host.querySelectorAll('button')).find(button => button.textContent?.includes("Old Enzyme Review"))!.click());
  expect(host.querySelector('output')?.getAttribute('data-url')).toBe("?resume=older");
  await click("Close chat search");
  await act(async () => vi.advanceTimersByTimeAsync(0));
  expect(mocks.getSessions).toHaveBeenLastCalledWith(30, 0, profile, "recent");
  expect(host.textContent).toContain("Recent chat");
});
