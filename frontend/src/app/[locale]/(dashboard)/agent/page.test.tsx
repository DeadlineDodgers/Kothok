import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import enMessages from "../../../../../messages/en.json";
import AgentSettingsPage from "./page";

const { getMock, postMock } = vi.hoisted(() => ({
  getMock: vi.fn(),
  postMock: vi.fn(),
}));

vi.mock("@/api/client", () => ({
  apiClient: {
    GET: getMock,
    POST: postMock,
  },
}));

vi.mock("next-intl", async () => {
  const actual = await vi.importActual<typeof import("next-intl")>("next-intl");
  return {
    ...actual,
    useLocale: () => "en",
  };
});

function renderPage() {
  return render(
    <NextIntlClientProvider locale="en" messages={enMessages}>
      <AgentSettingsPage />
    </NextIntlClientProvider>,
  );
}

describe("AgentSettingsPage (F5-4)", () => {
  afterEach(() => {
    cleanup();
  });

  beforeEach(() => {
    getMock.mockReset();
    postMock.mockReset();
    getMock.mockResolvedValue({ data: { items: [] } });
  });

  it("saves a new agent version via apiClient.POST", async () => {
    postMock.mockResolvedValue({ data: { id: "v1" }, error: undefined });
    renderPage();

    fireEvent.change(screen.getByLabelText("Agent Name"), {
      target: { value: "Shop Bot" },
    });
    fireEvent.change(screen.getByLabelText("Greeting"), {
      target: { value: "Hello! I am an AI virtual assistant." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save New Version" }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        "New agent version saved as draft.",
      );
    });
    expect(postMock).toHaveBeenCalledWith("/api/v1/agents/versions", {
      body: {
        name: "Shop Bot",
        tone: "friendly",
        voice: "bn-BD-default",
        greeting: "Hello! I am an AI virtual assistant.",
        languages: ["bn", "en"],
      },
    });
  });

  it("shows disclosure error when API returns ai_disclosure_missing", async () => {
    postMock.mockResolvedValue({
      data: undefined,
      error: { details: { errors: [{ type: "ai_disclosure_missing" }] } },
    });
    renderPage();

    fireEvent.change(screen.getByLabelText("Agent Name"), {
      target: { value: "Shop Bot" },
    });
    fireEvent.change(screen.getByLabelText("Greeting"), {
      target: { value: "Hi, I am Rahim." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save New Version" }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        enMessages.agentSettings.disclosureMissing,
      );
    });
  });

  it("requires at least one language before submitting", async () => {
    renderPage();

    fireEvent.change(screen.getByLabelText("Agent Name"), {
      target: { value: "Shop Bot" },
    });
    fireEvent.change(screen.getByLabelText("Greeting"), {
      target: { value: "Hello! I am an AI virtual assistant." },
    });
    fireEvent.click(screen.getByLabelText("Bangla"));
    fireEvent.click(screen.getByLabelText("English"));
    fireEvent.click(screen.getByRole("button", { name: "Save New Version" }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        "Select at least one language.",
      );
    });
    expect(postMock).not.toHaveBeenCalled();
  });
});
