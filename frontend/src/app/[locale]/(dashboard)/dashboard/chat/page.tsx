import { setRequestLocale } from "next-intl/server";
import { ChatPanel } from "@/components/ChatPanel";

type Props = {
  params: Promise<{ locale: string }>;
};

export default async function ChatPage({ params }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <ChatPanel />;
}
