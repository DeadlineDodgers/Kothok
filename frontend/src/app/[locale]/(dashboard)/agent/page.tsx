"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

type Tone = "friendly" | "formal" | "concise";

export default function AgentSettingsPage() {
  const t = useTranslations("agentSettings");
  const [name, setName] = useState("");
  const [tone, setTone] = useState<Tone>("friendly");
  const [voice, setVoice] = useState("bn-BD-default");
  const [greeting, setGreeting] = useState("");
  const [languages, setLanguages] = useState<string[]>(["bn", "en"]);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  function toggleLanguage(lang: string) {
    setLanguages((prev) =>
      prev.includes(lang) ? prev.filter((item) => item !== lang) : [...prev, lang],
    );
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
    const response = await fetch(`${apiBase}/api/v1/agents/versions`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, tone, voice, greeting, languages }),
    });
    setStatusMessage(response.ok ? t("saved") : t("saveError"));
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-foreground sm:text-2xl">{t("title")}</h1>
        <p className="mt-1 text-sm text-muted-foreground">{t("subtitle")}</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4 rounded-xl border border-border bg-card p-5">
        <div>
          <label htmlFor="agent-name" className="block text-sm font-medium text-foreground">
            {t("nameLabel")}
          </label>
          <input
            id="agent-name"
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t("namePlaceholder")}
            className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="agent-tone" className="block text-sm font-medium text-foreground">
              {t("toneLabel")}
            </label>
            <select
              id="agent-tone"
              value={tone}
              onChange={(e) => setTone(e.target.value as Tone)}
              className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            >
              <option value="friendly">{t("tones.friendly")}</option>
              <option value="formal">{t("tones.formal")}</option>
              <option value="concise">{t("tones.concise")}</option>
            </select>
          </div>

          <div>
            <label htmlFor="agent-voice" className="block text-sm font-medium text-foreground">
              {t("voiceLabel")}
            </label>
            <input
              id="agent-voice"
              type="text"
              required
              value={voice}
              onChange={(e) => setVoice(e.target.value)}
              className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div>
          <label htmlFor="agent-greeting" className="block text-sm font-medium text-foreground">
            {t("greetingLabel")}
          </label>
          <textarea
            id="agent-greeting"
            rows={3}
            required
            value={greeting}
            onChange={(e) => setGreeting(e.target.value)}
            placeholder={t("greetingPlaceholder")}
            className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
          <p className="mt-1 text-xs text-muted-foreground">{t("disclosureHint")}</p>
        </div>

        <div>
          <span className="block text-sm font-medium text-foreground">{t("languagesLabel")}</span>
          <div className="mt-2 flex flex-wrap gap-3">
            {(["bn", "en", "mixed"] as const).map((lang) => (
              <label key={lang} className="inline-flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={languages.includes(lang)}
                  onChange={() => toggleLanguage(lang)}
                />
                <span>{t(`languages.${lang}`)}</span>
              </label>
            ))}
          </div>
        </div>

        {statusMessage && <p className="text-sm font-medium text-foreground">{statusMessage}</p>}

        <button
          type="submit"
          className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:opacity-90"
        >
          {t("saveButton")}
        </button>
      </form>
    </div>
  );
}
