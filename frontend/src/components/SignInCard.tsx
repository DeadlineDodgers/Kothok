"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { API_BASE_URL, apiClient } from "@/api/client";
import type { components } from "@/api/schema";
import { useRouter } from "@/i18n/routing";

type WorkspaceRole = components["schemas"]["DevLoginRequest"]["role"];

const DEFAULT_DEMO_WORKSPACE_ID = "0193a000-0000-7000-8000-000000000001";

function resolveErrorMessage(
  errorCode: string | undefined,
  t: ReturnType<typeof useTranslations<"auth">>,
): string | null {
  if (!errorCode) {
    return null;
  }
  if (errorCode === "account_conflict") {
    return t("accountConflict");
  }
  return t("oauthFailed");
}

export function SignInCard({ initialError }: { initialError?: string }) {
  const t = useTranslations("auth");
  const tRoles = useTranslations("common.roles");
  const router = useRouter();

  const [email, setEmail] = useState("owner@demo.local");
  const [workspaceId, setWorkspaceId] = useState(DEFAULT_DEMO_WORKSPACE_ID);
  const [role, setRole] = useState<WorkspaceRole>("owner");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(() =>
    resolveErrorMessage(initialError, t),
  );

  async function handleDevLogin(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setErrorMsg(null);

    try {
      const { error } = await apiClient.POST("/api/v1/auth/dev-login", {
        body: {
          email: email.trim(),
          workspace_id: workspaceId.trim(),
          role,
        },
      });
      if (error) {
        setErrorMsg(t("devFailed"));
        return;
      }

      const workspacesRes = await apiClient.GET("/api/v1/workspaces");
      if (workspacesRes.data && workspacesRes.data.length === 0) {
        router.push("/workspaces/new");
      } else {
        router.push("/dashboard");
      }
      router.refresh();
    } catch {
      setErrorMsg(t("devFailed"));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-sm">
      <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      <p className="mt-1 text-sm text-muted-foreground">{t("subtitle")}</p>

      {errorMsg && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-800"
        >
          {errorMsg}
        </div>
      )}

      <a
        href={`${API_BASE_URL}/api/v1/auth/google/login`}
        className="mt-5 flex w-full items-center justify-center rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground hover:opacity-90"
      >
        {t("googleButton")}
      </a>

      <div className="my-5 flex items-center gap-3">
        <div className="h-px flex-1 bg-border" />
        <span className="text-xs text-muted-foreground">{t("orDivider")}</span>
        <div className="h-px flex-1 bg-border" />
      </div>

      <form onSubmit={handleDevLogin} className="space-y-3">
        <h2 className="text-sm font-semibold text-foreground">{t("devTitle")}</h2>

        <div>
          <label
            htmlFor="dev-email"
            className="block text-xs font-medium text-muted-foreground"
          >
            {t("emailLabel")}
          </label>
          <input
            id="dev-email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
        </div>

        <div>
          <label
            htmlFor="dev-workspace-id"
            className="block text-xs font-medium text-muted-foreground"
          >
            {t("workspaceIdLabel")}
          </label>
          <input
            id="dev-workspace-id"
            type="text"
            required
            value={workspaceId}
            onChange={(e) => setWorkspaceId(e.target.value)}
            className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
        </div>

        <div>
          <label
            htmlFor="dev-role"
            className="block text-xs font-medium text-muted-foreground"
          >
            {t("roleLabel")}
          </label>
          <select
            id="dev-role"
            value={role}
            onChange={(e) => setRole(e.target.value as WorkspaceRole)}
            className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          >
            <option value="owner">{tRoles("owner")}</option>
            <option value="staff">{tRoles("staff")}</option>
            <option value="reviewer">{tRoles("reviewer")}</option>
          </select>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-lg border border-border bg-background px-4 py-2 text-sm font-medium text-foreground hover:bg-muted disabled:opacity-50"
        >
          {submitting ? t("signingIn") : t("devSubmit")}
        </button>
      </form>
    </div>
  );
}
