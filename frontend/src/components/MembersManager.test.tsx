import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import enMessages from "../../messages/en.json";
import { MembersManager } from "./MembersManager";

vi.mock("@/i18n/routing", () => ({
  Link: ({
    href,
    children,
    ...props
  }: {
    href: string;
    children: React.ReactNode;
    className?: string;
  }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

vi.mock("next-intl", async () => {
  const actual = await vi.importActual<typeof import("next-intl")>("next-intl");
  return {
    ...actual,
    useLocale: () => "en",
  };
});

const getMock = vi.fn();
const postMock = vi.fn();
const patchMock = vi.fn();

vi.mock("@/api/client", () => ({
  apiClient: {
    GET: (...args: unknown[]) => getMock(...args),
    POST: (...args: unknown[]) => postMock(...args),
    PATCH: (...args: unknown[]) => patchMock(...args),
  },
}));

describe("MembersManager (F1-4)", () => {
  afterEach(() => {
    cleanup();
  });

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("lets owner invite members and shows last-owner error on demotion", async () => {
    getMock
      .mockResolvedValueOnce({
        data: {
          user_id: "u1",
          email: "owner@demo.local",
          workspace_id: "ws1",
          role: "owner",
        },
        response: { status: 200 },
      })
      .mockResolvedValueOnce({
        data: [
          {
            user_id: "u1",
            email: "owner@demo.local",
            name: "Owner User",
            role: "owner",
            joined_at: "2026-12-18T10:00:00Z",
          },
        ],
        error: undefined,
      });

    postMock.mockResolvedValue({ data: { id: "inv1" }, error: undefined });
    patchMock.mockResolvedValue({
      data: undefined,
      error: { code: "last_owner", message: "Last owner cannot be demoted" },
    });

    render(
      <NextIntlClientProvider locale="en" messages={enMessages}>
        <MembersManager />
      </NextIntlClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Owner User")).toBeInTheDocument();
    });

    fireEvent.change(
      screen.getByLabelText(enMessages.members.inviteEmailLabel),
      { target: { value: "staff@demo.local" } },
    );
    fireEvent.click(
      screen.getByRole("button", { name: enMessages.members.inviteSubmit }),
    );

    await waitFor(() => {
      expect(postMock).toHaveBeenCalledWith(
        "/api/v1/workspaces/{workspace_id}/invites",
        {
          params: { path: { workspace_id: "ws1" } },
          body: { email: "staff@demo.local", role: "staff" },
        },
      );
      expect(screen.getByRole("status")).toHaveTextContent(
        enMessages.members.inviteSuccess,
      );
    });

    fireEvent.change(screen.getByLabelText("owner@demo.local"), {
      target: { value: "staff" },
    });

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        enMessages.members.lastOwnerError,
      );
    });
  });

  it("shows read-only notice for non-owner members", async () => {
    getMock
      .mockResolvedValueOnce({
        data: {
          user_id: "u2",
          email: "staff@demo.local",
          workspace_id: "ws1",
          role: "staff",
        },
        response: { status: 200 },
      })
      .mockResolvedValueOnce({
        data: [
          {
            user_id: "u2",
            email: "staff@demo.local",
            name: "Staff User",
            role: "staff",
            joined_at: "2026-12-18T10:00:00Z",
          },
        ],
        error: undefined,
      });

    render(
      <NextIntlClientProvider locale="en" messages={enMessages}>
        <MembersManager />
      </NextIntlClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Staff User")).toBeInTheDocument();
    });
    expect(
      screen.getByText(enMessages.members.ownerOnlyNotice),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: enMessages.members.inviteSubmit }),
    ).not.toBeInTheDocument();
  });

  it("asks a user without a workspace to create one and skips the members call", async () => {
    getMock.mockResolvedValueOnce({
      data: {
        user_id: "u3",
        email: "new@demo.local",
        workspace_id: null,
        role: null,
      },
      response: { status: 200 },
    });

    render(
      <NextIntlClientProvider locale="en" messages={enMessages}>
        <MembersManager />
      </NextIntlClientProvider>,
    );

    await waitFor(() => {
      expect(
        screen.getByText(enMessages.members.noWorkspace),
      ).toBeInTheDocument();
    });
    expect(
      screen.getByRole("link", { name: enMessages.common.newWorkspace }),
    ).toHaveAttribute("href", "/workspaces/new");
    expect(getMock).toHaveBeenCalledTimes(1);
  });
});
