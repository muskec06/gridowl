// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useSearchParams } from "react-router";
import type { Offer } from "@/api/offers";
import { Button } from "@/components/Button";
import { StatusBadge } from "@/components/StatusBadge";
import { formatDateTime, formatNumber } from "@/lib/format";
import { STATE } from "@/offers/OfferEditor";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

/** The version shown and the one held against it; both in the address. */
export function useVersions(offers: Offer[]) {
  const [params, setParams] = useSearchParams();
  const find = (name: string) => offers.find((o) => o.version === Number(params.get(name)));
  const offer = find("version") ?? offers[0];
  const other = find("against");
  const set = (name: string, version: number | null) =>
    setParams(
      (now) => {
        if (version === null) now.delete(name);
        else now.set(name, String(version));
        return now;
      },
      { replace: true },
    );
  return { offer, against: other === offer ? undefined : other, set };
}

export function Versions({ offers }: { offers: Offer[] }) {
  const { t, locale } = usePreferences();
  const { offer: shown, against, set } = useVersions(offers);
  const head = "px-4 py-2 text-left font-normal";
  return (
    <Card className="overflow-x-auto">
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">
        {t("offer.versions")}
      </h2>
      <table className="w-full">
        <thead className="text-xs text-muted">
          <tr className="border-b border-line">
            <th className={head}>{t("forecast.version")}</th>
            <th className={head}>{t("forecast.state")}</th>
            <th className={head}>{t("offer.source")}</th>
            <th className={`${head} text-right`}>MWh</th>
            <th className={head}>{t("offer.madeBy")}</th>
            <th className={head}>{t("offer.approvedBy")}</th>
            <th className={head}>{t("offer.compare")}</th>
          </tr>
        </thead>
        <tbody>
          {offers.map((offer) => (
            <tr key={offer.id} className={offer === shown ? "bg-raised" : ""}>
              <td className="px-4 py-2">
                <button
                  type="button"
                  aria-pressed={offer === shown}
                  className="font-medium text-accent hover:underline"
                  onClick={() => set("version", offer.version)}
                >
                  {t("offer.version", { version: offer.version })}
                </button>
              </td>
              <td className="px-4 py-2">
                <StatusBadge status={STATE[offer.state]}>{t(`offer.${offer.state}`)}</StatusBadge>
              </td>
              <td className="px-4 py-2">{t(`offer.from.${offer.source}`)}</td>
              <td className="px-4 py-2 text-right tabular-nums">
                {formatNumber(offer.total_mwh, locale, 1)}
              </td>
              <td className="whitespace-nowrap px-4 py-2">
                {`${offer.created_by ?? "–"}, ${formatDateTime(offer.created_at, locale)}`}
              </td>
              <td className="whitespace-nowrap px-4 py-2">
                {offer.approved_at
                  ? `${offer.approved_by ?? "–"}, ${formatDateTime(offer.approved_at, locale)}`
                  : "–"}
              </td>
              <td className="px-4 py-2">
                {offer !== shown && (
                  <Button
                    aria-label={t("offer.compareWith", { version: offer.version })}
                    aria-pressed={offer === against}
                    className={offer === against ? "border-accent text-accent" : ""}
                    onClick={() => set("against", offer === against ? null : offer.version)}
                  >
                    {t("offer.compare")}
                  </Button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}
