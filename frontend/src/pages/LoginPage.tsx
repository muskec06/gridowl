// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { FormEvent } from "react";
import { useLogin } from "@/api/auth";
import { ApiError } from "@/api/client";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import type { MessageKey } from "@/i18n/en";
import { usePreferences } from "@/preferences";

function problem(error: Error): MessageKey {
  if (error instanceof ApiError && error.status === 401) return "login.wrong";
  if (error instanceof ApiError && error.status === 429) return "login.throttled";
  return "state.errorText";
}

export function LoginPage() {
  const { t, locale, setLocale } = usePreferences();
  const login = useLogin();

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    login.mutate({ email: String(form.get("email")), password: String(form.get("password")) });
  };

  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center gap-3">
          <img src="/favicon.svg" alt="" width={32} height={32} />
          <h1 className="text-lg font-semibold">{t("login.title")}</h1>
        </div>
        <form onSubmit={submit} className="space-y-4 rounded border border-line bg-surface p-6">
          <Field label={t("login.email")} name="email" type="email" autoComplete="username" required />
          <Field
            label={t("login.password")}
            name="password"
            type="password"
            autoComplete="current-password"
            required
          />
          {login.isError && (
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
