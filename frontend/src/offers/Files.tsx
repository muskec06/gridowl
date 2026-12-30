// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Download } from "lucide-react";
import { useMe } from "@/api/auth";
import { type FileKind, type Offer, useExportOffer } from "@/api/offers";
import { Button } from "@/components/Button";
import { explainError } from "@/components/RecordForm";
import { useToast } from "@/components/Toast";
import { formatDateTime } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

const KINDS: FileKind[] = ["hourly_offer", "schedule"];

/** The files for the market screens and which were made of this version. */
export function Files({ offer }: { offer: Offer }) {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const make = useExportOffer();
  const canMake = useMe().data?.role !== "viewer" && offer.state === "approved";
  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">{t("offer.files")}</h2>
      <div className="space-y-3 p-4">
        {canMake && (
          <>
            <div className="flex flex-wrap gap-2">
              {KINDS.map((kind) => (
                <Button
                  key={kind}
                  icon={Download}
                  disabled={make.isPending}
                  onClick={() =>
                    make.mutate(
                      { id: offer.id, kind },
                      { onError: (error) => toast("fail", explainError(error, t)) },
                    )
                  }
                >
                  {t(`offer.file.${kind}`)}
                </Button>
              ))}
            </div>
            <p className="text-wait">{t("offer.filesAssumed")}</p>
          </>
        )}
        {offer.exports.length === 0 ? (
          <p className="text-muted">{t("offer.noFiles")}</p>
        ) : (
          <ul className="space-y-1">
            {offer.exports.map((made) => (
              <li key={made.at + made.file} title={`SHA-256 ${made.sha256}`}>
                <span className="break-all">{made.file}</span>{" "}
                <span className="text-muted">
                  {`${made.by ?? "–"}, ${formatDateTime(made.at, locale)}`}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
