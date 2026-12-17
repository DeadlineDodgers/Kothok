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
type Turn = { role: "user" | "agent"; text: string; failed?: boolean };

/** Thin-slice chat (F0-10): dev login, one socket, reply streamed word by word. */
export function ChatPanel() {
  const t = useTranslations("chat");
  const [status, setStatus] = useState<Status>("connecting");
  const [turns, setTurns] = useState<Turn[]>([]);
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
          setBusy(false);
        }
      };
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
        <p role="status" className="mt-2 text-xs text-muted-foreground">
          {t(`status.${status}`)}
        </p>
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
            <span>{turn.text}</span>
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
