// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type Rules as RulesOf, useChangeRules, useRules } from "@/api/secondFactor";
import { ErrorState } from "@/components/ErrorState";
import { explainError } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

const RULES = ["second_factor_required", "separate_approval"] as const;

/** Rules of the organization about its people; each takes effect when it is ticked. */
export function Rules() {
  const { t } = usePreferences();
  const toast = useToast();
  const rules = useRules();
  const change = useChangeRules();
  const put = (values: RulesOf) =>
    change.mutate(values, {
      onSuccess: () => toast("ok", t("form.saved")),
      onError: (error) => toast("fail", explainError(error, t)),
    });
  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">{t("rules.title")}</h2>
      {rules.isPending ? (
        <SkeletonRows rows={2} />
      ) : rules.isError ? (
        <ErrorState onRetry={() => void rules.refetch()} />
      ) : (
        <div className="divide-y divide-line">
          {RULES.map((name) => (
            <label key={name} className="flex items-start gap-3 px-4 py-3">
              <input
                type="checkbox"
                className="mt-1 accent-accent"
                checked={rules.data[name]}
                disabled={change.isPending}
                onChange={(event) => put({ ...rules.data, [name]: event.target.checked })}
              />
              <span>
                {t(`rules.${name}`)}
                <span className="block text-muted">{t(`rules.${name}.hint`)}</span>
              </span>
            </label>
          ))}
        </div>
      )}
    </Card>
  );
}
