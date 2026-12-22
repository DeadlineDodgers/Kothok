"use client";

import { useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { apiClient } from "@/api/client";
import type { components } from "@/api/schema";
import {
  FormMessage,
  type Message,
  SubmitButton,
} from "@/components/FormParts";

type SourceRead = components["schemas"]["SourceRead"];
type Props = { onAdded: (source: SourceRead) => void };

const MAX_UPLOAD_BYTES = 20 * 1024 * 1024;
const ACCEPT = ".pdf,.docx,.txt,.md,.markdown,.csv";

/** Upload one file as a source (FR-2.04). */
export function UploadForm({ onAdded }: Props) {
  const t = useTranslations("sources.upload");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);
  const input = useRef<HTMLInputElement>(null);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = input.current?.files?.[0];
    if (!file) return;
    if (file.size > MAX_UPLOAD_BYTES) {
      setMessage({ kind: "error", text: t("tooLarge") });
      return;
    }

    setBusy(true);
    setMessage(null);
    try {
      const { data, response } = await apiClient.POST(
        "/api/v1/sources/upload",
        {
          // The generated type says string, but the API takes the file itself.
          body: { file: file as unknown as string },
          bodySerializer: () => {
            const form = new FormData();
            form.append("file", file);
            // The server's safe file name drops Bangla letters, so send the real one.
            form.append("title", file.name.normalize("NFC").slice(0, 200));
            return form;
          },
        },
      );
      if (data) {
        onAdded(data);
        if (data.status === "failed") {
          setMessage({ kind: "error", text: t("failed") });
          return;
        }
        if (input.current) input.current.value = "";
        setMessage({ kind: "success", text: t("added") });
      } else if (response.status === 413) {
        setMessage({ kind: "error", text: t("tooLarge") });
      } else {
        const text = response.status === 400 ? t("invalid") : t("failed");
        setMessage({ kind: "error", text });
      }
    } catch {
      setMessage({ kind: "error", text: t("failed") });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-3 rounded-xl border border-border bg-card p-5 shadow-sm"
    >
      <h2 className="text-base font-semibold text-foreground">{t("title")}</h2>
      <label className="block text-sm font-medium text-foreground">
        {t("label")}
        <input
          ref={input}
          type="file"
          required
          accept={ACCEPT}
          className="mt-1 block w-full text-sm font-normal"
        />
      </label>
      <p className="text-xs text-muted-foreground">{t("hint")}</p>
      <FormMessage message={message} />
      <SubmitButton
        busy={busy}
        label={t("submit")}
        busyLabel={t("submitting")}
      />
    </form>
  );
}

/** Write a note as a source (FR-2.06). */
export function NoteForm({ onAdded }: Props) {
  const t = useTranslations("sources.note");
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const { data } = await apiClient.POST("/api/v1/sources/manual", {
        body: { title, content },
      });
      if (data) onAdded(data);
      // Keep the text when it failed, so nobody types a long note twice.
      if (!data || data.status === "failed") {
        setMessage({ kind: "error", text: t("failed") });
        return;
      }
      setTitle("");
      setContent("");
      setMessage({ kind: "success", text: t("added") });
    } catch {
      setMessage({ kind: "error", text: t("failed") });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-3 rounded-xl border border-border bg-card p-5 shadow-sm"
    >
      <h2 className="text-base font-semibold text-foreground">{t("title")}</h2>
      <label className="block text-sm font-medium text-foreground">
        {t("titleLabel")}
        <input
          type="text"
          required
          maxLength={200}
          disabled={busy}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder={t("titlePlaceholder")}
          className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm font-normal"
        />
      </label>
      <label className="block text-sm font-medium text-foreground">
        {t("contentLabel")}
        <textarea
          required
          rows={4}
          maxLength={50000}
          disabled={busy}
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder={t("contentPlaceholder")}
          className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm font-normal"
        />
      </label>
      <FormMessage message={message} />
      <SubmitButton
        busy={busy}
        label={t("submit")}
        busyLabel={t("submitting")}
      />
    </form>
  );
}
