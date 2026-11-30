import type { ComponentType, ReactNode } from "react";
import { cn } from "@/lib/utils";

export type StatTone = "purple" | "emerald" | "amber" | "sky" | "indigo";

export interface StatCardItem {
  id?: string;
  icon?: ComponentType<{ className?: string }>;
  tone?: StatTone;
  label: string;
  value: ReactNode;
  valueSuffix?: ReactNode;
  valueClassName?: string;
  className?: string;
}

interface StatGridProps {
  items: StatCardItem[];
  columns?: 4 | 5;
  className?: string;
}

export function StatGrid({ items, columns = 4, className }: StatGridProps) {
  return (
    <div
      className={cn(
        "boltz-stat-grid",
        columns === 5 ? "cols-5" : "cols-4",
        className,
      )}
    >
      {items.map((item, idx) => {
        const Icon = item.icon;
        return (
          <div
            key={item.id ?? `${item.label}-${idx}`}
            className={cn("boltz-stat-card", item.className)}
          >
            {Icon && (
              <div
                className={cn(
                  "boltz-stat-ico",
                  item.tone && `is-${item.tone}`,
                )}
              >
                <Icon className="h-4 w-4" />
              </div>
            )}
            <div className="flex min-w-0 flex-col">
              <span
                className={cn(
                  "boltz-stat-val",
                  item.tone && !Icon && `is-${item.tone}`,
                  item.valueClassName,
                )}
              >
                {item.value}
                {item.valueSuffix}
              </span>
              <span className="boltz-stat-lbl">{item.label}</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
