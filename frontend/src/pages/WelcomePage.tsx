// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router";
import { useWelcome } from "@/api/auth";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { explainError } from "@/components/RecordForm";
import { usePreferences } from "@/preferences";

/** Opened with the link of an admin: the person chooses the password and is signed in. */
export function WelcomePage() {
  const { t } = usePreferences();
  const welcome = useWelcome();
  const navigate = useNavigate();
  const [token] = useState(() => window.location.hash.slice(1));
  const [differs, setDiffers] = useState(false);
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = String(form.get("password"));
    setDiffers(password !== form.get("again"));
    if (password !== form.get("again")) return;
    // replaced, so the link does not stay in the history of the browser
    welcome.mutate({ token, password }, { onSuccess: () => navigate("/", { replace: true }) });
  };
  let problem = "";
  if (differs) problem = t("error.password_differs");
  else if (welcome.isError) problem = explainError(welcome.error, t);
  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center gap-3">
          <img src="/favicon.svg" alt="" width={32} height={32} />
          <h1 className="text-lg font-semibold">{t("welcome.title")}</h1>
        </div>
        <form onSubmit={submit} className="space-y-4 rounded border border-line bg-surface p-6">
          <p className="text-muted">{t("welcome.hint")}</p>
          <Field
            label={t("account.new")}
            name="password"
            type="password"
            autoComplete="new-password"
            minLength={12}
            required
          />
          <Field
            label={t("account.again")}
            name="again"
            type="password"
            autoComplete="new-password"
            required
          />
          {problem && (
            <p role="alert" className="text-fail">
              {problem}
            </p>
          )}
          <Button
            type="submit"
            variant="primary"
            className="h-9 w-full"
            disabled={welcome.isPending || !token}
          >
            {t("welcome.submit")}
          </Button>
        </form>
      </div>
    </main>
  );
}
