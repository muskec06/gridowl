// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { ArrowDown, ArrowUp, Equal, type LucideIcon } from "lucide-react";
import type { MarketHour, SystemDirection } from "@/api/market";
import { formatPeriod } from "@/lib/format";
import { usePreferences } from "@/preferences";

/** Colour never stands alone: every direction has its own sign. */
export const DIRECTION: Record<SystemDirection, { icon: LucideIcon; ink: string; fill: string }> = {
  deficit: { icon: ArrowDown, ink: "text-wait", fill: "bg-wait/20" },
  balanced: { icon: Equal, ink: "text-muted", fill: "bg-raised" },
  surplus: { icon: ArrowUp, ink: "text-info", fill: "bg-info/20" },
};
const ORDER: SystemDirection[] = ["deficit", "balanced", "surplus"];

/** One cell per hour: whether the system lacked energy or had too much. */
export function DirectionStrip({ hours }: { hours: MarketHour[] }) {
  const { t } = usePreferences();
  return (
    <figure className="border-t border-line p-4">
      <figcaption className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
        <span>{t("market.direction")}</span>
        {ORDER.map((direction) => {
          const { icon: Icon, ink, fill } = DIRECTION[direction];
          const count = hours.filter((hour) => hour.direction === direction).length;
          return (
            <span key={direction} className="inline-flex items-center gap-1.5">
              <span aria-hidden className={`rounded-[2px] p-0.5 ${fill} ${ink}`}>
                <Icon size={12} />
              </span>
              {t("market.directionCount", { name: t(`market.${direction}`), hours: count })}
            </span>
          );
        })}
      </figcaption>
      <ol className="mt-3 flex gap-0.5">
        {hours.map(({ hour, direction }, i) => {
          const look = direction && DIRECTION[direction];
          const text = `${formatPeriod(i + 1)}: ${t(direction ? `market.${direction}` : "market.notOut")}`;
          return (
            <li key={hour} title={text} className="min-w-0 flex-1">
              <span className="sr-only">{text}</span>
              <span
                aria-hidden
                className={`flex h-7 items-center justify-center rounded-[2px] hover:ring-1 hover:ring-ink ${
                  look ? `${look.fill} ${look.ink}` : "border border-dashed border-line"
                }`}
              >
                {look && <look.icon size={14} />}
              </span>
              <span aria-hidden className="mt-1 block h-4 text-center text-xs text-muted">
                {i % 3 === 0 && String(i).padStart(2, "0")}
              </span>
            </li>
          );
        })}
      </ol>
    </figure>
  );
}
