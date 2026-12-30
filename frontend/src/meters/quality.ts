// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Bucket } from "@/api/readings";
import type { Status } from "@/components/StatusBadge";
import type { MessageKey } from "@/i18n/en";

export type BucketQuality = "measured" | "estimated" | "filled" | "partial" | "missing";

/** The weakest link of a bucket decides. */
export function qualityOf(bucket: Bucket): BucketQuality {
  if (bucket.present === 0) return "missing";
  if (bucket.present < bucket.expected) return "partial";
  if (bucket.filled > 0) return bucket.filled === bucket.expected ? "filled" : "partial";
  return bucket.estimated > 0 ? "estimated" : "measured";
}

export const isProvisional = (quality: BucketQuality) =>
  quality === "filled" || quality === "partial";

export const QUALITY: Record<BucketQuality, { status: Status; label: MessageKey }> = {
  measured: { status: "ok", label: "quality.measured" },
  estimated: { status: "info", label: "quality.estimated" },
  filled: { status: "wait", label: "quality.filled" },
  partial: { status: "wait", label: "quality.partial" },
  missing: { status: "fail", label: "quality.missing" },
};
