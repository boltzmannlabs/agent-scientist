import type { ComponentType } from "react";

export interface ShellNavItem {
  icon: ComponentType<{ className?: string }>;
  iconName?: string;
  label: string;
  labelKey?: string;
  path: string;
}

export interface ShellNavGroup {
  id: string;
  title: string;
  items: ShellNavItem[];
}

const ROUTE_GROUP_MAP: Record<string, { group: string; order: number }> = {
  "/chat": { group: "workspace", order: 1 },
  "/sessions": { group: "workspace", order: 2 },
  "/files": { group: "workspace", order: 3 },
  "/analytics": { group: "workspace", order: 4 },
  "/models": { group: "intelligence", order: 1 },
  "/skills": { group: "intelligence", order: 2 },
  // "/boltzmann": { group: "intelligence", order: 3 },
  "/plugins": { group: "intelligence", order: 4 },
  "/mcp": { group: "intelligence", order: 5 },
  "/cron": { group: "automation", order: 1 },
  "/channels": { group: "automation", order: 2 },
  "/webhooks": { group: "automation", order: 3 },
  "/pairing": { group: "automation", order: 4 },
  "/profiles": { group: "system", order: 1 },
  "/config": { group: "system", order: 2 },
  "/env": { group: "system", order: 3 },
  "/logs": { group: "system", order: 4 },
  "/system": { group: "system", order: 5 },
  "/manual": { group: "system", order: 6 },
};

const GROUP_META: Array<{ id: string; title: string }> = [
  { id: "workspace", title: "WORKSPACE" },
  { id: "intelligence", title: "INTELLIGENCE" },
  { id: "automation", title: "AUTOMATION" },
  { id: "system", title: "SYSTEM" },
];

export function groupCoreNavItems(items: ShellNavItem[]): ShellNavGroup[] {
  const buckets = new Map<string, ShellNavItem[]>();
  for (const meta of GROUP_META) {
    buckets.set(meta.id, []);
  }

  for (const item of items) {
    const spec = ROUTE_GROUP_MAP[item.path];
    const groupId = spec ? spec.group : "system";
    buckets.get(groupId)!.push(item);
  }

  return GROUP_META.map((meta) => {
    const groupItems = buckets.get(meta.id) ?? [];
    groupItems.sort((a, b) => {
      const oa = ROUTE_GROUP_MAP[a.path]?.order ?? 99;
      const ob = ROUTE_GROUP_MAP[b.path]?.order ?? 99;
      return oa - ob;
    });
    return {
      id: meta.id,
      title: meta.title,
      items: groupItems,
    };
  }).filter((group) => group.items.length > 0);
}
