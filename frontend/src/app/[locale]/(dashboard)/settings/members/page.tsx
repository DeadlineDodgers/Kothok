import { setRequestLocale } from "next-intl/server";
import { MembersManager } from "@/components/MembersManager";

type Props = {
  params: Promise<{ locale: string }>;
};

export default async function MembersSettingsPage({ params }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);

  return <MembersManager />;
}
