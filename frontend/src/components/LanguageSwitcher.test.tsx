import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";
import enMessages from "../../messages/en.json";
import { LanguageSwitcher } from "./LanguageSwitcher";

const replaceMock = vi.fn();

vi.mock("@/i18n/routing", () => ({
  useLocale: () => "en",
  usePathname: () => "/dashboard",
  useRouter: () => ({ replace: replaceMock }),
}));

vi.mock("next-intl", async () => {
  const actual = await vi.importActual<typeof import("next-intl")>("next-intl");
  return {
    ...actual,
    useLocale: () => "en",
  };
});

describe("LanguageSwitcher (UI-02)", () => {
  beforeEach(() => {
    replaceMock.mockClear();
  });

  it("shows active locale and switches route locale on click", () => {
    render(
      <NextIntlClientProvider locale="en" messages={enMessages}>
        <LanguageSwitcher />
      </NextIntlClientProvider>,
    );

    const englishBtn = screen.getByRole("button", { name: "English" });
    const banglaBtn = screen.getByRole("button", { name: "বাংলা" });

    expect(englishBtn).toHaveAttribute("aria-pressed", "true");
    expect(banglaBtn).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(englishBtn);
    expect(replaceMock).not.toHaveBeenCalled();

    fireEvent.click(banglaBtn);
    expect(replaceMock).toHaveBeenCalledWith("/dashboard", { locale: "bn" });
  });
});
