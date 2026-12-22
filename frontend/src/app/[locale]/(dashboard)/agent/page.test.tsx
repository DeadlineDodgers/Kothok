import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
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

const PACK = {
  default_tone: "friendly",
  default_greeting_en: "Hello! I am a virtual assistant.",
  default_greeting_bn: "আমি একটি ভার্চুয়াল অ্যাসিস্ট্যান্ট।",
};

/** Answer like the API: the user, the saved versions, or the vertical pack. */
function mockApi(items: object[], pack: object = PACK, role = "owner") {
  const answers: Record<string, object> = {
    "/api/v1/auth/me": { role },
    "/api/v1/agents/versions": { items },
    "/api/v1/agents/vertical-pack": pack,
  };
  getMock.mockImplementation((path: string) =>
    Promise.resolve({ data: answers[path] }),
  );
}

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
    mockApi([]);
  });

  it("saves a new agent version via apiClient.POST", async () => {
    postMock.mockResolvedValue({ data: { id: "v1" }, error: undefined });
    renderPage();

    fireEvent.change(await screen.findByLabelText("Agent Name"), {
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

    fireEvent.change(await screen.findByLabelText("Agent Name"), {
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

    fireEvent.change(await screen.findByLabelText("Agent Name"), {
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

  it("loads the latest saved version into the form", async () => {
    mockApi([
      {
        name: "Saved Bot",
        tone: "formal",
        voice: "bn-BD-default",
        greeting: "Hello, I am a virtual assistant.",
        languages: ["mixed"],
      },
      { name: "Older Bot" },
    ]);
    renderPage();

    expect(await screen.findByLabelText("Agent Name")).toHaveValue("Saved Bot");
    expect(screen.getByLabelText("Tone")).toHaveValue("formal");
    expect(screen.getByLabelText("Banglish (Mixed)")).toBeChecked();
    expect(screen.getByLabelText("Bangla")).not.toBeChecked();
  });

  it("starts from the vertical pack when nothing is saved yet", async () => {
    mockApi([], {
      ...PACK,
      default_tone: "formal",
      default_greeting_en: "Welcome! I am a virtual assistant.",
    });
    renderPage();

    expect(await screen.findByLabelText("Greeting")).toHaveValue(
      "Welcome! I am a virtual assistant.",
    );
    expect(screen.getByLabelText("Tone")).toHaveValue("formal");
  });

  it("shows an error instead of an empty form when loading fails", async () => {
    getMock.mockResolvedValue({ data: undefined, error: { code: "internal" } });
    renderPage();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      enMessages.agentSettings.loadError,
    );
    expect(screen.queryByLabelText("Agent Name")).not.toBeInTheDocument();
  });

  it("shows an error when the vertical pack cannot be loaded", async () => {
    getMock.mockImplementation((path: string) =>
      Promise.resolve({
        data: {
          "/api/v1/auth/me": { role: "owner" },
          "/api/v1/agents/versions": { items: [] },
        }[path],
      }),
    );
    renderPage();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      enMessages.agentSettings.loadError,
    );
    expect(screen.queryByLabelText("Agent Name")).not.toBeInTheDocument();
  });

  it.each(["staff", "reviewer"])(
    "lets a %s read the settings but not change them",
    async (role) => {
      mockApi([], PACK, role);
      renderPage();

      expect(await screen.findByLabelText("Greeting")).toBeDisabled();
      expect(screen.getByLabelText("Agent Name")).toBeDisabled();
      expect(screen.getByLabelText("Bangla")).toBeDisabled();
      expect(
        screen.getByText(enMessages.agentSettings.ownerOnlyNotice),
      ).toBeInTheDocument();
      expect(
        screen.queryByRole("button", { name: "Save New Version" }),
      ).not.toBeInTheDocument();
    },
  );

  it("disables the button while saving, so a double click saves once", async () => {
    postMock.mockReturnValue(new Promise(() => {}));
    renderPage();
    fireEvent.change(await screen.findByLabelText("Agent Name"), {
      target: { value: "Shop Bot" },
    });
    fireEvent.change(screen.getByLabelText("Greeting"), {
      target: { value: "Hello! I am an AI virtual assistant." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save New Version" }));

    const button = await screen.findByRole("button", { name: "Saving…" });
    expect(button).toBeDisabled();
    fireEvent.click(button);
    expect(postMock).toHaveBeenCalledTimes(1);
  });
});
