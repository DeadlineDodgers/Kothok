import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import bnMessages from "../../messages/bn.json";
import { WorkspaceCreateForm } from "./WorkspaceCreateForm";

const pushMock = vi.fn();
const refreshMock = vi.fn();

vi.mock("@/i18n/routing", () => ({
  useRouter: () => ({ push: pushMock, refresh: refreshMock }),
}));

const postMock = vi.fn();

vi.mock("@/api/client", () => ({
  apiClient: {
    POST: (...args: unknown[]) => postMock(...args),
  },
}));

describe("WorkspaceCreateForm (F1-4)", () => {
  afterEach(() => {
    cleanup();
  });

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders in Bangla and creates a workspace", async () => {
    postMock.mockResolvedValue({ data: { id: "ws-1" }, error: undefined });

    render(
      <NextIntlClientProvider locale="bn" messages={bnMessages}>
        <WorkspaceCreateForm />
      </NextIntlClientProvider>,
    );

    fireEvent.change(
      screen.getByLabelText(bnMessages.workspaces.nameLabel),
      { target: { value: "Dhaka Shop" } },
    );
    fireEvent.change(
      screen.getByLabelText(bnMessages.workspaces.websiteLabel),
      { target: { value: "https://dhakashop.example.com" } },
    );
    fireEvent.click(
      screen.getByRole("button", { name: bnMessages.workspaces.submit }),
    );

    await waitFor(() => {
      expect(postMock).toHaveBeenCalledWith("/api/v1/workspaces", {
        body: {
          name: "Dhaka Shop",
          website_url: "https://dhakashop.example.com",
          vertical: "ecommerce",
          languages: ["bn", "en"],
          timezone: "Asia/Dhaka",
        },
      });
      expect(pushMock).toHaveBeenCalledWith("/dashboard");
    });
  });

  it("requires at least one language before submitting", () => {
    render(
      <NextIntlClientProvider locale="bn" messages={bnMessages}>
        <WorkspaceCreateForm />
      </NextIntlClientProvider>,
    );

    fireEvent.change(
      screen.getByLabelText(bnMessages.workspaces.nameLabel),
      { target: { value: "Dhaka Shop" } },
    );
    fireEvent.change(
      screen.getByLabelText(bnMessages.workspaces.websiteLabel),
      { target: { value: "https://dhakashop.example.com" } },
    );
    fireEvent.click(screen.getByLabelText(bnMessages.workspaces.languageBn));
    fireEvent.click(screen.getByLabelText(bnMessages.workspaces.languageEn));
    fireEvent.click(
      screen.getByRole("button", { name: bnMessages.workspaces.submit }),
    );

    expect(screen.getByRole("alert")).toHaveTextContent(
      bnMessages.workspaces.languageRequired,
    );
    expect(postMock).not.toHaveBeenCalled();
  });
});
