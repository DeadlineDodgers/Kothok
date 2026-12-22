"use client";

import { useState } from "react";
import {
  Bot,
  Database,
  FileCheck2,
  FlaskConical,
  LayoutDashboard,
  Menu,
  MessageSquare,
  PhoneForwarded,
  Settings,
  X,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/routing";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { cn } from "@/lib/utils";

type NavKey =
  | "overview"
  | "sources"
  | "facts"
  | "agent"
  | "tests"
  | "conversations"
  | "handoffs"
  | "settings";

const NAV_ITEMS: readonly {
  key: NavKey;
  href: string;
  active?: boolean;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  { key: "overview", href: "/dashboard", active: true, icon: LayoutDashboard },
  { key: "sources", href: "/sources", active: true, icon: Database },
  { key: "facts", href: "/dashboard", icon: FileCheck2 },
  { key: "agent", href: "/agent", active: true, icon: Bot },
  { key: "tests", href: "/dashboard", icon: FlaskConical },
  { key: "conversations", href: "/dashboard", icon: MessageSquare },
  { key: "handoffs", href: "/dashboard", icon: PhoneForwarded },
  { key: "settings", href: "/settings/members", active: true, icon: Settings },
];

/** Responsive dashboard shell usable from 360px mobile viewports to desktop (UI-03). */
export function DashboardShell({ children }: { children: React.ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const t = useTranslations("common");

  return (
    <div className="min-h-screen bg-muted/30 md:flex">
      <header className="sticky top-0 z-30 flex items-center justify-between gap-2 border-b border-border bg-card px-3 py-2.5 md:hidden">
        <div className="flex min-w-0 items-center gap-2">
          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            aria-expanded={menuOpen}
            aria-label={menuOpen ? t("closeMenu") : t("openMenu")}
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border bg-background text-foreground hover:bg-muted"
          >
            {menuOpen ? (
              <X className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Menu className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
          <Link href="/" className="truncate text-base font-bold text-foreground">
            {t("brand")}
          </Link>
        </div>
        <LanguageSwitcher />
      </header>

      <aside
        aria-label={t("navigation")}
        className={cn(
          "border-b border-border bg-card md:flex md:w-64 md:shrink-0 md:flex-col md:border-b-0 md:border-r",
          menuOpen ? "block" : "hidden",
        )}
      >
        <div className="hidden border-b border-border px-5 py-4 md:block">
          <Link href="/" className="text-xl font-bold text-foreground">
            {t("brand")}
          </Link>
          <p className="mt-0.5 text-xs text-muted-foreground">{t("tagline")}</p>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.key}
                href={item.href}
                onClick={() => setMenuOpen(false)}
                className={cn(
                  "flex items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  item.active
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground",
                )}
              >
                <span className="flex min-w-0 items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span className="truncate">{t(`nav.${item.key}`)}</span>
                </span>
                {!item.active && (
                  <span className="shrink-0 rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                    {t("comingSoon")}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="hidden items-center justify-end gap-3 border-b border-border bg-card px-6 py-3 md:flex">
          <WorkspaceSwitcher />
          <LanguageSwitcher />
        </div>
        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
