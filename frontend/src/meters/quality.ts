// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Bucket, Step } from "@/api/readings";
import type { Status } from "@/components/StatusBadge";
import type { MessageKey } from "@/i18n/en";

export type BucketQuality = "measured" | "estimated" | "field" | "filled" | "partial" | "missing";

/** The weakest link of a bucket decides. */
export function qualityOf(bucket: Bucket): BucketQuality {
  if (bucket.present === 0) return "missing";
  if (bucket.present < bucket.expected) return "partial";
  if (bucket.field > 0 && bucket.field === bucket.expected) return "field";
  if (bucket.filled > 0) return bucket.filled === bucket.expected ? "filled" : "partial";
  return bucket.estimated > 0 ? "estimated" : "measured";
}

export const isProvisional = (quality: BucketQuality) =>
  quality === "field" || quality === "filled" || quality === "partial";

export const QUALITY: Record<BucketQuality, { status: Status; label: MessageKey }> = {
  measured: { status: "ok", label: "quality.measured" },
  estimated: { status: "info", label: "quality.estimated" },
  field: { status: "wait", label: "quality.field" },
  filled: { status: "wait", label: "quality.filled" },
  partial: { status: "wait", label: "quality.partial" },
  missing: { status: "fail", label: "quality.missing" },
};

/** From the first to the last bucket that has a value. */
export function arrivedSpan<B extends Bucket>(buckets: B[]): B[] {
  const first = buckets.findIndex((bucket) => bucket.present > 0);
  const last = buckets.findLastIndex((bucket) => bucket.present > 0);
  return first < 0 ? [] : buckets.slice(first, last + 1);
}

/** Step of an answer, read from the distance of its buckets. */
export function stepOf(buckets: Bucket[]): Step {
  const [first, second] = buckets;
  if (!first || !second) return "day";
  const hours = (Date.parse(second.start) - Date.parse(first.start)) / 3_600_000;
  if (hours <= 1) return "hour";
  return hours <= 25 ? "day" : "month";
}
