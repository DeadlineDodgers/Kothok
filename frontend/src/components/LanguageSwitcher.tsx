"use client";

import { Languages } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { usePathname, useRouter, type Locale } from "@/i18n/routing";
import { cn } from "@/lib/utils";

const LOCALES: readonly { code: Locale; labelKey: "languageBangla" | "languageEnglish" }[] = [
  { code: "bn", labelKey: "languageBangla" },
  { code: "en", labelKey: "languageEnglish" },
];

/** Toggle between Bangla (bn) and English (en) while preserving the current route. */
export function LanguageSwitcher() {
  const locale = useLocale();
  const pathname = usePathname();
  const router = useRouter();
  const t = useTranslations("common");

  function handleSelect(nextLocale: Locale) {
    if (nextLocale === locale) {
      return;
    }
    router.replace(pathname, { locale: nextLocale });
  }

  return (
    <div
      className="inline-flex items-center gap-1 rounded-lg border border-border bg-card p-1"
      role="group"
      aria-label={t("switchLanguageLabel")}
    >
      <Languages className="ml-1.5 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
      {LOCALES.map(({ code, labelKey }) => {
        const isActive = locale === code;
        return (
          <button
            key={code}
            type="button"
            onClick={() => handleSelect(code)}
            aria-pressed={isActive}
            className={cn(
              "rounded-md px-2.5 py-1 text-xs font-medium transition-colors sm:text-sm",
              isActive
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            {t(labelKey)}
          </button>
        );
      })}
    </div>
  );
}
