// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useEffect } from "react";

/** What a person has typed into a draft but not stored yet, by draft. In memory only: looking at
 * another page or day must not lose the edits, but they are not worth keeping on the disk of a
 * shared computer. */
const kept = new Map<string, unknown>();

export const unsavedOf = <T>(draft: string) => kept.get(draft) as T | undefined;

/** Keeps the edits while there are any; the browser asks before the window is closed on them. */
export function useKeepUnsaved<T>(draft: string, edits: T, dirty: boolean) {
  useEffect(() => {
    if (dirty) kept.set(draft, edits);
    else kept.delete(draft);
  });
  useEffect(() => {
    if (!dirty) return;
    const ask = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [dirty]);
}
