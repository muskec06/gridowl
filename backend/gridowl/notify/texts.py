# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The messages in the reader's language. Names of units and jobs, hours and counts only: no
quantities, prices or meters, because mail is read by others on its way."""

from collections.abc import Sequence
from datetime import date, datetime

from gridowl.core.models import Locale
from gridowl.core.time import MARKET_TZ
from gridowl.notify.models import Kind, Notification

TITLES: dict[Locale, dict[Kind, str]] = {
    Locale.TR: {
        Kind.FORECAST_READY: "Tahmin hazır",
        Kind.FORECAST_FALLBACK: "Tahmin model olmadan üretildi",
        Kind.READINGS_LATE: "Geciken okumalar var",
        Kind.JOB_FAILED: "Bir görev başarısız oldu",
        Kind.OFFER_DUE: "Onaylı teklif yok",
        Kind.SEND_TROUBLE: "Teklif gönderimi tamamlanmadı",
        Kind.NOTICE_TROUBLE: "TPYS bildirimi tamamlanmadı",
        Kind.EAK_OUTDATED: "TPYS'deki EAK güncel değil",
        Kind.SETTLEMENT_CHANGED: "Onaylı sayaç verileri değişti",
        Kind.FIELD_DIFFERS: "Saha cihazı OSOS'tan ayrışıyor",
        Kind.LEFT_SCHEDULE: "Plandan sapma tolerans dışında",
        Kind.INVOICE_DUE: "Fatura vadesi yaklaştı",
        Kind.COLLATERAL_SHORT: "Teminat eksik",
        Kind.JOB_LATE: "Görevler zamanında çalışmadı",
        Kind.SOURCE_SILENT: "Uzun süredir veri gelmiyor",
        Kind.DISK_FULL: "Diskte yer azaldı",
        Kind.BACKUP_LATE: "Yedek alınamıyor",
    },
    Locale.EN: {
        Kind.FORECAST_READY: "Forecast ready",
        Kind.FORECAST_FALLBACK: "Forecast made without the model",
        Kind.READINGS_LATE: "Readings are late",
        Kind.JOB_FAILED: "A job failed",
        Kind.OFFER_DUE: "No approved offer",
        Kind.SEND_TROUBLE: "The offer was not sent properly",
        Kind.NOTICE_TROUBLE: "The TPYS notice was not sent properly",
        Kind.EAK_OUTDATED: "The EAK at TPYS is out of date",
        Kind.SETTLEMENT_CHANGED: "Approved meter data changed",
        Kind.FIELD_DIFFERS: "A field device differs from OSOS",
        Kind.LEFT_SCHEDULE: "The schedule was left",
        Kind.INVOICE_DUE: "An invoice is due",
        Kind.COLLATERAL_SHORT: "Collateral is short",
        Kind.JOB_LATE: "Jobs did not run on time",
        Kind.SOURCE_SILENT: "No data for a long time",
        Kind.DISK_FULL: "The disk is nearly full",
        Kind.BACKUP_LATE: "No recent backup",
    },
}
LINES: dict[Locale, dict[Kind, str]] = {
    Locale.TR: {
        Kind.FORECAST_READY: "{unit}, teslim günü {day}: tahmin hazır.",
        Kind.FORECAST_FALLBACK: "{unit}, teslim günü {day}: model kullanılamadı, tahmin son "
        "haftanın ortalaması.",
        Kind.READINGS_LATE: "Okuması geciken sayaç sayısı: {count}.",
        Kind.JOB_FAILED: "Başarısız görev: {job}.",
        Kind.OFFER_DUE: "{unit}, teslim günü {day}: onaylı teklif yok, hedef saat {time}.",
        Kind.SEND_TROUBLE: "Teslim günü {day}: piyasadaki teklif gönderilenle doğrulanamadı.",
        Kind.NOTICE_TROUBLE: "{unit}, teslim günü {day}: TPYS'deki bildirim gönderilenle "
        "doğrulanamadı.",
        Kind.EAK_OUTDATED: "{unit}, teslim günü {day}: emre amade güç, TPYS'ye bildirilenden "
        "farklı.",
        Kind.SETTLEMENT_CHANGED: "{unit}, {month}: EPYS'de yeni sürüm yayımlandı.",
        Kind.FIELD_DIFFERS: "{unit}, {day}: saha cihazı ile OSOS arasında %2'den fazla fark var.",
        Kind.LEFT_SCHEDULE: "{unit}, teslim günü {day}: KGÜP'ten sapma toleransı aştı.",
        Kind.INVOICE_DUE: "{unit}: ödenmemiş EPİAŞ faturası, son ödeme günü {day}.",
        Kind.COLLATERAL_SHORT: "{unit}: EPİAŞ'taki teminat gerekenin altında.",
        Kind.JOB_LATE: "Zamanında çalışmayan görev sayısı: {jobs}.",
        Kind.SOURCE_SILENT: "{unit}: uzun süredir veri alınamıyor.",
        Kind.DISK_FULL: "Sunucunun diskinde yer azaldı; dolarsa kayıt yapılamaz.",
        Kind.BACKUP_LATE: "Bir günden uzun süredir sağlam yedek yok.",
    },
    Locale.EN: {
        Kind.FORECAST_READY: "{unit}, delivery day {day}: the forecast is ready.",
        Kind.FORECAST_FALLBACK: "{unit}, delivery day {day}: the model could not be used, the "
        "forecast is the mean of the last week.",
        Kind.READINGS_LATE: "Meters with late readings: {count}.",
        Kind.JOB_FAILED: "Failed job: {job}.",
        Kind.OFFER_DUE: "{unit}, delivery day {day}: no approved offer, target time {time}.",
        Kind.SEND_TROUBLE: "Delivery day {day}: the offer at the market could not be confirmed.",
        Kind.NOTICE_TROUBLE: "{unit}, delivery day {day}: the notice at TPYS could not be "
        "confirmed.",
        Kind.EAK_OUTDATED: "{unit}, delivery day {day}: the available power differs from what "
        "TPYS was told.",
        Kind.SETTLEMENT_CHANGED: "{unit}, {month}: a new version was published at EPYS.",
        Kind.FIELD_DIFFERS: "{unit}, {day}: field device and OSOS are over 2 % apart.",
        Kind.LEFT_SCHEDULE: "{unit}, delivery day {day}: further from the KGÜP than tolerated.",
        Kind.INVOICE_DUE: "{unit}: unpaid EPİAŞ invoice, due on {day}.",
        Kind.COLLATERAL_SHORT: "{unit}: the collateral at EPİAŞ is below what is required.",
        Kind.JOB_LATE: "Jobs that did not run on time: {jobs}.",
        Kind.SOURCE_SILENT: "{unit}: nothing has come for a long time.",
        Kind.DISK_FULL: "The disk of the server is nearly full; then nothing can be stored.",
        Kind.BACKUP_LATE: "There has been no good backup for more than a day.",
    },
}
JOBS: dict[Locale, dict[str, str]] = {
    Locale.TR: {
        "meter-sync": "Sayaç okumalarını al",
        "fill-gaps": "Geciken saatleri doldur",
        "weather-forecast": "Hava tahminini al",
        "weather-archive": "Geçmiş havayı al",
        "market-day-ahead": "PTF'yi al",
        "market-balancing": "SMF ve sistem yönünü al",
        "offer-results": "Eşleşme sonuçlarını al",
        "operator-data": "Talimatları ve TPYS'deki SMF'yi al",
        "settlement-data": "Onaylı sayaç verilerini al",
        "payments": "Faturaları ve teminatı al",
        "forecast-train": "Tahmin modelini eğit",
        "forecast-issue": "Tahmini üret",
        "session-cleanup": "Eski oturumları sil",
        "field-cleanup": "Eski saha okumalarını sil",
    },
    Locale.EN: {
        "meter-sync": "Fetch meter readings",
        "fill-gaps": "Fill late hours",
        "weather-forecast": "Fetch the weather forecast",
        "weather-archive": "Fetch past weather",
        "market-day-ahead": "Fetch the day-ahead price",
        "market-balancing": "Fetch SMF and system direction",
        "offer-results": "Fetch the matching results",
        "operator-data": "Fetch instructions and the SMF of TPYS",
        "settlement-data": "Fetch approved meter data",
        "payments": "Fetch invoices and collateral",
        "forecast-train": "Train the forecast model",
        "forecast-issue": "Issue the forecast",
        "session-cleanup": "Remove old sign-ins",
        "field-cleanup": "Remove old field readings",
    },
}
SOURCES: dict[Locale, dict[str, str]] = {
    Locale.TR: {"ptf": "PTF", "smf": "SMF ve sistem yönü", "weather": "Hava tahmini"},
    Locale.EN: {"ptf": "PTF", "smf": "SMF and system direction", "weather": "Weather forecast"},
}
MANY = {Locale.TR: "{count} bildirim", Locale.EN: "{count} notifications"}
FOOT = {
    Locale.TR: "Ayrıntılar gridowl'da. Bu iletileri Ayarlar > Bildirimler'den kapatabilirsiniz.",
    Locale.EN: "Details are in gridowl. Settings > Notifications turns these messages off.",
}


def line(row: Notification, locale: Locale) -> str:
    known = {name: str(value) for name, value in row.data.items()}
    if "day" in known:
        known["day"] = f"{date.fromisoformat(known['day']):%d.%m.%Y}"
    if "month" in known:
        known["month"] = f"{date.fromisoformat(known['month']):%m.%Y}"
    if "due_at" in known:
        known["time"] = f"{datetime.fromisoformat(known['due_at']).astimezone(MARKET_TZ):%H:%M}"
    if "job" in known:
        known["job"] = JOBS[locale].get(known["job"], known["job"])
    if "source" in known:
        known["unit"] = SOURCES[locale].get(known["source"], known["source"])
    return LINES[locale][row.kind].format_map(known)


def mail(rows: Sequence[Notification], locale: Locale) -> tuple[str, str]:
    """Subject and text of one message about all of the rows."""
    one = len(rows) == 1
    title = TITLES[locale][rows[0].kind] if one else MANY[locale].format(count=len(rows))
    lines = "\n".join(f"- {line(row, locale)}" for row in rows)
    return f"gridowl: {title}", f"{lines}\n\n{FOOT[locale]}\n"
