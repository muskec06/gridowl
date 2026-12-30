// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type CollectionName, type Collections, useSave } from "@/api/masterData";
import { Drawer } from "@/components/Drawer";
import { RecordForm } from "@/components/RecordForm";
import { useToast } from "@/components/Toast";
import { usePreferences } from "@/preferences";
import { COLLECTIONS, useFormFields } from "./collections";

interface RecordDrawerProps<N extends CollectionName> {
  collection: N;
  /** The record to edit, or null for a new one. */
  record: Collections[N] | null;
  onClose: () => void;
}

export function RecordDrawer<N extends CollectionName>(props: RecordDrawerProps<N>) {
  const { collection, record, onClose } = props;
  const { t } = usePreferences();
  const toast = useToast();
  const spec = COLLECTIONS[collection];
  const fields = useFormFields(collection);
  const save = useSave(collection);
  // selects need their options before the first render to keep the chosen value
  const ready = fields.every(
    (f) => f.type !== "select" || !record || f.options?.length || !(record as never)[f.name],
  );
  return (
    <Drawer title={record ? t("form.edit") : t(spec.add)} onClose={onClose}>
      {ready && (
        <RecordForm
          fields={fields}
          initial={(record as Record<string, unknown> | null) ?? spec.defaults}
          pending={save.isPending}
          error={save.error}
          onCancel={onClose}
          onSubmit={(body) =>
            save.mutate(
              { id: record?.id ?? null, body },
              {
                onSuccess: () => {
                  toast("ok", t("form.saved"));
                  onClose();
                },
              },
            )
          }
        />
      )}
    </Drawer>
  );
}
