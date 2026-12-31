// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { Pencil } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import { type Channel, type Gateway, type Quantity, QUANTITIES, UNIT, useNameChannel } from "@/api/gateways";
import { useCollection } from "@/api/masterData";
import { IconButton } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { Drawer } from "@/components/Drawer";
import { RecordForm } from "@/components/RecordForm";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { formatDateTime, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

/** Meters and plants in one list: "meter:5", "plant:2". */
function usePlaces() {
  const meters = useCollection("meters").data ?? [];
  const plants = useCollection("plants").data ?? [];
  return [
    ...meters.map((row) => ({ value: `meter:${row.id}`, label: row.name })),
    ...plants.map((row) => ({ value: `plant:${row.id}`, label: row.name })),
  ];
}

const unit = (row: Channel) => (row.quantity ? UNIT[row.quantity] : "");

const placeOf = (channel: Channel) => {
  if (channel.meter_id !== null) return `meter:${channel.meter_id}`;
  return channel.plant_id !== null ? `plant:${channel.plant_id}` : "";
};

function ChannelDrawer({ channel, onClose }: { channel: Channel; onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const save = useNameChannel();
  const places = usePlaces();
  return (
    <Drawer title={channel.tag} onClose={onClose}>
      <RecordForm
        fields={[
          {
            name: "quantity",
            label: t("field.quantity"),
            type: "select",
            hint: t("field.quantityHint"),
            options: QUANTITIES.map((value) => ({
              value,
              label: `${t(`field.${value}`)}${UNIT[value] && ` (${UNIT[value]})`}`,
            })),
          },
          { name: "place", label: t("field.place"), type: "select", options: places },
          {
            name: "multiplier",
            label: t("field.multiplier"),
            type: "number",
            required: true,
            hint: t("field.multiplierHint"),
          },
          ...(channel.quantity
            ? [
                {
                  name: "multiplier_from",
                  label: t("field.multiplierFrom"),
                  type: "date" as const,
                  hint: t("field.multiplierFromHint"),
                },
              ]
            : []),
        ]}
        initial={{ ...channel, place: placeOf(channel) }}
        pending={save.isPending}
        error={save.error}
        onCancel={onClose}
        onSubmit={(values) => {
          const [kind, id] = String(values.place ?? "").split(":");
          save.mutate(
            {
              id: channel.id,
              body: {
                quantity: values.quantity as Quantity | null,
                multiplier: Number(values.multiplier),
                multiplier_from: (values.multiplier_from ?? null) as string | null,
                meter_id: kind === "meter" ? Number(id) : null,
                plant_id: kind === "plant" ? Number(id) : null,
              },
            },
            {
              onSuccess: () => {
                toast("ok", t("form.saved"));
                onClose();
              },
            },
          );
        }}
      />
    </Drawer>
  );
}

/** What a gateway sends, and what each value means. */
export function Channels({ gateway }: { gateway: Gateway }) {
  const { t, locale } = usePreferences();
  const [open, setOpen] = useState<Channel | null>(null);
  const canEdit = useMe().data?.role !== "viewer";
  const names = new Map(usePlaces().map(({ value, label }) => [value, label]));
  const columns: ColumnDef<Channel, unknown>[] = [
    { id: "tag", header: t("field.tag"), accessorFn: (row) => row.tag },
    {
      id: "quantity",
      header: t("field.quantity"),
      accessorFn: (row) => (row.quantity ? t(`field.${row.quantity}`) : t("field.unnamed")),
      cell: ({ row: { original: row }, getValue }) =>
        row.quantity ? (
          (getValue() as string)
        ) : (
          <StatusBadge status="wait">{t("field.unnamed")}</StatusBadge>
        ),
    },
    {
      id: "place",
      header: t("field.place"),
      accessorFn: (row) => names.get(placeOf(row)) ?? "–",
    },
    {
      id: "value",
      header: t("field.last"),
      meta: { numeric: true },
      accessorFn: (row) => row.last_value,
      cell: ({ row: { original: row } }) =>
        `${formatNumber(row.last_value === null ? null : row.last_value * row.multiplier, locale)} ${unit(row)}`,
    },
    {
      id: "at",
      header: t("field.lastAt"),
      accessorFn: (row) => row.last_at,
      cell: ({ row: { original: row } }) => (row.last_at ? formatDateTime(row.last_at, locale) : "–"),
    },
    {
      id: "event",
      header: t("field.event"),
      accessorFn: (row) => (row.last_event ? t(`field.event.${row.last_event.kind}`) : ""),
      cell: ({ row: { original: row }, getValue }) =>
        row.last_event && (
          <span
            title={`${formatNumber(row.last_event.before, locale)} → ${formatNumber(row.last_event.after, locale)}`}
          >
            {getValue() as string}{" "}
            <span className="text-xs text-muted">{formatDateTime(row.last_event.at, locale)}</span>
          </span>
        ),
    },
  ];
  if (canEdit) {
    columns.push({
      id: "edit",
      header: "",
      meta: { action: true },
      cell: ({ row: { original: row } }) => (
        <IconButton
          icon={Pencil}
          label={t("field.name", { tag: row.tag })}
          onClick={() => setOpen(row)}
        />
      ),
    });
  }
  return (
    <>
      <DataTable
        name={`channels-${gateway.id}`}
        rows={gateway.channels}
        columns={columns}
        rowId={(row) => String(row.id)}
        toolbar={gateway.channels.length > 12}
        empty={<p className="px-4 py-3 text-muted">{t("field.noChannel")}</p>}
      />
      {open && <ChannelDrawer channel={open} onClose={() => setOpen(null)} />}
    </>
  );
}
