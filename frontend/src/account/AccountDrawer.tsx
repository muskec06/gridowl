// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { LogOut } from "lucide-react";
import { useState } from "react";
import { useChangePassword, useSignOutEverywhere } from "@/api/auth";
import { SecondFactor } from "@/account/SecondFactor";
import { ApiError } from "@/api/client";
import { Button } from "@/components/Button";
import { Drawer } from "@/components/Drawer";
import { RecordForm } from "@/components/RecordForm";
import { useToast } from "@/components/Toast";
import { usePreferences } from "@/preferences";

/** Password and sign-ins of the person. */
export function AccountDrawer({ onClose }: { onClose: () => void }) {
  const { t } = usePreferences();
  const change = useChangePassword();
  const everywhere = useSignOutEverywhere();
  const toast = useToast();
  const [differs, setDiffers] = useState(false);
  const error = differs
    ? new ApiError(422, "", [{ field: "again", code: "password_differs" }])
    : change.error;
  const save = (values: Record<string, unknown>) => {
    const [old, chosen] = [String(values.old), String(values.new)];
    setDiffers(chosen !== values.again);
    if (chosen !== values.again) return;
    change.mutate(
      { old, new: chosen },
      {
        onSuccess: () => {
          toast("ok", t("account.changed"));
          onClose();
        },
      },
    );
  };
  return (
    <Drawer title={t("account.title")} onClose={onClose}>
      <SecondFactor />
      <section className="space-y-2 border-b border-line p-4">
        <p className="text-muted">{t("account.everywhereHint")}</p>
        <Button icon={LogOut} disabled={everywhere.isPending} onClick={() => everywhere.mutate()}>
          {t("account.everywhere")}
        </Button>
      </section>
      <RecordForm
        fields={[
          { name: "old", label: t("account.old"), type: "password", required: true },
          {
            name: "new",
            label: t("account.new"),
            type: "password",
            required: true,
            hint: t("account.rule"),
          },
          { name: "again", label: t("account.again"), type: "password", required: true },
        ]}
        initial={{}}
        submitLabel={t("account.change")}
        pending={change.isPending}
        error={error}
        onSubmit={save}
        onCancel={onClose}
      />
    </Drawer>
  );
}
