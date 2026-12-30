// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Send } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/Button";
import { INPUT_CLASS } from "@/components/Field";
import { explain } from "@/components/RecordForm";
import { StatusBadge } from "@/components/StatusBadge";
import { usePreferences } from "@/preferences";

/** What stands in the way of a sending, in words. */
export function Obstacles({ codes }: { codes: string[] }) {
  const { t } = usePreferences();
  if (codes.length === 0) return null;
  return (
    <ul className="space-y-2 border-b border-line p-4">
      {codes.map((code) => (
        <li key={code} className="flex items-start gap-2">
          <StatusBadge status="fail">{t("offer.error")}</StatusBadge>
          <span>{explain({ field: null, code }, t)}</span>
        </li>
      ))}
    </ul>
  );
}

interface TypeToSendProps {
  /** Says what to type; `{total}` stands for the number. */
  label: "send.type" | "notice.type";
  total: number;
  pending: boolean;
  /** Something else is still to be chosen. */
  waiting?: boolean;
  onSend: () => void;
}

/** The button works only after the total was typed: what binds is never one click away. */
export function TypeToSend({ label, total, pending, waiting = false, onSend }: TypeToSendProps) {
  const { t, locale } = usePreferences();
  const [typed, setTyped] = useState("");
  const agreed = typed.trim().replace(",", ".") === String(total) && !waiting;
  return (
    <form
      className="sticky bottom-0 flex flex-wrap items-end gap-3 border-t border-line bg-surface p-4"
      onSubmit={(event) => {
        event.preventDefault();
        if (agreed && !pending) onSend();
      }}
    >
      <label className="min-w-56 flex-1 text-xs text-muted">
        {t(label, { total: String(total).replace(".", locale === "tr" ? "," : ".") })}
        <input
          className={`${INPUT_CLASS} mt-1 text-ink`}
          inputMode="text"
          autoComplete="off"
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
        />
      </label>
      <Button variant="primary" icon={Send} type="submit" disabled={!agreed || pending}>
        {t(pending ? "send.sending" : "send.now")}
      </Button>
    </form>
  );
}
