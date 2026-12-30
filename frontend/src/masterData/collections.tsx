// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { useQueries } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "@/api/client";
import type { CollectionName, Collections } from "@/api/masterData";
import type { FormField } from "@/components/RecordForm";
import { StatusBadge } from "@/components/StatusBadge";
import type { MessageKey } from "@/i18n/en";
import { formatDate, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

type Reference = "parties" | "sites" | "settlement-units" | "meters" | "connector-accounts";

interface FieldSpec {
  name: string;
  label: MessageKey;
  type: FormField["type"];
  required?: boolean;
  hint?: MessageKey;
  /** Fixed choices: value → label. */
  choices?: Record<string, MessageKey>;
  /** The value is the id of a record in another collection. */
  reference?: Reference;
  /** Only records of this direction or kind can be chosen. */
  only?: "consumption" | "generation" | "aril";
  digits?: number;
  /** Column shown only when picked. */
  hidden?: boolean;
}

const DIRECTION: Record<string, MessageKey> = {
  consumption: "md.consumption",
  generation: "md.generation",
};

interface CollectionSpec {
  title: MessageKey;
  add: MessageKey;
  defaults: Record<string, unknown>;
  fields: FieldSpec[];
}

/** Fields of every master data form; the tables show the same fields as columns. */
export const COLLECTIONS: Record<CollectionName, CollectionSpec> = {
  parties: {
    title: "md.parties",
    add: "md.addParty",
    defaults: {},
    fields: [
      { name: "name", label: "md.name", type: "text", required: true },
      { name: "code", label: "md.eic", type: "text" },
      {
        name: "role",
        label: "md.role",
        type: "select",
        choices: { generator: "md.generator", wholesale: "md.wholesale", retail: "md.retail" },
      },
    ],
  },
  sites: {
    title: "md.sites",
    add: "md.addSite",
    defaults: {},
    fields: [
      { name: "name", label: "md.name", type: "text", required: true },
      { name: "latitude", label: "md.latitude", type: "number", required: true, digits: 4 },
      { name: "longitude", label: "md.longitude", type: "number", required: true, digits: 4 },
    ],
  },
  "settlement-units": {
    title: "md.units",
    add: "md.addUnit",
    defaults: { direction: "consumption" },
    fields: [
      { name: "name", label: "md.name", type: "text", required: true },
      { name: "direction", label: "md.direction", type: "select", required: true, choices: DIRECTION },
      { name: "party_id", label: "md.owner", type: "select", required: true, reference: "parties" },
      { name: "code", label: "md.eic", type: "text" },
      {
        name: "tpys_number",
        label: "md.tpysNumber",
        hint: "md.tpysNumberHint",
        type: "number",
        digits: 0,
        hidden: true,
      },
    ],
  },
  memberships: {
    title: "md.memberships",
    add: "md.addMembership",
    defaults: {},
    fields: [
      {
        name: "settlement_unit_id",
        label: "md.unit",
        type: "select",
        required: true,
        reference: "settlement-units",
      },
      {
        name: "acting_party_id",
        label: "md.acting",
        type: "select",
        required: true,
        reference: "parties",
        hint: "md.actingHint",
      },
      { name: "valid_from", label: "md.from", type: "date", required: true },
      { name: "valid_to", label: "md.to", type: "date", hint: "md.toHint" },
    ],
  },
  meters: {
    title: "nav.meters",
    add: "md.addMeter",
    defaults: { kind: "consumption", source: "excel", multiplier: 1, arrival_hours: 3, active: true },
    fields: [
      { name: "name", label: "md.name", type: "text", required: true },
      { name: "external_id", label: "md.portalId", type: "text", required: true, hint: "md.portalIdHint" },
      { name: "kind", label: "md.direction", type: "select", required: true, choices: DIRECTION },
      {
        name: "source",
        label: "md.source",
        type: "select",
        required: true,
        choices: { excel: "md.sourceExcel", aril: "md.sourceAril" },
      },
      { name: "serial", label: "md.serial", type: "text", hidden: true },
      { name: "code", label: "md.eic", hint: "md.meterEicHint", type: "text", hidden: true },
      {
        name: "multiplier",
        hint: "md.multiplierHint",
        label: "md.multiplier", type: "number", required: true, digits: 0, hidden: true },
      {
        name: "arrival_hours",
        label: "md.arrival",
        hint: "md.arrivalHint",
        type: "number",
        required: true,
        digits: 0,
        hidden: true,
      },
      { name: "site_id", label: "md.site", type: "select", reference: "sites" },
      { name: "settlement_unit_id", label: "md.unit", type: "select", reference: "settlement-units" },
      {
        name: "connector_account_id",
        label: "md.connection",
        hint: "md.connectionHint",
        type: "select",
        reference: "connector-accounts",
        only: "aril",
        hidden: true,
      },
      { name: "active", label: "users.active", type: "check" },
    ],
  },
  "connector-accounts": {
    title: "conn.title",
    add: "conn.add",
    defaults: { kind: "aril", mode: "prepare", enabled: true },
    fields: [
      { name: "name", label: "md.name", type: "text", required: true },
      {
        name: "kind",
        label: "conn.kind",
        type: "select",
        required: true,
        choices: { aril: "conn.aril", gop: "conn.gop", tpys: "conn.tpys", epys: "conn.epys" },
      },
      { name: "base_url", label: "conn.url", type: "text", required: true },
      { name: "user_name", label: "conn.user", type: "text", required: true, hidden: true },
      { name: "password", label: "conn.password", type: "password", hint: "conn.passwordHint" },
      {
        name: "party_id",
        label: "conn.party",
        hint: "conn.partyHint",
        type: "select",
        reference: "parties",
        hidden: true,
      },
      {
        name: "mode",
        label: "conn.mode",
        hint: "conn.modeHint",
        type: "select",
        required: true,
        choices: { prepare: "conn.prepare", approve: "conn.approve" },
      },
      { name: "enabled", label: "conn.enabled", type: "check" },
    ],
  },
  plants: {
    title: "md.plants",
    add: "md.addPlant",
    defaults: { license_type: "licensed", schedule_notification: true },
    fields: [
      { name: "name", label: "md.name", type: "text", required: true },
      {
        name: "technology",
        label: "md.technology",
        type: "select",
        required: true,
        choices: { hydro: "md.hydro", solar: "md.solar" },
      },
      {
        name: "license_type",
        label: "md.license",
        type: "select",
        required: true,
        choices: { licensed: "md.licensed", unlicensed: "md.unlicensed" },
      },
      { name: "installed_mw", label: "md.installed", type: "number", required: true, digits: 3 },
      {
        name: "meter_id",
        label: "md.meter",
        type: "select",
        reference: "meters",
        only: "generation",
      },
      {
        name: "settlement_unit_id",
        label: "md.unit",
        type: "select",
        reference: "settlement-units",
        only: "generation",
      },
      { name: "schedule_notification", label: "md.notify", type: "check" },
    ],
  },
};

type Named = { id: number; name: string; direction?: string; kind?: string };

/** Records that other records point to, by collection. */
function useReferences(name: CollectionName) {
  const needed = [...new Set(COLLECTIONS[name].fields.flatMap((f) => f.reference ?? []))];
  const results = useQueries({
    queries: needed.map((reference) => ({
      queryKey: [reference],
      queryFn: () => api<Named[]>(`/${reference}`),
    })),
  });
  return new Map(needed.map((reference, i) => [reference, results[i]?.data ?? []]));
}

export function useFormFields(name: CollectionName): FormField[] {
  const { t } = usePreferences();
  const references = useReferences(name);
  return COLLECTIONS[name].fields.map(({ label, hint, choices, reference, only, ...field }) => ({
    ...field,
    label: t(label),
    hint: hint && t(hint),
    options: choices
      ? Object.entries(choices).map(([value, key]) => ({ value, label: t(key) }))
      : reference &&
        (references.get(reference) ?? [])
          .filter((r) => !only || (r.direction ?? r.kind) === only)
          .map((r) => ({ value: r.id, label: r.name })),
  }));
}

/** Table columns; the value is the shown text, so filter, sort and export match the screen. */
export function useColumns<N extends CollectionName>(
  name: N,
  linkTo?: (id: number) => string,
): ColumnDef<Collections[N], unknown>[] {
  const { t, locale } = usePreferences();
  const references = useReferences(name);
  const shown = COLLECTIONS[name].fields.filter((field) => field.type !== "password");
  return shown.map((field, position): ColumnDef<Collections[N], unknown> => {
    const raw = (row: Collections[N]) => row[field.name as keyof Collections[N]] as unknown;
    const column: ColumnDef<Collections[N], unknown> = {
      id: field.name,
      header: t(field.label),
      meta: { numeric: field.type === "number", hidden: field.hidden },
      accessorFn: (row) => {
        const value = raw(row);
        if (value == null) return null;
        if (field.choices) return t(field.choices[String(value)] ?? "error.invalid");
        if (field.reference) return references.get(field.reference)?.find((r) => r.id === value)?.name;
        if (field.type === "check") return t(value ? "form.yes" : "form.no");
        return value;
      },
    };
    if (field.type === "number") {
      column.cell = ({ getValue }) => formatNumber(getValue() as number, locale, field.digits);
    } else if (field.type === "date") {
      column.cell = ({ getValue }) => {
        const value = getValue() as string | null;
        return value ? formatDate(value, locale) : "–";
      };
    } else if (field.name === "active") {
      column.cell = ({ row }) => (
        <StatusBadge status={raw(row.original) ? "ok" : "info"}>
          {t(raw(row.original) ? "users.active" : "users.inactive")}
        </StatusBadge>
      );
    } else if (position === 0 && linkTo) {
      column.cell = ({ row, getValue }) => (
        <Link
          to={linkTo((row.original as { id: number }).id)}
          className="font-medium text-accent hover:underline"
        >
          {String(getValue())}
        </Link>
      );
    }
    return column;
  });
}
