// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type FormEvent, useEffect, useRef, useState } from "react";
import { useLogin } from "@/api/auth";
import { ApiError } from "@/api/client";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import type { MessageKey } from "@/i18n/en";
import { usePreferences } from "@/preferences";

function problem(error: Error): MessageKey {
  if (error instanceof ApiError && error.problems[0]?.code === "wrong_code") return "error.wrong_code";
  if (error instanceof ApiError && error.status === 401) return "login.wrong";
  if (error instanceof ApiError && error.status === 429) return "login.throttled";
  return "state.errorText";
}

const needsCode = (error: Error) =>
  error instanceof ApiError && error.problems[0]?.code === "code_needed";

export function LoginPage() {
  const { t, locale, setLocale } = usePreferences();
  const login = useLogin();
  const [asksCode, setAsksCode] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    if (asksCode) form.current?.querySelector<HTMLInputElement>("[name=code]")?.focus();
  }, [asksCode]);

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const typed = { email: String(data.get("email")), password: String(data.get("password")) };
    login.mutate(asksCode ? { ...typed, code: String(data.get("code")) } : typed, {
      onError: (error) => {
        if (needsCode(error)) setAsksCode(true);
      },
    });
  };

  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center gap-3">
          <img src="/favicon.svg" alt="" width={32} height={32} />
          <h1 className="text-lg font-semibold">{t("login.title")}</h1>
        </div>
        <form ref={form} onSubmit={submit} className="space-y-4 rounded border border-line bg-surface p-6">
          <Field label={t("login.email")} name="email" type="email" autoComplete="username" required />
          <Field
            label={t("login.password")}
            name="password"
            type="password"
            autoComplete="current-password"
            required
          />
          {asksCode && (
            <div>
              <Field
                label={t("second.code")}
                name="code"
                autoComplete="one-time-code"
                required
              />
              <p className="mt-1 text-xs text-muted">{t("second.codeHint")}</p>
            </div>
          )}
          {login.isError && !needsCode(login.error) && (
            <p role="alert" className="text-fail">
              {t(problem(login.error))}
            </p>
          )}
          <Button type="submit" variant="primary" className="h-9 w-full" disabled={login.isPending}>
            {t("login.submit")}
          </Button>
        </form>
        <Button
          variant="ghost"
          className="mt-3"
          onClick={() => setLocale(locale === "tr" ? "en" : "tr")}
        >
          {t("top.languageSwitch")}
        </Button>
      </div>
    </main>
  );
}
