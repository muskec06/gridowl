// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Sending } from "@/api/marketOffer";
import type { Status } from "@/components/StatusBadge";
import type { MessageKey } from "@/i18n/en";

/** How the outcome of a sending is shown. */
export const SENDING_LOOK: Record<Sending["state"], { status: Status; label: MessageKey }> = {
  sending: { status: "wait", label: "send.sending" },
  unknown: { status: "fail", label: "send.unknown" },
  confirmed: { status: "ok", label: "send.confirmed" },
  different: { status: "fail", label: "send.different" },
  failed: { status: "fail", label: "send.failed" },
};
