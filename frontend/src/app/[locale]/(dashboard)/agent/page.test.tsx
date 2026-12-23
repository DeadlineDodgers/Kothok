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
    postMock.mockResolvedValue({
      data: {
        id: "v1",
        version_number: 1,
        name: "Shop Bot",
        status: "draft",
        created_at: "2026-12-23T05:00:00Z",
      },
      error: undefined,
    });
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
        id: "ver-2",
        version_number: 2,
        name: "Saved Bot",
        tone: "formal",
        voice: "bn-BD-default",
        greeting: "Hello, I am a virtual assistant.",
        languages: ["mixed"],
        status: "draft",
        created_at: "2026-12-22T05:00:00Z",
      },
      {
        id: "ver-1",
        version_number: 1,
        name: "Older Bot",
        tone: "friendly",
        voice: "bn-BD-default",
        greeting: "Hello, I am a virtual assistant.",
        languages: ["bn"],
        status: "retired",
        created_at: "2026-12-21T05:00:00Z",
      },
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

  it("shows version history and lets an owner publish ready and restore retired versions", async () => {
    const initialVersions = [
      {
        id: "ver-3",
        version_number: 3,
        name: "Ready Bot",
        tone: "friendly",
        voice: "bn-BD-default",
        greeting: "Hello! I am an AI virtual assistant.",
        languages: ["bn", "en"],
        status: "ready",
        created_at: "2026-12-23T05:00:00Z",
      },
      {
        id: "ver-2",
        version_number: 2,
        name: "Live Bot",
        tone: "formal",
        voice: "bn-BD-default",
        greeting: "Hello! I am an AI virtual assistant.",
        languages: ["en"],
        status: "live",
        created_at: "2026-12-22T05:00:00Z",
      },
      {
        id: "ver-1",
        version_number: 1,
        name: "Old Bot",
        tone: "concise",
        voice: "bn-BD-default",
        greeting: "Hello! I am an AI virtual assistant.",
        languages: ["bn"],
        status: "retired",
        created_at: "2026-12-21T05:00:00Z",
      },
    ];
    const afterPublish = [
      { ...initialVersions[0], status: "live" },
      { ...initialVersions[1], status: "retired" },
      initialVersions[2],
    ];
    const afterRestore = [
      { ...initialVersions[0], status: "retired" },
      { ...initialVersions[1], status: "retired" },
      { ...initialVersions[2], status: "live" },
    ];
    let versionCalls = 0;
    getMock.mockImplementation((path: string) => {
      if (path === "/api/v1/auth/me") {
        return Promise.resolve({ data: { role: "owner" } });
      }
      if (path === "/api/v1/agents/versions") {
        const list =
          versionCalls === 0
            ? initialVersions
            : versionCalls === 1
              ? afterPublish
              : afterRestore;
        versionCalls += 1;
        return Promise.resolve({ data: { items: list } });
      }
      return Promise.resolve({ data: PACK });
    });
    postMock.mockResolvedValue({ data: { id: "ver-3", status: "live" }, error: undefined });
    renderPage();

    expect(await screen.findByText("v3")).toBeInTheDocument();
    expect(screen.getByText("v2")).toBeInTheDocument();
    expect(screen.getByText("v1")).toBeInTheDocument();
    expect(screen.getByText("Ready")).toBeInTheDocument();
    expect(screen.getByText("Live")).toBeInTheDocument();
    expect(screen.getByText("Retired")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Publish" }));
    await waitFor(() => {
      expect(postMock).toHaveBeenCalledWith(
        "/api/v1/agents/versions/{version_id}/publish",
        { params: { path: { version_id: "ver-3" } } },
      );
    });
    expect(await screen.findByRole("status")).toHaveTextContent(
      enMessages.agentSettings.history.published,
    );
    expect(screen.getByText("Live")).toBeInTheDocument();
    expect(screen.getAllByText("Retired")).toHaveLength(2);
    expect(screen.queryByRole("button", { name: "Publish" })).not.toBeInTheDocument();

    const [firstRestore] = screen.getAllByRole("button", { name: "Restore" });
    if (!firstRestore) throw new Error("Expected Restore button");
    fireEvent.click(firstRestore);
    await waitFor(() => {
      expect(postMock).toHaveBeenCalledWith(
        "/api/v1/agents/versions/{version_id}/restore",
        { params: { path: { version_id: "ver-2" } } },
      );
    });
    expect(await screen.findByRole("status")).toHaveTextContent(
      enMessages.agentSettings.history.restored,
    );
  });

  it("keeps success message when publish succeeds but refreshing the list fails", async () => {
    let versionCalls = 0;
    getMock.mockImplementation((path: string) => {
      if (path === "/api/v1/auth/me") {
        return Promise.resolve({ data: { role: "owner" } });
      }
      if (path === "/api/v1/agents/versions") {
        versionCalls += 1;
        if (versionCalls === 1) {
          return Promise.resolve({
            data: {
              items: [
                {
                  id: "ver-1",
                  version_number: 1,
                  name: "Ready Bot",
                  tone: "friendly",
                  voice: "bn-BD-default",
                  greeting: "Hello! I am an AI virtual assistant.",
                  languages: ["bn"],
                  status: "ready",
                  created_at: "2026-12-23T05:00:00Z",
                },
              ],
            },
          });
        }
        return Promise.reject(new Error("network timeout"));
      }
      return Promise.resolve({ data: PACK });
    });
    postMock.mockResolvedValue({ data: { id: "ver-1", status: "live" }, error: undefined });
    renderPage();

    fireEvent.click(await screen.findByRole("button", { name: "Publish" }));
    expect(await screen.findByRole("status")).toHaveTextContent(
      enMessages.agentSettings.history.publishedRefreshFailed,
    );
  });

  it("hides publish and restore buttons for non-owners", async () => {
    mockApi(
      [
        {
          id: "ver-2",
          version_number: 2,
          name: "Ready Bot",
          tone: "friendly",
          voice: "bn-BD-default",
          greeting: "Hello! I am an AI virtual assistant.",
          languages: ["bn"],
          status: "ready",
          created_at: "2026-12-23T05:00:00Z",
        },
        {
          id: "ver-1",
          version_number: 1,
          name: "Old Bot",
          tone: "friendly",
          voice: "bn-BD-default",
          greeting: "Hello! I am an AI virtual assistant.",
          languages: ["bn"],
          status: "retired",
          created_at: "2026-12-22T05:00:00Z",
        },
      ],
      PACK,
      "staff",
    );
    renderPage();

    expect(await screen.findByText("v2")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Publish" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Restore" }),
    ).not.toBeInTheDocument();
  });

  it.each([
    [
      "reviewer_approval_required",
      enMessages.agentSettings.history.errors.reviewerApprovalRequired,
    ],
    [
      "version_not_ready",
      enMessages.agentSettings.history.errors.versionNotReady,
    ],
    [
      "live_version_changed",
      enMessages.agentSettings.history.errors.liveVersionChanged,
    ],
  ])("shows a clear message when publish returns 409 %s", async (code, expected) => {
    mockApi([
      {
        id: "ver-1",
        version_number: 1,
        name: "Bank Bot",
        tone: "formal",
        voice: "bn-BD-default",
        greeting: "Hello! I am an AI virtual assistant.",
        languages: ["bn"],
        status: "ready",
        created_at: "2026-12-23T05:00:00Z",
      },
    ]);
    postMock.mockResolvedValue({ data: undefined, error: { code } });
    renderPage();

    fireEvent.click(await screen.findByRole("button", { name: "Publish" }));
    expect(await screen.findByRole("status")).toHaveTextContent(expected);
  });
});
