export type Message = { kind: "success" | "error"; text: string };

/** Result of a form, read aloud by screen readers. */
export function FormMessage({ message }: { message: Message | null }) {
  if (!message) return null;
  const failed = message.kind === "error";
  return (
    <p
      role={failed ? "alert" : "status"}
      className={failed ? "text-sm text-red-800" : "text-sm text-emerald-900"}
    >
      {message.text}
    </p>
  );
}

/** Submit button that is disabled while saving, so a double click saves once. */
export function SubmitButton({
  busy,
  label,
  busyLabel,
}: {
  busy: boolean;
  label: string;
  busyLabel: string;
}) {
  return (
    <button
      type="submit"
      disabled={busy}
      className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:opacity-90 disabled:opacity-50"
    >
      {busy ? busyLabel : label}
    </button>
  );
}
