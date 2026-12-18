"use client";

import { useCallback, useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { apiClient } from "@/api/client";
import type { components } from "@/api/schema";
import { Link } from "@/i18n/routing";

type MemberRead = components["schemas"]["MemberRead"];
type WorkspaceRole = components["schemas"]["MemberRoleUpdate"]["role"];

export function MembersManager() {
  const t = useTranslations("members");
  const tCommon = useTranslations("common");
  const tRoles = useTranslations("common.roles");
  const locale = useLocale();

  const [workspaceId, setWorkspaceId] = useState<string | null>(null);
  const [currentRole, setCurrentRole] = useState<string | null>(null);
  const [members, setMembers] = useState<MemberRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [unauthenticated, setUnauthenticated] = useState(false);
  const [noWorkspace, setNoWorkspace] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<WorkspaceRole>("staff");
  const [inviting, setInviting] = useState(false);
  const [updatingUserId, setUpdatingUserId] = useState<string | null>(null);

  const loadMembers = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    setUnauthenticated(false);
    setNoWorkspace(false);
    try {
      const meRes = await apiClient.GET("/api/v1/auth/me");
      if (meRes.response.status === 401 || !meRes.data) {
        setUnauthenticated(true);
        return;
      }

      const activeWorkspaceId = meRes.data.workspace_id ?? null;
      setWorkspaceId(activeWorkspaceId);
      setCurrentRole(meRes.data.role ?? null);
      // A new user has no workspace yet, so there are no members to load
      if (!activeWorkspaceId) {
        setNoWorkspace(true);
        return;
      }

      const membersRes = await apiClient.GET(
        "/api/v1/workspaces/{workspace_id}/members",
        { params: { path: { workspace_id: activeWorkspaceId } } },
      );
      if (membersRes.error || !membersRes.data) {
        setErrorMsg(t("loadFailed"));
        return;
      }
      setMembers(membersRes.data);
    } catch {
      setErrorMsg(t("loadFailed"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void loadMembers();
  }, [loadMembers]);

  async function handleInvite(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!workspaceId) {
      return;
    }

    setInviting(true);
    setErrorMsg(null);
    setStatusMsg(null);

    try {
      const { error } = await apiClient.POST(
        "/api/v1/workspaces/{workspace_id}/invites",
        {
          params: { path: { workspace_id: workspaceId } },
          body: { email: inviteEmail.trim(), role: inviteRole },
        },
      );
      if (error) {
        setErrorMsg(t("inviteFailed"));
        return;
      }
      setInviteEmail("");
      setStatusMsg(t("inviteSuccess"));
    } catch {
      setErrorMsg(t("inviteFailed"));
    } finally {
      setInviting(false);
    }
  }

  async function handleRoleChange(userId: string, nextRole: WorkspaceRole) {
    if (!workspaceId) {
      return;
    }

    setUpdatingUserId(userId);
    setErrorMsg(null);
    setStatusMsg(null);

    try {
      const { data, error } = await apiClient.PATCH(
        "/api/v1/workspaces/{workspace_id}/members/{user_id}",
        {
          params: { path: { workspace_id: workspaceId, user_id: userId } },
          body: { role: nextRole },
        },
      );
      if (error || !data) {
        const errorCode =
          typeof error === "object" && error !== null && "code" in error
            ? String((error as { code?: unknown }).code)
            : "";
        setErrorMsg(
          errorCode === "last_owner"
            ? t("lastOwnerError")
            : t("roleUpdateFailed"),
        );
        return;
      }
      setMembers((prev) =>
        prev.map((member) => (member.user_id === userId ? data : member)),
      );
      setStatusMsg(t("roleUpdated"));
    } catch {
      setErrorMsg(t("roleUpdateFailed"));
    } finally {
      setUpdatingUserId(null);
    }
  }

  const isOwner = currentRole === "owner";

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl rounded-xl border border-border bg-card p-6 text-sm text-muted-foreground">
        {tCommon("loading")}
      </div>
    );
  }

  if (unauthenticated) {
    return (
      <div className="mx-auto max-w-xl rounded-xl border border-border bg-card p-6 shadow-sm">
        <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          {t("unauthenticated")}
        </p>
        <Link
          href="/sign-in"
          className="mt-4 inline-block rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground"
        >
          {tCommon("signIn")}
        </Link>
      </div>
    );
  }

  if (noWorkspace) {
    return (
      <div className="mx-auto max-w-xl rounded-xl border border-border bg-card p-6 shadow-sm">
        <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          {t("noWorkspace")}
        </p>
        <Link
          href="/workspaces/new"
          className="mt-4 inline-block rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground"
        >
          {tCommon("newWorkspace")}
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-foreground sm:text-2xl">
          {t("title")}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">{t("subtitle")}</p>
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-800"
        >
          {errorMsg}
        </div>
      )}

      {statusMsg && (
        <div
          role="status"
          className="rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-900"
        >
          {statusMsg}
        </div>
      )}

      {isOwner ? (
        <section className="rounded-xl border border-border bg-card p-5 shadow-sm">
          <h2 className="text-base font-semibold text-foreground">
            {t("inviteTitle")}
          </h2>
          <form
            onSubmit={handleInvite}
            className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-end"
          >
            <div className="flex-1">
              <label
                htmlFor="invite-email"
                className="block text-xs font-medium text-muted-foreground"
              >
                {t("inviteEmailLabel")}
              </label>
              <input
                id="invite-email"
                type="email"
                required
                value={inviteEmail}
                onChange={(e) => setInviteEmail(e.target.value)}
                placeholder={t("inviteEmailPlaceholder")}
                className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
              />
            </div>

            <div className="sm:w-44">
              <label
                htmlFor="invite-role"
                className="block text-xs font-medium text-muted-foreground"
              >
                {t("inviteRoleLabel")}
              </label>
              <select
                id="invite-role"
                value={inviteRole}
                onChange={(e) => setInviteRole(e.target.value as WorkspaceRole)}
                className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
              >
                <option value="owner">{tRoles("owner")}</option>
                <option value="staff">{tRoles("staff")}</option>
                <option value="reviewer">{tRoles("reviewer")}</option>
              </select>
            </div>

            <button
              type="submit"
              disabled={inviting}
              className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:opacity-90 disabled:opacity-50"
            >
              {inviting ? t("inviting") : t("inviteSubmit")}
            </button>
          </form>
        </section>
      ) : (
        <div className="rounded-lg border border-border bg-card px-4 py-3 text-sm text-muted-foreground">
          {t("ownerOnlyNotice")}
        </div>
      )}

      <section className="overflow-x-auto rounded-xl border border-border bg-card shadow-sm">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-muted/40 text-xs font-semibold text-muted-foreground">
              <th className="px-4 py-3">{t("table.name")}</th>
              <th className="px-4 py-3">{t("table.email")}</th>
              <th className="px-4 py-3">{t("table.role")}</th>
              <th className="px-4 py-3">{t("table.joined")}</th>
            </tr>
          </thead>
          <tbody>
            {members.map((member) => (
              <tr
                key={member.user_id}
                className="border-b border-border last:border-b-0"
              >
                <td className="px-4 py-3 font-medium text-foreground">
                  {member.name}
                </td>
                <td className="px-4 py-3 text-muted-foreground">
                  {member.email}
                </td>
                <td className="px-4 py-3">
                  {isOwner ? (
                    <select
                      aria-label={member.email}
                      value={member.role}
                      disabled={updatingUserId === member.user_id}
                      onChange={(e) =>
                        void handleRoleChange(
                          member.user_id,
                          e.target.value as WorkspaceRole,
                        )
                      }
                      className="rounded-md border border-border bg-background px-2.5 py-1 text-sm text-foreground disabled:opacity-50"
                    >
                      <option value="owner">{tRoles("owner")}</option>
                      <option value="staff">{tRoles("staff")}</option>
                      <option value="reviewer">{tRoles("reviewer")}</option>
                    </select>
                  ) : (
                    <span className="rounded bg-muted px-2 py-0.5 text-xs font-medium text-foreground">
                      {tRoles(member.role)}
                    </span>
                  )}
                </td>
                <td className="px-4 py-3 text-muted-foreground">
                  {new Date(member.joined_at).toLocaleDateString(locale)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
