"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { apiClient } from "@/api/client";
import type { components } from "@/api/schema";
import { NoteForm, UploadForm } from "@/components/SourceForms";
import { VocabularySection } from "@/components/VocabularySection";
import { Link } from "@/i18n/routing";
import { cn } from "@/lib/utils";

type SourceRead = components["schemas"]["SourceRead"];
type LoadState =
  "loading" | "ready" | "failed" | "unauthenticated" | "noWorkspace";

const POLL_MS = 3000;

const STATUS_STYLES: Record<SourceRead["status"], string> = {
  pending: "bg-muted text-foreground",
  processing: "bg-blue-50 text-blue-900",
  done: "bg-emerald-50 text-emerald-900",
  failed: "bg-red-50 text-red-800",
};

// TODO(#27): count website links too, once the crawler can finish them.
function isWorking(source: SourceRead) {
  return (
    source.kind !== "url" &&
    (source.status === "pending" || source.status === "processing")
  );
}

/** Sources page: add files and notes, watch their status, manage special words (F2-6). */
export function SourcesManager() {
  const t = useTranslations("sources");
  const tCommon = useTranslations("common");
  const locale = useLocale();
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [canEdit, setCanEdit] = useState(false);
  const [sources, setSources] = useState<SourceRead[]>([]);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteFailed, setDeleteFailed] = useState(false);
  // Goes up on every change, so a slow older answer never replaces a newer list.
  const listVersion = useRef(0);

  const refresh = useCallback(async () => {
    const version = ++listVersion.current;
    const { data } = await apiClient.GET("/api/v1/sources");
    if (data && version === listVersion.current) setSources(data.items);
    return Boolean(data);
  }, []);

  useEffect(() => {
    async function load() {
      try {
        const { data: me } = await apiClient.GET("/api/v1/auth/me");
        if (!me) return setLoadState("unauthenticated");
        if (!me.workspace_id) return setLoadState("noWorkspace");
        setCanEdit(me.role === "owner" || me.role === "staff");
        setLoadState((await refresh()) ? "ready" : "failed");
      } catch {
        setLoadState("failed");
      }
    }
    void load();
  }, [refresh]);

  const working = sources.some(isWorking);
  useEffect(() => {
    if (!working) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    function checkLater() {
      timer = setTimeout(async () => {
        // A missed check is fine: the next one comes in a few seconds.
        await refresh().catch(() => undefined);
        // Wait for the answer first, so checks never overlap on a slow connection.
        if (!stopped) checkLater();
      }, POLL_MS);
    }
    checkLater();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [working, refresh]);

  function handleAdded(source: SourceRead) {
    listVersion.current += 1;
    // A status check may have added it already, with a newer status.
    setSources((prev) =>
      prev.some((item) => item.id === source.id) ? prev : [source, ...prev],
    );
  }

  async function handleDelete(source: SourceRead) {
    if (!window.confirm(t("list.deleteConfirm", { title: source.title }))) {
      return;
    }
    setDeletingId(source.id);
    setDeleteFailed(false);
    try {
      const { response } = await apiClient.DELETE(
        "/api/v1/sources/{source_id}",
        { params: { path: { source_id: source.id } } },
      );
      // 404 means it is already gone, for example deleted in another tab.
      if (response.ok || response.status === 404) {
        listVersion.current += 1;
        setSources((prev) => prev.filter((item) => item.id !== source.id));
      } else {
        setDeleteFailed(true);
      }
    } catch {
      setDeleteFailed(true);
    } finally {
      setDeletingId(null);
    }
  }

  if (loadState === "unauthenticated" || loadState === "noWorkspace") {
    const signedOut = loadState === "unauthenticated";
    return (
      <div className="mx-auto max-w-xl rounded-xl border border-border bg-card p-6 shadow-sm">
        <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{t(loadState)}</p>
        <Link
          href={signedOut ? "/sign-in" : "/workspaces/new"}
          className="mt-4 inline-block rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground"
        >
          {tCommon(signedOut ? "signIn" : "newWorkspace")}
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

      {loadState === "loading" && (
        <p className="text-sm text-muted-foreground">{tCommon("loading")}</p>
      )}
      {loadState === "failed" && (
        <p role="alert" className="text-sm text-red-800">
          {t("loadFailed")}
        </p>
      )}

      {loadState === "ready" && (
        <>
          {canEdit ? (
            <div className="space-y-2">
              <div className="grid gap-4 md:grid-cols-2">
                <UploadForm onAdded={handleAdded} />
                <NoteForm onAdded={handleAdded} />
              </div>
              <p className="text-xs text-muted-foreground">
                {t("websiteSoon")}
              </p>
            </div>
          ) : (
            <p className="rounded-lg border border-border bg-card px-4 py-3 text-sm text-muted-foreground">
              {t("readOnlyNotice")}
            </p>
          )}

          <section className="rounded-xl border border-border bg-card p-5 shadow-sm">
            <h2 className="text-base font-semibold text-foreground">
              {t("list.title")}
            </h2>
            {deleteFailed && (
              <p role="alert" className="mt-2 text-sm text-red-800">
                {t("list.deleteFailed")}
              </p>
            )}
            {sources.length === 0 ? (
              <p className="mt-2 text-sm text-muted-foreground">
                {t("list.empty")}
              </p>
            ) : (
              <ul className="mt-2 divide-y divide-border">
                {sources.map((source) => (
                  <li
                    key={source.id}
                    className="flex flex-wrap items-center gap-x-4 gap-y-1 py-3"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="break-words text-sm font-medium text-foreground">
                        {source.title}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {[
                          t(`kinds.${source.kind}`),
                          new Date(source.created_at).toLocaleDateString(
                            locale,
                          ),
                        ].join(" · ")}
                      </p>
                      {source.status === "failed" && source.error_reason && (
                        <p className="break-words text-xs text-red-800">
                          {source.error_reason}
                        </p>
                      )}
                    </div>
                    <span
                      className={cn(
                        "rounded px-2 py-0.5 text-xs font-medium",
                        STATUS_STYLES[source.status],
                      )}
                    >
                      {t(`statuses.${source.status}`)}
                    </span>
                    {canEdit && (
                      <button
                        type="button"
                        aria-label={t("list.deleteLabel", {
                          title: source.title,
                        })}
                        disabled={deletingId === source.id}
                        onClick={() => void handleDelete(source)}
                        className="rounded-md border border-border px-2.5 py-1 text-xs text-foreground hover:bg-muted disabled:opacity-50"
                      >
                        {t("list.delete")}
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <VocabularySection canEdit={canEdit} />
        </>
      )}
    </div>
  );
}
