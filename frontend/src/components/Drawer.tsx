// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { X } from "lucide-react";
import type { ReactNode } from "react";
import { usePreferences } from "@/preferences";
import { IconButton } from "./Button";
import { useModal } from "./useModal";

interface DrawerProps {
  title: string;
  onClose: () => void;
  width?: "normal" | "wide";
  children: ReactNode;
}

/** Panel at the right edge. The native dialog keeps the focus inside. */
export function Drawer({ title, onClose, width = "normal", children }: DrawerProps) {
  const { t } = usePreferences();
  const dialog = useModal(onClose);

  return (
    <dialog
      ref={dialog}
      aria-label={title}
      className={`fixed inset-y-0 left-auto right-0 m-0 h-dvh max-h-none max-w-full max-md:w-full border-l border-line bg-surface text-ink backdrop:bg-canvas/70 ${width === "wide" ? "w-[880px]" : "w-[440px]"}`}
    >
      <div className="flex h-full flex-col">
        <div className="flex h-12 shrink-0 max-md:h-14 items-center justify-between border-b border-line px-4">
          <h2 className="text-base font-semibold">{title}</h2>
          <IconButton icon={X} label={t("state.dismiss")} onClick={onClose} />
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>
      </div>
    </dialog>
  );
}
