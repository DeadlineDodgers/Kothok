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
import { ChatPanel, DEMO_SHOP_ID } from "./ChatPanel";

const getMock = vi.fn();
const postMock = vi.fn();
vi.mock("@/api/client", () => ({
  apiClient: {
    GET: (...args: unknown[]) => getMock(...args),
    POST: (...args: unknown[]) => postMock(...args),
  },
}));

class FakeSocket {
  static last: FakeSocket | null = null;
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  constructor(public url: string) {
    FakeSocket.last = this;
  }
  send(data: string) {
    this.sent.push(data);
  }
  close() {}
  serverSends(message: object) {
    act(() => this.onmessage?.({ data: JSON.stringify(message) }));
  }
}

function renderPanel() {
  render(
    <NextIntlClientProvider locale="en" messages={enMessages}>
      <ChatPanel />
    </NextIntlClientProvider>,
  );
}

async function connectedSocket() {
  renderPanel();
  await waitFor(() => expect(FakeSocket.last).not.toBeNull());
  const socket = FakeSocket.last!;
  act(() => socket.onopen?.());
  return socket;
}

function ask(text: string) {
  fireEvent.change(screen.getByLabelText("Type a question"), {
    target: { value: text },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
}

describe("ChatPanel (F0-10)", () => {
  beforeEach(() => {
    FakeSocket.last = null;
    getMock.mockReset().mockResolvedValue({ data: { items: [] }, error: undefined });
    postMock.mockReset().mockResolvedValue({ data: {}, error: undefined });
    vi.stubGlobal("WebSocket", FakeSocket);
  });
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("signs in to the demo shop, then streams the reply word by word", async () => {
    const socket = await connectedSocket();
    expect(postMock).toHaveBeenCalledWith("/api/v1/auth/dev-login", {
      body: {
        email: "owner@demo.local",
        workspace_id: DEMO_SHOP_ID,
        role: "owner",
      },
      credentials: "include",
    });
    expect(socket.url).toBe("ws://localhost:8000/api/v1/ws/chat");
    expect(screen.getByRole("status")).toHaveTextContent(
      "Connected to the demo shop",
    );

    ask("hello");
    expect(JSON.parse(socket.sent[0] ?? "")).toEqual({
      type: "question",
      text: "hello",
    });
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();

    socket.serverSends({ type: "delta", text: "Hi" });
    expect(screen.getByText("Hi")).toBeInTheDocument();
    socket.serverSends({ type: "delta", text: " there" });
    socket.serverSends({ type: "done", sources: ["stub"] });

    expect(screen.getByText("Hi there")).toBeInTheDocument();
    expect(screen.getByText("Sources:")).toBeInTheDocument();
    expect(screen.getByText("stub")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send" })).toBeEnabled();
  });

  it("renders deduplicated source links, handles empty sources, and clears chat", async () => {
    const socket = await connectedSocket();
    ask("delivery charge?");
    socket.serverSends({ type: "delta", text: "60 BDT inside Dhaka." });
    socket.serverSends({
      type: "done",
      sources: [
        "https://shop.example.com/shipping",
        "https://shop.example.com/shipping",
        "src-faq-1",
      ],
    });

    const link = screen.getByRole("link", {
      name: "https://shop.example.com/shipping",
    });
    expect(link).toHaveAttribute("href", "https://shop.example.com/shipping");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(link).toHaveClass("break-all");
    expect(screen.getAllByText("https://shop.example.com/shipping")).toHaveLength(1);
    expect(screen.getByText("src-faq-1")).toBeInTheDocument();

    ask("unknown question?");
    socket.serverSends({ type: "delta", text: "I am not sure." });
    socket.serverSends({ type: "done", sources: [] });
    expect(screen.getByText("No matching sources")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Clear chat" }));
    expect(screen.getByText("No messages yet.")).toBeInTheDocument();
  });

  it("maps source UUIDs to titles and shows Unknown source for missing IDs", async () => {
    const urlSourceId = "01a29c6f-5343-714d-aa7d-46a608234da9";
    const fileSourceId = "01a29c6f-5343-714d-aa7d-46a608234db0";
    const deletedSourceId = "01a29c6f-5343-714d-aa7d-46a608234dc1";
    getMock.mockResolvedValue({
      data: {
        items: [
          {
            id: urlSourceId,
            title: "Delivery Policy",
            url: "https://shop.example.com/delivery",
          },
          {
            id: fileSourceId,
            title: "Return FAQ.pdf",
            url: null,
          },
        ],
      },
      error: undefined,
    });

    const socket = await connectedSocket();
    await waitFor(() =>
      expect(getMock).toHaveBeenCalledWith("/api/v1/sources", {
        credentials: "include",
      }),
    );

    ask("delivery and return policy?");
    socket.serverSends({ type: "delta", text: "60 BDT, 7-day return." });
    socket.serverSends({
      type: "done",
      sources: [urlSourceId, fileSourceId, deletedSourceId],
    });

    const link = screen.getByRole("link", { name: "Delivery Policy" });
    expect(link).toHaveAttribute("href", "https://shop.example.com/delivery");
    expect(link).toHaveClass("break-all");
    expect(screen.getByText("Return FAQ.pdf")).toBeInTheDocument();
    expect(screen.getByText("Unknown source")).toBeInTheDocument();
    expect(screen.queryByText(urlSourceId)).not.toBeInTheDocument();
    expect(screen.queryByText(deletedSourceId)).not.toBeInTheDocument();
  });

  it("keeps the words already shown and adds an error note when the answer fails", async () => {
    const socket = await connectedSocket();
    ask("hello");
    socket.serverSends({ type: "delta", text: "Hi" });
    socket.serverSends({
      type: "error",
      code: "answer_failed",
      message: "Answer failed",
    });

    expect(screen.getByText("Hi")).toBeInTheDocument();
    expect(
      screen.getByText("Something went wrong. Please try again."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send" })).toBeEnabled();
  });

  it("shows a sign-in error and opens no socket when dev login fails", async () => {
    postMock.mockResolvedValue({
      data: undefined,
      error: { code: "forbidden" },
    });
    renderPanel();

    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Could not sign in"),
    );
    expect(FakeSocket.last).toBeNull();
  });
});
