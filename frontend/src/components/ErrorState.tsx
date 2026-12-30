// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { CircleAlert, RotateCw } from "lucide-react";
import { usePreferences } from "@/preferences";
import { Button } from "./Button";

interface ErrorStateProps {
  title?: string;
  text?: string;
  onRetry?: () => void;
}

export function ErrorState({ title, text, onRetry }: ErrorStateProps) {
  const { t } = usePreferences();
  return (
    <div role="alert" className="flex flex-col items-center gap-1 px-6 py-16 text-center">
      <CircleAlert size={24} aria-hidden className="mb-2 text-fail" />
      <h2 className="text-base font-semibold">{title ?? t("state.errorTitle")}</h2>
      <p className="max-w-md text-muted">{text ?? t("state.errorText")}</p>
      {onRetry && (
        <Button icon={RotateCw} className="mt-4" onClick={onRetry}>
          {t("state.retry")}
        </Button>
      )}
    </div>
  );
}
