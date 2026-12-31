// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Copy, Smartphone } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { useMe } from "@/api/auth";
import { ApiError } from "@/api/client";
import {
  type NewSecret,
  useConfirmSecondFactor,
  useMeAgain,
  useNewRecoveryCodes,
  useSecondFactorOff,
  useStartSecondFactor,
} from "@/api/secondFactor";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { explainError } from "@/components/RecordForm";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { type Translate, usePreferences } from "@/preferences";

export function explainCode(error: Error, t: Translate): string {
  if (error instanceof ApiError && error.status === 429) return t("login.throttled");
  return explainError(error, t);
}

const QUIET = 4; // the border a camera needs, in cells

/** Always dark on white: cameras do not read it the other way round. */
function QrCode({ rows, label }: { rows: string[]; label: string }) {
  const size = rows.length + 2 * QUIET;
  const path = rows
    .flatMap((row, y) =>
      [...row].map((cell, x) => (cell === "1" ? `M${x + QUIET} ${y + QUIET}h1v1h-1z` : "")),
    )
    .join("");
  return (
    <svg
      role="img"
      aria-label={label}
      viewBox={`0 0 ${size} ${size}`}
      shapeRendering="crispEdges"
      className="h-52 w-52 rounded"
    >
      <rect width={size} height={size} fill="#fff" />
      <path d={path} fill="#000" />
    </svg>
  );
}

interface AskProps {
  label: string;
  name: "code" | "password";
  submit: string;
  pending: boolean;
  error: Error | null;
  onSubmit: (value: string) => void;
  children?: ReactNode;
}

/** One input and its button. */
function Ask({ label, name, submit, pending, error, onSubmit, children }: AskProps) {
  const { t } = usePreferences();
  const send = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSubmit(String(new FormData(event.currentTarget).get(name)));
  };
  return (
    <form onSubmit={send} className="space-y-3">
      <Field
        label={label}
        name={name}
        type={name === "password" ? "password" : "text"}
        autoComplete={name === "password" ? "current-password" : "one-time-code"}
        required
      />
      {error && (
        <p role="alert" className="text-fail">
          {explainCode(error, t)}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" variant="primary" disabled={pending}>
          {submit}
        </Button>
        {children}
      </div>
    </form>
  );
}

function RecoveryCodes({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const copy = async () => {
    await navigator.clipboard.writeText(codes.join("\n"));
    toast("ok", t("second.copied"));
  };
  return (
    <div className="space-y-3">
      <h3 className="font-medium">{t("second.codes")}</h3>
      <p className="text-muted">{t("second.codesHint")}</p>
      <ul className="grid grid-cols-2 gap-x-6 gap-y-1 rounded border border-line bg-raised p-3 font-mono">
        {codes.map((code) => (
          <li key={code}>{code}</li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        <Button variant="primary" onClick={onDone}>
          {t("second.kept")}
        </Button>
        {navigator.clipboard && (
          <Button icon={Copy} onClick={() => void copy()}>
            {t("second.copy")}
          </Button>
        )}
      </div>
    </div>
  );
}

/** Password, then the QR code and a first code, then the recovery codes. */
export function SetUp({ onDone }: { onDone: () => void }) {
  const { t } = usePreferences();
  const start = useStartSecondFactor();
  const confirm = useConfirmSecondFactor();
  const made: NewSecret | undefined = start.data;
  if (confirm.data) return <RecoveryCodes codes={confirm.data} onDone={onDone} />;
  if (!made) {
    return (
      <Ask
        key="password"
        name="password"
        label={t("account.old")}
        submit={t("second.start")}
        pending={start.isPending}
        error={start.error}
        onSubmit={(password) => start.mutate(password)}
      />
    );
  }
  return (
    <div className="space-y-4">
      <p>{t("second.scan")}</p>
      <QrCode rows={made.qr} label={t("second.qr")} />
      <p className="text-muted">
        {t("second.byHand")}{" "}
        <span className="font-mono text-ink">{made.secret.match(/.{1,4}/g)?.join(" ")}</span>{" "}
        <a href={made.address} className="text-accent underline">
          {t("second.openApp")}
        </a>
      </p>
      <Ask
        key="code"
        name="code"
        label={t("second.firstCode")}
        submit={t("second.confirm")}
        pending={confirm.isPending}
        error={confirm.error}
        onSubmit={(code) => confirm.mutate(code)}
      />
    </div>
  );
}

/** The second factor in the account: state, and what can be done about it. */
export function SecondFactor() {
  const { t } = usePreferences();
  const me = useMe().data;
  const again = useMeAgain();
  const toast = useToast();
  const off = useSecondFactorOff();
  const renew = useNewRecoveryCodes();
  const [doing, setDoing] = useState<"on" | "off" | "codes" | null>(null);
  if (!me) return null;
  const done = () => {
    setDoing(null);
    renew.reset();
    off.reset();
    void again();
  };
  const cancel = <Button onClick={done}>{t("form.cancel")}</Button>;
  let content: ReactNode;
  if (doing === "on") content = <SetUp onDone={done} />;
  else if (doing === "codes" && renew.data) {
    content = <RecoveryCodes codes={renew.data} onDone={done} />;
  } else if (doing === "codes") {
    content = (
      <Ask
        key="codes"
        name="code"
        label={t("second.code")}
        submit={t("second.newCodes")}
        pending={renew.isPending}
        error={renew.error}
        onSubmit={(code) => renew.mutate(code)}
      >
        {cancel}
      </Ask>
    );
  } else if (doing === "off") {
    content = (
      <Ask
        key="off"
        name="code"
        label={t("second.code")}
        submit={t("second.off")}
        pending={off.isPending}
        error={off.error}
        onSubmit={(code) =>
          off.mutate(code, {
            onSuccess: () => {
              toast("ok", t("second.isOff"));
              done();
            },
          })
        }
      >
        {cancel}
      </Ask>
    );
  } else if (me.second_factor) {
    content = (
      <>
        <p className={me.recovery_codes < 3 ? "text-wait" : "text-muted"}>
          {t("second.left", { count: me.recovery_codes })}
        </p>
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => setDoing("codes")}>{t("second.newCodes")}</Button>
          <Button onClick={() => setDoing("off")}>{t("second.off")}</Button>
        </div>
      </>
    );
  } else {
    content = (
      <Button icon={Smartphone} onClick={() => setDoing("on")}>
        {t("second.on")}
      </Button>
    );
  }
  return (
    <section className="space-y-3 border-b border-line p-4">
      <div className="flex items-center justify-between">
        <h3 className="font-medium">{t("second.title")}</h3>
        <StatusBadge status={me.second_factor ? "ok" : "info"}>
          {t(me.second_factor ? "second.stateOn" : "second.stateOff")}
        </StatusBadge>
      </div>
      <p className="text-muted">{t("second.hint")}</p>
      {content}
    </section>
  );
}
