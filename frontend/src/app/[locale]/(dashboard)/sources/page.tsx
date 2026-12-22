import { setRequestLocale } from "next-intl/server";
import { SourcesManager } from "@/components/SourcesManager";

type Props = {
  params: Promise<{ locale: string }>;
};

export default async function SourcesPage({ params }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);

  return <SourcesManager />;
}
