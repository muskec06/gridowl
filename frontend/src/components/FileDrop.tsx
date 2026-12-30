// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { FileUp } from "lucide-react";
import { type DragEvent, useId, useState } from "react";

interface FileDropProps {
  label: string;
  hint: string;
  accept: string;
  disabled?: boolean;
  onFiles: (files: File[]) => void;
}

/** Area that takes files by drop, click or keyboard. */
export function FileDrop({ label, hint, accept, disabled = false, onFiles }: FileDropProps) {
  const id = useId();
  const [over, setOver] = useState(false);

  const drop = (event: DragEvent) => {
    event.preventDefault();
    setOver(false);
    const files = [...event.dataTransfer.files];
    if (!disabled && files.length) onFiles(files);
  };

  return (
    // dropping is an extra; the input inside serves click and keyboard
    // oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
    <label
      htmlFor={id}
      onDragOver={(event) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
      className={`flex cursor-pointer flex-col items-center gap-1 rounded border border-dashed px-6 py-8 text-center transition-colors focus-within:outline focus-within:outline-2 focus-within:outline-accent ${over ? "border-accent bg-accent/[0.12]" : "border-line hover:bg-raised"}`}
    >
      <FileUp size={24} aria-hidden className="mb-1 text-muted" />
      <span className="font-medium">{label}</span>
      <span className="text-muted">{hint}</span>
      <input
        id={id}
        type="file"
        multiple
        accept={accept}
        disabled={disabled}
        className="sr-only"
        onChange={(event) => {
          const files = [...(event.target.files ?? [])];
          event.target.value = ""; // the same files can be chosen again
          if (files.length) onFiles(files);
        }}
      />
    </label>
  );
}
