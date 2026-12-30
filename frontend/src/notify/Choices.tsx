// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import {
  KINDS,
  type NotificationSettings,
  useNotificationSettings,
  useSaveNotificationSettings,
} from "@/api/notifications";
import { ErrorState } from "@/components/ErrorState";
import { explainError } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

/** What the signed-in person is told; every switch is stored at once. */
export function Choices() {
  const { t } = usePreferences();
  const toast = useToast();
  const query = useNotificationSettings();
  const save = useSaveNotificationSettings();
  if (query.isPending) {
    return (
      <Card>
        <SkeletonRows rows={5} />
      </Card>
    );
  }
  if (query.isError) {
    return (
      <Card>
        <ErrorState onRetry={() => void query.refetch()} />
      </Card>
    );
  }
  const { email, muted, mail_server: server } = query.data;
  const store = (change: Partial<NotificationSettings>) =>
    save.mutate(
      { email, muted, ...change },
      {
        onSuccess: () => toast("ok", t("form.saved")),
        onError: (error) => toast("fail", explainError(error, t)),
      },
    );
  const choice = (label: string, checked: boolean, onChange: () => void, disabled = false) => (
    <label className="flex items-center gap-3">
      <input
        type="checkbox"
        className="accent-accent"
        checked={checked}
        disabled={disabled || save.isPending}
        onChange={onChange}
      />
      {label}
    </label>
  );
  return (
    <Card>
      <h2 className="border-b border-line px-4 py-4 text-base font-semibold">
        {t("notify.choose")}
      </h2>
      <ul className="space-y-3 p-4">
        {KINDS.map((kind) => (
          <li key={kind}>
            {choice(t(`notify.${kind}`), !muted.includes(kind), () =>
              store({
                muted: muted.includes(kind) ? muted.filter((k) => k !== kind) : [...muted, kind],
              }),
            )}
          </li>
        ))}
      </ul>
      <div className="space-y-1 border-t border-line p-4">
        {choice(t("notify.byMail"), email && server, () => store({ email: !email }), !server)}
        <p className="text-xs text-muted">{t(server ? "notify.mailHint" : "notify.noServer")}</p>
      </div>
    </Card>
  );
}
