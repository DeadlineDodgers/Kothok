import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import enMessages from "../../messages/en.json";
import { SignInCard } from "./SignInCard";

const pushMock = vi.fn();
const refreshMock = vi.fn();

vi.mock("@/i18n/routing", () => ({
  useRouter: () => ({ push: pushMock, refresh: refreshMock }),
}));

const postMock = vi.fn();
const getMock = vi.fn();

vi.mock("@/api/client", () => ({
  API_BASE_URL: "http://localhost:8000",
  apiClient: {
    POST: (...args: unknown[]) => postMock(...args),
    GET: (...args: unknown[]) => getMock(...args),
  },
}));

describe("SignInCard (F1-4)", () => {
  afterEach(() => {
    cleanup();
  });

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders Google sign-in link and submits dev login", async () => {
    postMock.mockResolvedValue({ data: { user_id: "u1" }, error: undefined });
    getMock.mockResolvedValue({ data: [{ id: "w1" }], error: undefined });

    render(
      <NextIntlClientProvider locale="en" messages={enMessages}>
        <SignInCard />
      </NextIntlClientProvider>,
    );

    const googleLink = screen.getByRole("link", {
      name: enMessages.auth.googleButton,
    });
    expect(googleLink).toHaveAttribute(
      "href",
      "http://localhost:8000/api/v1/auth/google/login",
    );

    fireEvent.click(
      screen.getByRole("button", { name: enMessages.auth.devSubmit }),
    );

    await waitFor(() => {
      expect(postMock).toHaveBeenCalledWith("/api/v1/auth/dev-login", {
        body: {
          email: "owner@demo.local",
          workspace_id: "0193a000-0000-7000-8000-000000000001",
          role: "owner",
        },
      });
      expect(pushMock).toHaveBeenCalledWith("/dashboard");
    });
  });

  it("shows account conflict error from OAuth redirect", () => {
    render(
      <NextIntlClientProvider locale="en" messages={enMessages}>
        <SignInCard initialError="account_conflict" />
      </NextIntlClientProvider>,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(
      enMessages.auth.accountConflict,
    );
  });
});
