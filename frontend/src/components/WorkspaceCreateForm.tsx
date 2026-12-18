"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { apiClient } from "@/api/client";
import type { components } from "@/api/schema";
import { useRouter } from "@/i18n/routing";

type VerticalType = components["schemas"]["WorkspaceCreate"]["vertical"];
type LanguageCode = "bn" | "en";

export function WorkspaceCreateForm() {
  const t = useTranslations("workspaces");
  const router = useRouter();

  const [name, setName] = useState("");
  const [websiteUrl, setWebsiteUrl] = useState("");
  const [vertical, setVertical] = useState<VerticalType>("ecommerce");
  const [languages, setLanguages] = useState<LanguageCode[]>(["bn", "en"]);
  const [timezone, setTimezone] = useState("Asia/Dhaka");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  function toggleLanguage(lang: LanguageCode) {
    setLanguages((prev) =>
      prev.includes(lang) ? prev.filter((item) => item !== lang) : [...prev, lang],
    );
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (languages.length === 0) {
      setErrorMsg(t("languageRequired"));
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);

    try {
      const { error } = await apiClient.POST("/api/v1/workspaces", {
        body: {
          name: name.trim(),
          website_url: websiteUrl.trim(),
          vertical,
          languages,
          timezone: timezone.trim() || "Asia/Dhaka",
        },
      });
      if (error) {
        setErrorMsg(t("createFailed"));
        return;
      }

      router.push("/dashboard");
      router.refresh();
    } catch {
      setErrorMsg(t("createFailed"));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-xl rounded-xl border border-border bg-card p-6 shadow-sm">
      <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      <p className="mt-1 text-sm text-muted-foreground">{t("subtitle")}</p>

      {errorMsg && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-800"
        >
          {errorMsg}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        <div>
          <label
            htmlFor="workspace-name"
            className="block text-sm font-medium text-foreground"
          >
            {t("nameLabel")}
          </label>
          <input
            id="workspace-name"
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t("namePlaceholder")}
            className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
        </div>

        <div>
          <label
            htmlFor="workspace-website"
            className="block text-sm font-medium text-foreground"
          >
            {t("websiteLabel")}
          </label>
          <input
            id="workspace-website"
            type="url"
            required
            value={websiteUrl}
            onChange={(e) => setWebsiteUrl(e.target.value)}
            placeholder={t("websitePlaceholder")}
            className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
        </div>

        <div>
          <label
            htmlFor="workspace-vertical"
            className="block text-sm font-medium text-foreground"
          >
            {t("verticalLabel")}
          </label>
          <select
            id="workspace-vertical"
            value={vertical}
            onChange={(e) => setVertical(e.target.value as VerticalType)}
            className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          >
            <option value="ecommerce">{t("verticals.ecommerce")}</option>
            <option value="bank">{t("verticals.bank")}</option>
            <option value="islamic">{t("verticals.islamic")}</option>
          </select>
        </div>

        <fieldset>
          <legend className="block text-sm font-medium text-foreground">
            {t("languagesLabel")}
          </legend>
          <div className="mt-2 flex flex-wrap gap-4">
            <label className="inline-flex items-center gap-2 text-sm text-foreground">
              <input
                type="checkbox"
                checked={languages.includes("bn")}
                onChange={() => toggleLanguage("bn")}
                className="h-4 w-4 rounded border-border"
              />
              <span>{t("languageBn")}</span>
            </label>
            <label className="inline-flex items-center gap-2 text-sm text-foreground">
              <input
                type="checkbox"
                checked={languages.includes("en")}
                onChange={() => toggleLanguage("en")}
                className="h-4 w-4 rounded border-border"
              />
              <span>{t("languageEn")}</span>
            </label>
          </div>
        </fieldset>

        <div>
          <label
            htmlFor="workspace-timezone"
            className="block text-sm font-medium text-foreground"
          >
            {t("timezoneLabel")}
          </label>
          <input
            id="workspace-timezone"
            type="text"
            required
            value={timezone}
            onChange={(e) => setTimezone(e.target.value)}
            className="mt-1 w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground hover:opacity-90 disabled:opacity-50"
        >
          {submitting ? t("creating") : t("submit")}
        </button>
      </form>
    </div>
  );
}
