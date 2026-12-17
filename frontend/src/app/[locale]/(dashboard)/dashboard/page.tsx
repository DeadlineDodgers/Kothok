import { getTranslations, setRequestLocale } from "next-intl/server";
import { ThinSliceChat } from "@/components/ThinSliceChat";

type Props = {
  params: Promise<{ locale: string }>;
};

export default async function DashboardPage({ params }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("dashboard");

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

      <ThinSliceChat />
    </div>
  );
}
