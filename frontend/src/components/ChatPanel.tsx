"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { apiClient } from "@/api/client";
import {
  chatSocketUrl,
  type ChatQuestion,
  type ChatServerMessage,
} from "@/api/chatSocket";
import { cn } from "@/lib/utils";

// Demo shop created by `make seed` (backend/scripts/seed.py).
export const DEMO_SHOP_ID = "0193a000-0000-7000-8000-000000000001";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type Status = "connecting" | "ready" | "loginFailed" | "closed";
type SourceMeta = { title: string; url?: string | null };
type Turn = {
  role: "user" | "agent";
  text: string;
  sources?: string[];
  done?: boolean;
  failed?: boolean;
};

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function isHttpUrl(value: string): boolean {
  return /^https?:\/\//i.test(value);
}

function dedupeSources(sources: readonly string[]): string[] {
  return Array.from(new Set(sources.filter(Boolean)));
}

/** Test chat panel (F4-7, FR-4.10): streams replies and shows cited source titles. */
export function ChatPanel() {
  const t = useTranslations("chat");
  const [status, setStatus] = useState<Status>("connecting");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [sourcesById, setSourcesById] = useState<Record<string, SourceMeta>>(
    {},
  );
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState("");
  const socketRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    let cancelled = false;

    const updateLastAgent = (change: (turn: Turn) => Turn) =>
      setTurns((prev) => {
        const last = prev.at(-1);
        if (!last || last.role !== "agent") return prev;
        return [...prev.slice(0, -1), change(last)];
      });

    async function connect() {
      const { error } = await apiClient.POST("/api/v1/auth/dev-login", {
        body: {
          email: "owner@demo.local",
          workspace_id: DEMO_SHOP_ID,
          role: "owner",
        },
        credentials: "include",
      });
      if (cancelled) return;
      if (error) {
        setStatus("loginFailed");
        return;
      }

      void loadSources();
      const socket = new WebSocket(chatSocketUrl(API_URL));
      socketRef.current = socket;
      socket.onopen = () => setStatus("ready");
      socket.onclose = () => {
        setStatus("closed");
        setBusy(false);
      };
      socket.onmessage = (event: MessageEvent<string>) => {
        const msg = JSON.parse(event.data) as ChatServerMessage;
        if (msg.type === "delta") {
          updateLastAgent((turn) => ({ ...turn, text: turn.text + msg.text }));
        } else if (msg.type === "error") {
          updateLastAgent((turn) => ({ ...turn, failed: true }));
          setBusy(false);
        } else {
          updateLastAgent((turn) => ({
            ...turn,
            sources: dedupeSources(msg.sources),
            done: true,
          }));
          setBusy(false);
        }
      };
    }

    async function loadSources() {
      try {
        const { data } = await apiClient.GET("/api/v1/sources", {
          credentials: "include",
        });
        if (cancelled || !data?.items) return;
        const mapped: Record<string, SourceMeta> = {};
        for (const item of data.items) {
          mapped[item.id] = { title: item.title, url: item.url };
        }
        setSourcesById(mapped);
      } catch {
        // Non-fatal: unmapped UUIDs fall back to "Unknown source".
      }
    }

    void connect();
    return () => {
      cancelled = true;
      socketRef.current?.close();
    };
  }, []);

  function send(event: React.FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    const socket = socketRef.current;
    if (!text || !socket || status !== "ready" || busy) return;

    const question: ChatQuestion = { type: "question", text };
    socket.send(JSON.stringify(question));
    setTurns((prev) => [
      ...prev,
      { role: "user", text },
      { role: "agent", text: "" },
    ]);
    setDraft("");
    setBusy(true);
  }

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-4">
      <div>
        <h1 className="text-xl font-bold text-foreground sm:text-2xl">
          {t("title")}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">{t("subtitle")}</p>
        <div className="mt-2 flex items-center justify-between gap-2">
          <p role="status" className="text-xs text-muted-foreground">
            {t(`status.${status}`)}
          </p>
          {turns.length > 0 && (
            <button
              type="button"
              onClick={() => setTurns([])}
              disabled={busy}
              className="text-xs text-muted-foreground underline underline-offset-2 hover:text-foreground disabled:opacity-50"
            >
              {t("clear")}
            </button>
          )}
        </div>
      </div>

      <ol className="flex min-h-48 flex-col gap-2 rounded-xl border border-border bg-card p-4">
        {turns.length === 0 && (
          <li className="text-sm text-muted-foreground">{t("empty")}</li>
        )}
        {turns.map((turn, index) => (
          <li
            key={index}
            className={cn(
              "max-w-[85%] rounded-lg px-3 py-2 text-sm",
              turn.role === "user"
                ? "self-end bg-primary text-primary-foreground"
                : "self-start bg-muted text-foreground",
            )}
          >
            <span className="sr-only">{t(turn.role)}</span>
            <span className="whitespace-pre-wrap">{turn.text}</span>
            {turn.role === "agent" && turn.done && !turn.failed && (
              <div className="mt-2 border-t border-border/60 pt-1.5 text-xs text-muted-foreground">
                {turn.sources && turn.sources.length > 0 ? (
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-medium text-foreground">
                      {t("sourcesLabel")}
                    </span>
                    {turn.sources.map((source) => {
                      const meta = sourcesById[source];
                      if (meta) {
                        if (meta.url && isHttpUrl(meta.url)) {
                          return (
                            <a
                              key={source}
                              href={meta.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="break-all rounded bg-background px-1.5 py-0.5 text-primary underline underline-offset-2 hover:opacity-80"
                            >
                              {meta.title}
                            </a>
                          );
                        }
                        return (
                          <span
                            key={source}
                            className="break-words rounded bg-background px-1.5 py-0.5 text-foreground"
                          >
                            {meta.title}
                          </span>
                        );
                      }
                      if (isHttpUrl(source)) {
                        return (
                          <a
                            key={source}
                            href={source}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="break-all rounded bg-background px-1.5 py-0.5 text-primary underline underline-offset-2 hover:opacity-80"
                          >
                            {source}
                          </a>
                        );
                      }
                      if (UUID_RE.test(source)) {
                        return (
                          <span
                            key={source}
                            className="rounded bg-background px-1.5 py-0.5 text-muted-foreground"
                          >
                            {t("unknownSource")}
                          </span>
                        );
                      }
                      return (
                        <span
                          key={source}
                          className="break-all rounded bg-background px-1.5 py-0.5 font-mono text-foreground"
                        >
                          {source}
                        </span>
                      );
                    })}
                  </div>
                ) : (
                  <span>{t("noSources")}</span>
                )}
              </div>
            )}
            {turn.failed && (
              <span className="mt-1 block text-xs text-destructive">
                {t("failed")}
              </span>
            )}
          </li>
        ))}
      </ol>

      <form onSubmit={send} className="flex gap-2">
        <input
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder={t("placeholder")}
          aria-label={t("placeholder")}
          maxLength={2000}
          className="min-w-0 flex-1 rounded-md border border-border bg-background px-3 py-2 text-sm"
        />
        <button
          type="submit"
          disabled={status !== "ready" || busy}
          className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
        >
          {t("send")}
        </button>
      </form>
    </div>
  );
}
