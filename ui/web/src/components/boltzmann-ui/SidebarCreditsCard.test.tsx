// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProfileContext } from "@/contexts/profile-context";
import { ChatTranscript } from "@/components/chat/ChatTranscript";
import { BOLTZ_AUTH_UPDATED_EVENT, BOLTZ_CREDITS_EVENT, type BoltzmannAuthUpdatedDetail } from "@/lib/boltzmann-usage-footer";
import type { WebChatState } from "@/lib/web-chat-state";

const fetchJSONMock = vi.fn();

vi.mock("@/lib/api", () => ({
  fetchJSON: (...args: unknown[]) => fetchJSONMock(...args),
}));

vi.mock("@/components/boltzmann-ui/AnimatedB", () => ({
  default: () => <div data-testid="animated-b" />,
}));

import { SidebarCreditsCard } from "./SidebarCreditsCard";

let container: HTMLDivElement;
let root: Root;
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

async function flush() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 10));
  });
}

describe("SidebarCreditsCard", () => {
  beforeEach(() => {
    fetchJSONMock.mockReset();
    container = document.createElement("div");
    document.body.append(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  it("displays credits from /api/plugins/boltzmann/status?verify=true without letting historical chat footers overwrite them", async () => {
    fetchJSONMock.mockResolvedValueOnce({ authorized: true, verified: true, credits: 250.5 });

    const historicalState: WebChatState = {
      messages: [
        {
          id: "msg-1",
          role: "assistant",
          text: [
            "Old reply",
            "",
            "Token usage: input 10 · output 5 · total 15",
            "Input credits: 0.10 · Output credits: 0.05 · Total credits: 0.15 Available Credits: 12.00",
            "Type /usage to view detailed token usage, credits, and account information.",
          ].join("\n"),
        },
      ],
      stream: "",
      status: "",
      busy: false,
      error: "",
    };

    await act(async () => {
      root.render(
        <MemoryRouter>
          <ProfileContext.Provider
            value={{
              profile: "main",
              currentProfile: "main",
              profiles: ["main"],
              setProfile: vi.fn(),
            }}
          >
            <SidebarCreditsCard onNavigate={vi.fn()} />
            <ChatTranscript state={historicalState} onSuggestion={vi.fn()} />
          </ProfileContext.Provider>
        </MemoryRouter>,
      );
    });
    await flush();

    expect(fetchJSONMock).toHaveBeenCalledWith(
      "/api/plugins/boltzmann/status?profile=main&verify=true",
    );
    expect(container.querySelector(".boltz-sb-credits-val")?.textContent).toBe("250.50");
    expect(container.textContent).toContain("Old reply");
    expect(container.textContent).not.toContain("Available Credits: 12.00");

    fetchJSONMock.mockResolvedValueOnce({ authorized: true, verified: true, credits: 248.25 });
    const busyState: WebChatState = { ...historicalState, busy: true };
    await act(async () => {
      root.render(
        <MemoryRouter>
          <ProfileContext.Provider
            value={{
              profile: "main",
              currentProfile: "main",
              profiles: ["main"],
              setProfile: vi.fn(),
            }}
          >
            <SidebarCreditsCard onNavigate={vi.fn()} />
            <ChatTranscript state={busyState} onSuggestion={vi.fn()} />
          </ProfileContext.Provider>
        </MemoryRouter>,
      );
    });
    await act(async () => {
      root.render(
        <MemoryRouter>
          <ProfileContext.Provider
            value={{
              profile: "main",
              currentProfile: "main",
              profiles: ["main"],
              setProfile: vi.fn(),
            }}
          >
            <SidebarCreditsCard onNavigate={vi.fn()} />
            <ChatTranscript state={{ ...historicalState, busy: false }} onSuggestion={vi.fn()} />
          </ProfileContext.Provider>
        </MemoryRouter>,
      );
    });
    await flush();

    expect(fetchJSONMock).toHaveBeenCalledTimes(2);
    expect(container.querySelector(".boltz-sb-credits-val")?.textContent).toBe("248.25");
  });

  it("updates credits from auth events and preserves zero balances", async () => {
    fetchJSONMock.mockResolvedValueOnce({ authorized: true, verified: true, credits: 10 });

    await act(async () => {
      root.render(
        <MemoryRouter>
          <ProfileContext.Provider
            value={{
              profile: "alt",
              currentProfile: "alt",
              profiles: ["alt"],
              setProfile: vi.fn(),
            }}
          >
            <SidebarCreditsCard onNavigate={vi.fn()} />
          </ProfileContext.Provider>
        </MemoryRouter>,
      );
    });
    await flush();
    expect(container.querySelector(".boltz-sb-credits-val")?.textContent).toBe("10.00");

    await act(async () => {
      window.dispatchEvent(
        new CustomEvent<BoltzmannAuthUpdatedDetail>(BOLTZ_AUTH_UPDATED_EVENT, {
          detail: { profile: "alt", authorized: true, verified: true, credits: 0 },
        }),
      );
    });
    expect(container.querySelector(".boltz-sb-credits-val")?.textContent).toBe("0.00");

    fetchJSONMock.mockResolvedValueOnce({ authorized: true, verified: true, credits: 42 });
    await act(async () => {
      window.dispatchEvent(new Event(BOLTZ_CREDITS_EVENT));
    });
    await flush();
    expect(container.querySelector(".boltz-sb-credits-val")?.textContent).toBe("42.00");
  });
});
