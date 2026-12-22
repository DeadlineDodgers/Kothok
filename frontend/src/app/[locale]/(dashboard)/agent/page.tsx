"use client";

import { useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { apiClient } from "@/api/client";

type Tone = "friendly" | "formal" | "concise";
type AgentLanguage = "bn" | "en" | "mixed";

export default function AgentSettingsPage() {
  const t = useTranslations("agentSettings");
  const locale = useLocale();
  const [name, setName] = useState("");
  const [tone, setTone] = useState<Tone>("friendly");
  const [voice, setVoice] = useState("bn-BD-default");
  const [greeting, setGreeting] = useState("");
  const [languages, setLanguages] = useState<AgentLanguage[]>(["bn", "en"]);
  const [saving, setSaving] = useState(false);
  const [loadState, setLoadState] = useState<"loading" | "ready" | "failed">(
    "loading",
  );
  const [canEdit, setCanEdit] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadInitial() {
      try {
        const [meRes, versionsRes] = await Promise.all([
          apiClient.GET("/api/v1/auth/me"),
          apiClient.GET("/api/v1/agents/versions"),
        ]);
        if (!active) return;
        if (!meRes.data || !versionsRes.data) {
          setLoadState("failed");
          return;
        }
        setCanEdit(meRes.data.role === "owner");
        const latest = versionsRes.data.items[0];
        if (latest) {
          setName(latest.name);
          setTone(latest.tone);
          setVoice(latest.voice);
          setGreeting(latest.greeting);
          setLanguages(latest.languages);
          setLoadState("ready");
          return;
        }
        const packRes = await apiClient.GET("/api/v1/agents/vertical-pack");
        if (!active) return;
        if (!packRes.data) {
          setLoadState("failed");
          return;
        }
        setTone(packRes.data.default_tone);
        setGreeting(
          locale === "bn"
            ? packRes.data.default_greeting_bn
            : packRes.data.default_greeting_en,
        );
        setLoadState("ready");
      } catch {
        if (active) setLoadState("failed");
      }
    }
    void loadInitial();
    return () => {
      active = false;
    };
  }, [locale]);

  function toggleLanguage(lang: AgentLanguage) {
    setLanguages((prev) =>
      prev.includes(lang)
        ? prev.filter((item) => item !== lang)
        : [...prev, lang],
    );
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (languages.length === 0) {
      setStatusMessage(t("languageRequired"));
      return;
    }

    setSaving(true);
    setStatusMessage(null);
    try {
      const { error } = await apiClient.POST("/api/v1/agents/versions", {
        body: { name, tone, voice, greeting, languages },
      });
      if (!error) {
        setStatusMessage(t("saved"));
        return;
      }
      const serialized = JSON.stringify(error);
      if (serialized.includes("ai_disclosure_missing")) {
        setStatusMessage(t("disclosureMissing"));
      } else {
        setStatusMessage(t("saveError"));
      }
    } catch {
      setStatusMessage(t("saveError"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-foreground sm:text-2xl">
          {t("title")}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">{t("subtitle")}</p>
      </div>

      {loadState === "loading" && (
        <p className="text-sm text-muted-foreground">{t("loading")}</p>
      )}
      {loadState === "failed" && (
        <p role="alert" className="text-sm text-destructive">
          {t("loadError")}
        </p>
      )}

      {loadState === "ready" && (
        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-xl border border-border bg-card p-5"
        >
          {!canEdit && (
            <p className="text-sm text-muted-foreground">
              {t("ownerOnlyNotice")}
            </p>
          )}
          <fieldset disabled={!canEdit} className="space-y-4">
            <div>
              <label
                htmlFor="agent-name"
                className="block text-sm font-medium text-foreground"
              >
                {t("nameLabel")}
              </label>
              <input
                id="agent-name"
                type="text"
                required
                maxLength={120}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder={t("namePlaceholder")}
                className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="agent-tone"
                  className="block text-sm font-medium text-foreground"
                >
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
                <label
                  htmlFor="agent-voice"
                  className="block text-sm font-medium text-foreground"
                >
                  {t("voiceLabel")}
                </label>
                <input
                  id="agent-voice"
                  type="text"
                  required
                  maxLength={80}
                  value={voice}
                  onChange={(e) => setVoice(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="agent-greeting"
                className="block text-sm font-medium text-foreground"
              >
                {t("greetingLabel")}
              </label>
              <textarea
                id="agent-greeting"
                rows={3}
                required
                maxLength={500}
                value={greeting}
                onChange={(e) => setGreeting(e.target.value)}
                placeholder={t("greetingPlaceholder")}
                className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
              <p className="mt-1 text-xs text-muted-foreground">
                {t("disclosureHint")}
              </p>
            </div>

            <div>
              <span className="block text-sm font-medium text-foreground">
                {t("languagesLabel")}
              </span>
              <div className="mt-2 flex flex-wrap gap-3">
                {(["bn", "en", "mixed"] as const).map((lang) => (
                  <label
                    key={lang}
                    className="inline-flex items-center gap-2 text-sm"
                  >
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
          </fieldset>

          {statusMessage && (
            <p role="status" className="text-sm font-medium text-foreground">
              {statusMessage}
            </p>
          )}

          {canEdit && (
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:opacity-90 disabled:opacity-50"
            >
              {saving ? t("saving") : t("saveButton")}
            </button>
          )}
        </form>
      )}
    </div>
  );
}
