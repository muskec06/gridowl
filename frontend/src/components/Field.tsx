// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type InputHTMLAttributes, useId } from "react";

interface FieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
}

export const INPUT_CLASS =
  "h-9 max-md:h-thumb w-full rounded border border-line bg-canvas px-3 text-ink placeholder:text-muted";

export function Field({ label, className = "", ...rest }: FieldProps) {
  const id = useId();
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1 block text-xs font-medium text-muted">
        {label}
      </label>
      <input id={id} className={INPUT_CLASS} {...rest} />
    </div>
  );
}
