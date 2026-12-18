// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { SidebarNavIcon } from "./SidebarNavIcons";

function DummyFallback({ className }: { className?: string }) {
  return <span data-testid="fallback-icon" className={className} />;
}

let container: HTMLDivElement;
let root: Root;
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

describe("SidebarNavIcon plugin animations", () => {
  beforeEach(() => {
    container = document.createElement("div");
    document.body.append(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  it("renders dedicated animated SVGs for /science and named plugin icons", async () => {
    await act(async () => {
      root.render(
        <div>
          <SidebarNavIcon path="/science" animTick={1} fallbackIcon={DummyFallback} />
          <SidebarNavIcon path="/custom-sparkles" iconName="Sparkles" animTick={1} fallbackIcon={DummyFallback} />
          <SidebarNavIcon path="/custom-db" iconName="Database" animTick={1} fallbackIcon={DummyFallback} />
          <SidebarNavIcon path="/custom-globe" iconName="Globe" animTick={1} fallbackIcon={DummyFallback} />
        </div>,
      );
    });

    expect(container.querySelectorAll("svg.boltz-svg-ico")).toHaveLength(4);
    expect(container.querySelector('[data-testid="fallback-icon"]')).toBeNull();
  });

  it("falls back gracefully when a plugin icon name is unmapped", async () => {
    await act(async () => {
      root.render(
        <SidebarNavIcon
          path="/custom-unknown"
          iconName="UnmappedPluginIcon"
          animTick={0}
          fallbackIcon={DummyFallback}
        />,
      );
    });

    expect(container.querySelector('[data-testid="fallback-icon"]')).not.toBeNull();
  });
});
