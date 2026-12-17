import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";
import bnMessages from "../../messages/bn.json";
import { DashboardShell } from "./DashboardShell";

vi.mock("@/i18n/routing", () => ({
  Link: ({
    href,
    children,
    ...props
  }: {
    href: string;
    children: React.ReactNode;
    onClick?: () => void;
    className?: string;
  }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
  usePathname: () => "/dashboard",
  useRouter: () => ({ replace: vi.fn() }),
}));

vi.mock("next-intl", async () => {
  const actual = await vi.importActual<typeof import("next-intl")>("next-intl");
  return {
    ...actual,
    useLocale: () => "bn",
  };
});

describe("DashboardShell (UI-03)", () => {
  it("renders Bangla navigation and toggles the mobile menu", () => {
    render(
      <NextIntlClientProvider locale="bn" messages={bnMessages}>
        <DashboardShell>
          <div>child-content</div>
        </DashboardShell>
      </NextIntlClientProvider>,
    );

    expect(screen.getByText("child-content")).toBeInTheDocument();
    expect(screen.getByText(bnMessages.common.nav.overview)).toBeInTheDocument();

    const menuButton = screen.getByRole("button", {
      name: bnMessages.common.openMenu,
    });
    expect(menuButton).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(menuButton);
    expect(
      screen.getByRole("button", { name: bnMessages.common.closeMenu }),
    ).toHaveAttribute("aria-expanded", "true");
  });
});
