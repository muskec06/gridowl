// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { LucideIcon } from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { IconButton } from "./Button";

interface MenuProps {
  icon: LucideIcon;
  label: string;
  /** Small number on the icon; none at 0. */
  badge?: number;
  wide?: boolean;
  children: (close: () => void) => ReactNode;
}

/** Icon button that opens a small panel; Esc or a click outside closes it. */
export function Menu({ icon, label, badge = 0, wide = false, children }: MenuProps) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const close = () => setOpen(false);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      root.current?.querySelector("button")?.focus();
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div ref={root} className="relative">
      <IconButton icon={icon} label={label} aria-expanded={open} onClick={() => setOpen(!open)} />
      {badge > 0 && (
        <span
          aria-hidden
          className="pointer-events-none absolute -right-0.5 -top-0.5 min-w-4 rounded-full bg-fail px-1 text-center text-[10px] font-semibold leading-4 text-canvas"
        >
          {badge > 99 ? "99+" : badge}
        </span>
      )}
      {open && (
        <div
          className={`absolute right-0 top-full z-40 mt-2 max-md:fixed max-md:inset-x-2 max-md:top-14 max-md:w-auto ${wide ? "w-96" : "w-64"} rounded border border-line bg-surface p-1`}
        >
          {children(close)}
        </div>
      )}
    </div>
  );
}
