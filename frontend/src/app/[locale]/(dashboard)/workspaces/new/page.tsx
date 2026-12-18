import { setRequestLocale } from "next-intl/server";
import { WorkspaceCreateForm } from "@/components/WorkspaceCreateForm";

type Props = {
  params: Promise<{ locale: string }>;
};

export default async function NewWorkspacePage({ params }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);

  return <WorkspaceCreateForm />;
}
