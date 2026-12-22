import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import enMessages from "../../messages/en.json";
import { WorkspaceSwitcher } from "./WorkspaceSwitcher";

const { getMock, postMock } = vi.hoisted(() => ({
  getMock: vi.fn(),
  postMock: vi.fn(),
}));

vi.mock("@/api/client", () => ({
  apiClient: { GET: getMock, POST: postMock },
}));

vi.mock("@/i18n/routing", () => ({
  Link: ({ children }: { children: React.ReactNode }) => <a>{children}</a>,
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
}));

describe("WorkspaceSwitcher", () => {
  const reload = vi.fn();

  beforeEach(() => {
    reload.mockReset();
    postMock.mockReset();
    vi.stubGlobal("location", { reload });
    getMock.mockImplementation((path: string) =>
      Promise.resolve({
        data:
          path === "/api/v1/auth/me"
            ? { workspace_id: "shop-a" }
            : [
                { id: "shop-a", name: "Shop A" },
                { id: "bank-b", name: "Bank B" },
              ],
      }),
    );
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  async function switchToBank() {
    render(
      <NextIntlClientProvider locale="en" messages={enMessages}>
        <WorkspaceSwitcher />
      </NextIntlClientProvider>,
    );
    const select = await screen.findByRole("combobox");
    fireEvent.change(select, { target: { value: "bank-b" } });
    return select;
  }

  it("reloads the page after a switch, so old data is not kept", async () => {
    postMock.mockResolvedValue({ data: { workspace_id: "bank-b" } });
    await switchToBank();

    await waitFor(() => expect(reload).toHaveBeenCalledTimes(1));
    expect(postMock).toHaveBeenCalledWith("/api/v1/auth/switch-workspace", {
      body: { workspace_id: "bank-b" },
    });
  });

  it("stays on the old workspace when the switch fails", async () => {
    postMock.mockResolvedValue({
      data: undefined,
      error: { code: "forbidden" },
    });
    const select = await switchToBank();

    await waitFor(() => expect(select).toBeEnabled());
    expect(postMock).toHaveBeenCalledTimes(1);
    expect(select).toHaveValue("shop-a");
    expect(reload).not.toHaveBeenCalled();
  });
});
