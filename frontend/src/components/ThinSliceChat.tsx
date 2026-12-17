"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";

type ChatEntry = {
  id: number;
  sender: "user" | "agent";
  text: string;
};

type WsStatus = "connecting" | "connected" | "disconnected";

function getWsUrl(): string {
  const apiUrl =
    process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  return apiUrl.replace(/^http/, "ws") + "/api/v1/ws/chat";
}

export function ThinSliceChat() {
  const t = useTranslations("dashboard.thinSlice");
  const [status, setStatus] = useState<WsStatus>("connecting");
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [entries, setEntries] = useState<ChatEntry[]>([]);
  const wsRef = useRef<WebSocket | null>(null);
  const nextIdRef = useRef(1);

  useEffect(() => {
    const ws = new WebSocket(getWsUrl());
    wsRef.current = ws;

    ws.onopen = () => setStatus("connected");
    ws.onclose = () => {
      setStatus("disconnected");
      setStreaming(false);
    };
    ws.onerror = () => {
      setStatus("disconnected");
      setStreaming(false);
    };
    ws.onmessage = (event: MessageEvent<string>) => {
      const frame = JSON.parse(event.data) as {
        type: string;
        text?: string;
        message?: string;
      };
      if (frame.type === "token" && frame.text) {
        const tokenText = frame.text;
        setEntries((prev) => {
          const last = prev[prev.length - 1];
          if (last && last.sender === "agent") {
            return [
              ...prev.slice(0, -1),
              { ...last, text: last.text + tokenText },
            ];
          }
          const id = nextIdRef.current++;
          return [...prev, { id, sender: "agent", text: tokenText }];
        });
      } else if (frame.type === "done") {
        setStreaming(false);
      } else if (frame.type === "error" && frame.message) {
        const errMsg = frame.message;
        const id = nextIdRef.current++;
        setEntries((prev) => [
          ...prev,
          { id, sender: "agent", text: errMsg },
        ]);
        setStreaming(false);
      }
    };

    return () => {
      ws.close();
    };
  }, []);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || !wsRef.current || status !== "connected" || streaming) {
      return;
    }
    const id = nextIdRef.current++;
    setEntries((prev) => [...prev, { id, sender: "user", text: trimmed }]);
    setInput("");
    setStreaming(true);
    wsRef.current.send(JSON.stringify({ question: trimmed }));
  }

  const statusLabel =
    status === "connected"
      ? t("statusConnected")
      : status === "connecting"
        ? t("statusConnecting")
        : t("statusDisconnected");

  return (
    <section className="rounded-xl border border-border bg-card p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-foreground">
            {t("title")}
          </h2>
          <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
        </div>
        <span
          data-testid="ws-status"
          className="rounded-full border border-border px-2.5 py-0.5 text-xs text-muted-foreground"
        >
          {statusLabel}
        </span>
      </div>

      <div className="mt-4 min-h-28 space-y-2 rounded-lg border border-border bg-background p-3">
        {entries.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("emptyHint")}</p>
        ) : (
          entries.map((entry) => (
            <div key={entry.id} className="flex gap-1.5 text-sm">
              <span className="font-semibold text-foreground">
                {entry.sender === "user" ? t("you") : t("agent")}
              </span>
              <span className="text-foreground">{entry.text}</span>
            </div>
          ))
        )}
      </div>

      <form onSubmit={handleSubmit} className="mt-3 flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t("placeholder")}
          className="flex-1 rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
        />
        <button
          type="submit"
          disabled={status !== "connected" || streaming || !input.trim()}
          className="rounded-lg bg-foreground px-4 py-2 text-sm font-medium text-background disabled:opacity-50"
        >
          {streaming ? t("sending") : t("send")}
        </button>
      </form>
    </section>
  );
}
