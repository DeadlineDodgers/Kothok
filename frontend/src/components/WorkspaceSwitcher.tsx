"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { apiClient } from "@/api/client";
import type { components } from "@/api/schema";
import { Link, useRouter } from "@/i18n/routing";

type WorkspaceRead = components["schemas"]["WorkspaceRead"];

export function WorkspaceSwitcher() {
  const t = useTranslations("common");
  const router = useRouter();

  const [activeWorkspaceId, setActiveWorkspaceId] = useState<string | null>(
    null,
  );
  const [workspaces, setWorkspaces] = useState<WorkspaceRead[]>([]);
  const [signedIn, setSignedIn] = useState(false);
  const [switching, setSwitching] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const meRes = await apiClient.GET("/api/v1/auth/me");
        if (cancelled || !meRes.data) {
          return;
        }
        setSignedIn(true);
        setActiveWorkspaceId(meRes.data.workspace_id ?? null);

        const listRes = await apiClient.GET("/api/v1/workspaces");
        if (!cancelled && listRes.data) {
          setWorkspaces(listRes.data);
        }
      } catch {
        // Ignore network errors when unauthenticated or in offline unit tests.
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSwitch(nextWorkspaceId: string) {
    setSwitching(true);
    try {
      const { data } = await apiClient.POST("/api/v1/auth/switch-workspace", {
        body: { workspace_id: nextWorkspaceId },
      });
      if (data) {
        // A full reload, so no page keeps data of the old workspace.
        window.location.reload();
      }
    } finally {
      setSwitching(false);
    }
  }

  async function handleSignOut() {
    try {
      await apiClient.POST("/api/v1/auth/logout");
    } finally {
      setSignedIn(false);
      setWorkspaces([]);
      setActiveWorkspaceId(null);
      router.push("/sign-in");
      router.refresh();
    }
  }

  if (!signedIn) {
    return (
      <Link
        href="/sign-in"
        className="rounded-md border border-border bg-background px-3 py-1.5 text-xs font-medium text-foreground hover:bg-muted"
      >
        {t("signIn")}
      </Link>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      {workspaces.length > 0 && (
        <select
          aria-label={t("switchWorkspace")}
          value={activeWorkspaceId ?? workspaces[0]?.id ?? ""}
          disabled={switching}
          onChange={(e) => void handleSwitch(e.target.value)}
          className="rounded-md border border-border bg-background px-2.5 py-1.5 text-xs font-medium text-foreground disabled:opacity-50"
        >
          {workspaces.map((ws) => (
            <option key={ws.id} value={ws.id}>
              {ws.name}
            </option>
          ))}
        </select>
      )}
      <Link
        href="/workspaces/new"
        className="rounded-md border border-border bg-background px-2.5 py-1.5 text-xs font-medium text-foreground hover:bg-muted"
      >
        {t("newWorkspace")}
      </Link>
      <button
        type="button"
        onClick={() => void handleSignOut()}
        className="rounded-md border border-border bg-background px-2.5 py-1.5 text-xs font-medium text-foreground hover:bg-muted"
      >
        {t("signOut")}
      </button>
    </div>
  );
}
