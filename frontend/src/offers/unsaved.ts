// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useEffect } from "react";

/** What a person has typed into a draft but not stored yet. */
export interface Unsaved {
  lots: string[];
  min: string;
  max: string;
  note: string;
}

/** By offer. In memory only: looking at another page or day must not lose the edits, but they are
 * not worth keeping on the disk of a shared computer. */
const kept = new Map<number, Unsaved>();

export const unsavedOf = (offer: number): Unsaved | undefined => kept.get(offer);

/** Keeps the edits while there are any; the browser asks before the window is closed on them. */
export function useKeepUnsaved(offer: number, edits: Unsaved, dirty: boolean) {
  useEffect(() => {
    if (dirty) kept.set(offer, edits);
    else kept.delete(offer);
  });
  useEffect(() => {
    if (!dirty) return;
    const ask = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [dirty]);
}
