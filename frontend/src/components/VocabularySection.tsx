"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { apiClient } from "@/api/client";
import type { components } from "@/api/schema";
import {
  FormMessage,
  type Message,
  SubmitButton,
} from "@/components/FormParts";

type VocabularyRead = components["schemas"]["VocabularyRead"];

/** Special words with their spellings and pronunciation (FR-2.07). */
export function VocabularySection({ canEdit }: { canEdit: boolean }) {
  const t = useTranslations("sources.vocabulary");
  const tSources = useTranslations("sources");
  const [terms, setTerms] = useState<VocabularyRead[] | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [term, setTerm] = useState("");
  const [variants, setVariants] = useState("");
  const [pronunciation, setPronunciation] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  useEffect(() => {
    apiClient
      .GET("/api/v1/vocabulary")
      .then(({ data }) => (data ? setTerms(data.items) : setLoadFailed(true)))
      .catch(() => setLoadFailed(true));
  }, []);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const { data, response } = await apiClient.POST("/api/v1/vocabulary", {
        body: {
          term,
          variants: variants
            .split(",")
            .map((item) => item.trim())
            .filter(Boolean),
          pronunciation: pronunciation.trim() || null,
        },
      });
      if (!data) {
        const text = response.status === 409 ? t("exists") : t("failed");
        setMessage({ kind: "error", text });
        return;
      }
      setTerms((prev) =>
        [...(prev ?? []), data].sort((a, b) => a.term.localeCompare(b.term)),
      );
      setTerm("");
      setVariants("");
      setPronunciation("");
      setMessage({ kind: "success", text: t("added") });
    } catch {
      setMessage({ kind: "error", text: t("failed") });
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(item: VocabularyRead) {
    if (!window.confirm(t("deleteConfirm", { term: item.term }))) return;
    setMessage(null);
    try {
      const { response } = await apiClient.DELETE(
        "/api/v1/vocabulary/{term_id}",
        { params: { path: { term_id: item.id } } },
      );
      if (response.ok || response.status === 404) {
        setTerms((prev) => (prev ?? []).filter(({ id }) => id !== item.id));
        return;
      }
    } catch {
      // Fall through to the same message as a refused delete.
    }
    setMessage({ kind: "error", text: tSources("list.deleteFailed") });
  }

  const inputClass =
    "mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm font-normal";

  return (
    <section className="space-y-3 rounded-xl border border-border bg-card p-5 shadow-sm">
      <div>
        <h2 className="text-base font-semibold text-foreground">
          {t("title")}
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">{t("subtitle")}</p>
      </div>

      {canEdit && (
        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="block text-sm font-medium text-foreground">
              {t("termLabel")}
              <input
                type="text"
                required
                maxLength={120}
                value={term}
                onChange={(e) => setTerm(e.target.value)}
                placeholder={t("termPlaceholder")}
                className={inputClass}
              />
            </label>
            <label className="block text-sm font-medium text-foreground">
              {t("variantsLabel")}
              <input
                type="text"
                value={variants}
                onChange={(e) => setVariants(e.target.value)}
                placeholder={t("variantsPlaceholder")}
                className={inputClass}
              />
            </label>
            <label className="block text-sm font-medium text-foreground">
              {t("pronunciationLabel")}
              <input
                type="text"
                maxLength={200}
                value={pronunciation}
                onChange={(e) => setPronunciation(e.target.value)}
                placeholder={t("pronunciationPlaceholder")}
                className={inputClass}
              />
            </label>
          </div>
          <p className="text-xs text-muted-foreground">{t("variantsHint")}</p>
          <SubmitButton
            busy={busy}
            label={t("submit")}
            busyLabel={t("submitting")}
          />
        </form>
      )}
      <FormMessage message={message} />

      {loadFailed && (
        <p role="alert" className="text-sm text-red-800">
          {tSources("loadFailed")}
        </p>
      )}
      {terms?.length === 0 && (
        <p className="text-sm text-muted-foreground">{t("empty")}</p>
      )}
      <ul className="divide-y divide-border">
        {terms?.map((item) => (
          <li key={item.id} className="flex items-center gap-4 py-2 text-sm">
            <div className="min-w-0 flex-1 break-words">
              <span className="font-medium text-foreground">{item.term}</span>
              <span className="text-muted-foreground">
                {[...item.variants, item.pronunciation]
                  .filter(Boolean)
                  .map((text) => ` · ${text}`)}
              </span>
            </div>
            {canEdit && (
              <button
                type="button"
                aria-label={tSources("list.deleteLabel", { title: item.term })}
                onClick={() => void handleDelete(item)}
                className="rounded-md border border-border px-2.5 py-1 text-xs text-foreground hover:bg-muted"
              >
                {tSources("list.delete")}
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
