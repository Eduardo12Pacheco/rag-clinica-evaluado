import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router";

import { ApiError } from "../../api/client";
import { useLogin } from "../../api/hooks";
import { t } from "../../i18n/es-EC";
import { Button } from "../../components/ui/Button";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { Field } from "../../components/ui/Field";
import { Input } from "../../components/ui/Input";
import { LogoMark } from "../../components/layout/LogoMark";

type LoginErrorKey = "login.error" | "login.rateLimited" | "login.connection";

function errorKey(error: unknown): LoginErrorKey {
  if (error instanceof ApiError) {
    if (error.code === "rate_limited") {
      return "login.rateLimited";
    }
    if (error.code === "invalid_credentials") {
      return "login.error";
    }
  }
  return "login.connection";
}

/** Login screen (DESIGN §5.1): centred 400 px card, full-width primary action. */
export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const login = useLogin();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    login.mutate(
      { username, password },
      {
        onSuccess: () => {
          const state = location.state as { from?: string } | null;
          navigate(state?.from ?? "/", { replace: true });
        },
      },
    );
  }

  return (
    <div className="flex min-h-full flex-col bg-bg">
      <main className="flex flex-1 items-center justify-center px-4 py-10">
        <div className="w-full max-w-[400px] rounded-[var(--radius-md)] border border-border bg-surface p-6 shadow-[var(--shadow-1)]">
          <div className="mb-6 flex flex-col items-center gap-2 text-center">
            <LogoMark size={40} />
            <h1 className="text-[22px] font-semibold leading-[30px] text-fg">{t("login.title")}</h1>
            <p className="text-sm text-muted">{t("login.subtitle")}</p>
          </div>

          {login.isError ? (
            <div className="mb-4">
              <ErrorBanner message={t(errorKey(login.error))} />
            </div>
          ) : null}

          <form className="space-y-4" onSubmit={onSubmit} noValidate>
            <Field label={t("login.username")} htmlFor="username">
              <Input
                id="username"
                name="username"
                autoComplete="username"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                required
              />
            </Field>
            <Field label={t("login.password")} htmlFor="password">
              <Input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />
            </Field>
            <Button
              type="submit"
              variant="primary"
              className="w-full"
              isLoading={login.isPending}
              disabled={login.isPending || username === "" || password === ""}
            >
              {login.isPending ? t("login.submitting") : t("login.submit")}
            </Button>
          </form>

          <p className="mt-4 text-center text-xs text-subtle">{t("login.hint")}</p>
        </div>
      </main>
      <footer className="px-4 pb-6 text-center text-xs text-subtle">{t("app.disclaimer")}</footer>
    </div>
  );
}
