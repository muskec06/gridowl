// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useEffect, useRef } from "react";

/** Opens a native dialog as modal; Esc and a click on the backdrop call onClose. */
export function useModal(onClose: () => void) {
  const dialog = useRef<HTMLDialogElement>(null);
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  }, [onClose]);

  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    const onCancel = (event: Event) => {
      event.preventDefault();
      close.current();
    };
    const onPointer = (event: PointerEvent) => {
      if (event.target === element) close.current();
    };
    element.showModal();
    element.addEventListener("cancel", onCancel);
    element.addEventListener("pointerdown", onPointer);
    return () => {
      element.removeEventListener("cancel", onCancel);
      element.removeEventListener("pointerdown", onPointer);
      element.close();
    };
  }, []);

  return dialog;
}
