// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { X } from "lucide-react";
import { createContext, type ReactNode, useCallback, useContext, useRef, useState } from "react";
import { usePreferences } from "@/preferences";
import { IconButton } from "./Button";
import { type Status, StatusBadge } from "./StatusBadge";

interface ToastItem {
  id: number;
  status: Status;
  text: string;
}

type ShowToast = (status: Status, text: string) => void;
const Context = createContext<ShowToast | null>(null);
const VISIBLE_MS = 6000;

/** Short messages at the bottom right. Failures stay until they are dismissed. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const { t } = usePreferences();
  const [items, setItems] = useState<ToastItem[]>([]);
  const nextId = useRef(1);

  const dismiss = useCallback((id: number) => {
    setItems((current) => current.filter((item) => item.id !== id));
  }, []);

  const show = useCallback<ShowToast>(
    (status, text) => {
      const id = nextId.current++;
      setItems((current) => [...current.slice(-3), { id, status, text }]);
      if (status !== "fail") setTimeout(() => dismiss(id), VISIBLE_MS);
    },
    [dismiss],
  );

  const label = {
    ok: t("status.done"),
    wait: t("status.waiting"),
    fail: t("status.failed"),
    info: t("status.info"),
  };
  return (
    <Context.Provider value={show}>
      {children}
      <div aria-live="polite" className="fixed bottom-4 right-4 z-50 flex w-96 flex-col gap-2">
        {items.map((item) => (
          <div
            key={item.id}
            className="flex items-start gap-3 rounded border border-line bg-surface p-3"
          >
            <StatusBadge status={item.status}>{label[item.status]}</StatusBadge>
            <p className="min-w-0 flex-1 break-words">{item.text}</p>
            <IconButton
              icon={X}
              label={t("state.dismiss")}
              className="-m-1 h-6 w-6"
              onClick={() => dismiss(item.id)}
            />
          </div>
        ))}
      </div>
    </Context.Provider>
  );
}

export function useToast(): ShowToast {
  const show = useContext(Context);
  if (!show) throw new Error("ToastProvider is missing");
  return show;
}
