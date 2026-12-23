"use client";

import { useLocale, useTranslations } from "next-intl";
import type { components } from "@/api/schema";
import { cn } from "@/lib/utils";

export type AgentVersionItem = components["schemas"]["AgentVersionRead"];

type Props = {
  versions: readonly AgentVersionItem[];
  canEdit: boolean;
  busyVersionId: string | null;
  actionMessage: string | null;
  onPublish: (versionId: string) => void;
  onRestore: (versionId: string) => void;
};

const STATUS_STYLES: Record<AgentVersionItem["status"], string> = {
  live: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  ready: "bg-sky-500/15 text-sky-700 dark:text-sky-300",
  retired: "bg-muted text-muted-foreground",
  draft: "bg-muted text-foreground",
  not_ready: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  needs_fixes: "bg-destructive/15 text-destructive",
};

function formatDate(iso: string | undefined, locale: string): string {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return new Intl.DateTimeFormat(locale, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(parsed);
}

/** Displays saved agent versions with Publish (ready) and Restore (retired) actions (F5, #86). */
export function AgentVersionHistory({
  versions,
  canEdit,
  busyVersionId,
  actionMessage,
  onPublish,
  onRestore,
}: Props) {
  const t = useTranslations("agentSettings.history");
  const locale = useLocale();

  return (
    <section
      aria-labelledby="agent-version-history-heading"
      className="space-y-4 rounded-xl border border-border bg-card p-5"
    >
      <div>
        <h2
          id="agent-version-history-heading"
          className="text-base font-semibold text-foreground"
        >
          {t("title")}
        </h2>
        <p className="mt-1 text-xs text-muted-foreground">{t("subtitle")}</p>
      </div>

      {actionMessage && (
        <p role="status" className="text-sm font-medium text-foreground">
          {actionMessage}
        </p>
      )}

      {versions.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("empty")}</p>
      ) : (
        <ul className="divide-y divide-border">
          {versions.map((version, index) => {
            const status = version.status ?? "draft";
            const number = version.version_number ?? versions.length - index;
            const key = version.id ?? `${number}-${index}`;
            const isBusy = busyVersionId !== null;
            const isThisBusy = busyVersionId === version.id;

            return (
              <li
                key={key}
                className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-semibold text-foreground">
                      {t("versionNumber", { number })}
                    </span>
                    <span className="truncate text-sm text-foreground">
                      {version.name}
                    </span>
                    <span
                      className={cn(
                        "rounded-full px-2 py-0.5 text-xs font-medium",
                        STATUS_STYLES[status],
                      )}
                    >
                      {t(`statuses.${status}`)}
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {formatDate(version.created_at, locale)}
                  </p>
                </div>

                {canEdit && version.id && status === "ready" && (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => onPublish(version.id)}
                    className="rounded-lg bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground hover:opacity-90 disabled:opacity-50"
                  >
                    {isThisBusy ? t("publishing") : t("publish")}
                  </button>
                )}

                {canEdit && version.id && status === "retired" && (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => onRestore(version.id)}
                    className="rounded-lg border border-border bg-background px-3 py-1.5 text-xs font-semibold text-foreground hover:bg-muted disabled:opacity-50"
                  >
                    {isThisBusy ? t("restoring") : t("restore")}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
