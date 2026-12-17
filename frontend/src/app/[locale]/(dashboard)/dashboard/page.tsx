import { getTranslations, setRequestLocale } from "next-intl/server";
import { Link } from "@/i18n/routing";

type Props = {
  params: Promise<{ locale: string }>;
};

export default async function DashboardPage({ params }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("dashboard");
  const tChat = await getTranslations("chat");

  const cards = [
    {
      key: "sources",
      title: t("cards.sourcesTitle"),
      body: t("cards.sourcesBody"),
    },
    {
      key: "facts",
      title: t("cards.factsTitle"),
      body: t("cards.factsBody"),
    },
    {
      key: "verification",
      title: t("cards.verificationTitle"),
      body: t("cards.verificationBody"),
    },
  ];

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-foreground sm:text-2xl">
          {t("title")}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">{t("subtitle")}</p>
        <Link
          href="/dashboard/chat"
          className="mt-3 inline-block rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground"
        >
          {tChat("open")}
        </Link>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {cards.map((card) => (
          <section
            key={card.key}
            className="rounded-xl border border-border bg-card p-4 shadow-sm"
          >
            <h2 className="text-base font-semibold text-foreground">
              {card.title}
            </h2>
            <p className="mt-1.5 text-sm text-muted-foreground">{card.body}</p>
          </section>
        ))}
      </div>
    </div>
  );
}
