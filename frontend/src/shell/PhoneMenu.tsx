// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Menu as MenuIcon, X } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import { IconButton } from "@/components/Button";
import { useModal } from "@/components/useModal";
import { HealthDots } from "@/masterData/Connections";
import { usePreferences } from "@/preferences";
import { NavLinks } from "./NavLinks";

function Panel({ onClose }: { onClose: () => void }) {
  const { t } = usePreferences();
  const me = useMe().data;
  const dialog = useModal(onClose);
  return (
    <dialog
      ref={dialog}
      aria-label={t("nav.label")}
      className="fixed inset-y-0 left-0 right-auto m-0 h-dvh max-h-none w-72 max-w-[85vw] border-r border-line bg-surface p-0 text-ink backdrop:bg-canvas/70"
    >
      <div className="flex h-full flex-col">
        <div className="flex items-center justify-between border-b border-line py-0.5 pl-4 pr-1">
          <span className="truncate text-base font-semibold">{me?.organization.name}</span>
          <IconButton icon={X} label={t("state.dismiss")} onClick={onClose} />
        </div>
        <nav aria-label={t("nav.label")} className="flex-1 overflow-y-auto p-2">
          <NavLinks onGo={onClose} />
        </nav>
        <div className="border-t border-line p-2">
          <HealthDots onGo={onClose} />
        </div>
      </div>
    </dialog>
  );
}

/** The side menu of a small screen, behind a button. */
export function PhoneMenu() {
  const { t } = usePreferences();
  const [open, setOpen] = useState(false);
  return (
    <div className="md:hidden">
      <IconButton icon={MenuIcon} label={t("nav.open")} onClick={() => setOpen(true)} />
      {open && <Panel onClose={() => setOpen(false)} />}
    </div>
  );
}
