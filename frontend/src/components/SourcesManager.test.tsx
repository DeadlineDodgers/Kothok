import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import enMessages from "../../messages/en.json";
import { SourcesManager } from "./SourcesManager";

const { getMock, postMock, deleteMock } = vi.hoisted(() => ({
  getMock: vi.fn(),
  postMock: vi.fn(),
  deleteMock: vi.fn(),
}));

vi.mock("@/api/client", () => ({
  apiClient: { GET: getMock, POST: postMock, DELETE: deleteMock },
}));

vi.mock("@/i18n/routing", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));

const t = enMessages.sources;

function source(overrides: object = {}) {
  return {
    id: "s1",
    kind: "manual",
    title: "Delivery charge",
    status: "done",
    error_reason: null,
    created_at: "2026-12-22T00:00:00Z",
    ...overrides,
  };
}

let me: object | undefined;
let sources: object[] | undefined;
let terms: object[];
let listDelayMs: number;

function renderPage() {
  return render(
    <NextIntlClientProvider locale="en" messages={enMessages}>
      <SourcesManager />
    </NextIntlClientProvider>,
  );
}

async function writeNote() {
  fireEvent.change(await screen.findByLabelText(t.note.titleLabel), {
    target: { value: "Delivery charge" },
  });
  fireEvent.change(screen.getByLabelText(t.note.contentLabel), {
    target: { value: "60 taka" },
  });
  fireEvent.click(screen.getByRole("button", { name: t.note.submit }));
}

async function uploadFile(file: File) {
  const input = await screen.findByLabelText(t.upload.label);
  fireEvent.change(input, { target: { files: [file] } });
  fireEvent.submit(input.closest("form") as HTMLFormElement);
}

describe("SourcesManager (F2-6)", () => {
  beforeEach(() => {
    me = { workspace_id: "w1", role: "owner" };
    sources = [];
    terms = [];
    listDelayMs = 0;
    postMock.mockReset();
    deleteMock.mockReset();
    getMock.mockReset();
    getMock.mockImplementation((path: string) => {
      if (path === "/api/v1/auth/me") return Promise.resolve({ data: me });
      if (path === "/api/v1/vocabulary") {
        return Promise.resolve({ data: { items: terms } });
      }
      const answer = { data: sources && { items: sources } };
      if (!listDelayMs) return Promise.resolve(answer);
      return new Promise((resolve) =>
        setTimeout(() => resolve(answer), listDelayMs),
      );
    });
  });

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("saves a note and shows its status change without a reload", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    postMock.mockResolvedValue({ data: source({ status: "pending" }) });
    renderPage();
    await writeNote();

    expect(await screen.findByText(t.statuses.pending)).toBeInTheDocument();
    expect(postMock).toHaveBeenCalledWith("/api/v1/sources/manual", {
      body: { title: "Delivery charge", content: "60 taka" },
    });
    expect(screen.getByLabelText(t.note.contentLabel)).toHaveValue("");

    sources = [source()];
    await act(() => vi.advanceTimersByTimeAsync(3000));
    expect(screen.getByText(t.statuses.done)).toBeInTheDocument();

    // Nothing is waiting now, so the page stops asking.
    const calls = getMock.mock.calls.length;
    await act(() => vi.advanceTimersByTimeAsync(9000));
    expect(getMock).toHaveBeenCalledTimes(calls);
  });

  it("shows the new status even when every answer takes longer than 3 seconds", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    sources = [source({ status: "pending" })];
    renderPage();
    expect(await screen.findByText(t.statuses.pending)).toBeInTheDocument();

    sources = [source()];
    listDelayMs = 5000;
    await act(() => vi.advanceTimersByTimeAsync(9000));
    expect(screen.getByText(t.statuses.done)).toBeInTheDocument();
  });

  it("shows a new note once when a status check finds it first", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const older = source({ id: "s0", title: "Old", status: "pending" });
    sources = [older];
    let answer: (value: object) => void = () => undefined;
    postMock.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    renderPage();
    await writeNote();

    sources = [source(), older];
    await act(() => vi.advanceTimersByTimeAsync(3000));
    expect(screen.getByText("Delivery charge")).toBeInTheDocument();
    await act(async () => answer({ data: source({ status: "pending" }) }));

    expect(screen.getByText(t.note.added)).toBeInTheDocument();
    expect(screen.getAllByText("Delivery charge")).toHaveLength(1);
    expect(screen.getByText(t.statuses.done)).toBeInTheDocument();
  });

  it("keeps the note text when saving failed", async () => {
    postMock.mockResolvedValue({
      data: source({ status: "failed", error_reason: "Could not start" }),
    });
    renderPage();
    await writeNote();

    expect(await screen.findByRole("alert")).toHaveTextContent(t.note.failed);
    expect(screen.getByLabelText(t.note.contentLabel)).toHaveValue("60 taka");
    expect(screen.getByText("Could not start")).toBeInTheDocument();
  });

  it("uploads a file with its real Bangla name", async () => {
    postMock.mockResolvedValue({
      data: source({ kind: "file", title: "মূল্য.txt", status: "pending" }),
    });
    renderPage();
    await uploadFile(new File(["60 taka"], "মূল্য.txt"));

    expect(await screen.findByText("মূল্য.txt")).toBeInTheDocument();
    const form: FormData = postMock.mock.calls[0]?.[1].bodySerializer();
    expect(form.get("title")).toBe("মূল্য.txt".normalize("NFC"));
    expect(form.get("file")).toBeInstanceOf(File);
  });

  it("explains why a file was refused", async () => {
    postMock.mockResolvedValue({ response: { status: 400 } });
    renderPage();
    await uploadFile(new File(["x"], "photo.pdf"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      t.upload.invalid,
    );

    const big = new File(["x"], "big.pdf");
    Object.defineProperty(big, "size", { value: 20 * 1024 * 1024 + 1 });
    await uploadFile(big);
    expect(await screen.findByText(t.upload.tooLarge)).toBeInTheDocument();
    expect(postMock).toHaveBeenCalledTimes(1);
  });

  it("deletes a source only after the user confirms", async () => {
    sources = [source()];
    deleteMock.mockResolvedValue({ response: { ok: true, status: 204 } });
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    renderPage();
    const button = await screen.findByRole("button", {
      name: "Delete Delivery charge",
    });

    fireEvent.click(button);
    expect(deleteMock).not.toHaveBeenCalled();

    confirm.mockReturnValue(true);
    fireEvent.click(button);
    expect(await screen.findByText(t.list.empty)).toBeInTheDocument();
  });

  it("adds a word with its spellings, and explains a repeated word", async () => {
    postMock.mockResolvedValue({
      data: { id: "v1", term: "bKash", variants: ["বিকাশ"] },
    });
    renderPage();
    const word = await screen.findByLabelText(t.vocabulary.termLabel);
    fireEvent.change(word, { target: { value: "bKash" } });
    fireEvent.change(screen.getByLabelText(t.vocabulary.variantsLabel), {
      target: { value: "বিকাশ, , b-kash " },
    });
    fireEvent.submit(word.closest("form") as HTMLFormElement);

    expect(await screen.findByText("bKash")).toBeInTheDocument();
    expect(postMock).toHaveBeenCalledWith("/api/v1/vocabulary", {
      body: {
        term: "bKash",
        variants: ["বিকাশ", "b-kash"],
        pronunciation: null,
      },
    });

    postMock.mockResolvedValue({ response: { status: 409 } });
    fireEvent.change(word, { target: { value: "BKASH" } });
    fireEvent.submit(word.closest("form") as HTMLFormElement);
    expect(await screen.findByText(t.vocabulary.exists)).toBeInTheDocument();
  });

  it("lets a reviewer look but not change anything", async () => {
    me = { workspace_id: "w1", role: "reviewer" };
    sources = [source()];
    renderPage();

    expect(await screen.findByText("Delivery charge")).toBeInTheDocument();
    expect(screen.getByText(t.readOnlyNotice)).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("asks a signed-out user to sign in, and shows a failed load", async () => {
    me = undefined;
    renderPage();
    expect(await screen.findByText(t.unauthenticated)).toBeInTheDocument();
    cleanup();

    me = { workspace_id: "w1", role: "owner" };
    sources = undefined;
    renderPage();
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent(t.loadFailed),
    );
  });
});
