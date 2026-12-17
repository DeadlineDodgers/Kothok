import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import enMessages from "../../messages/en.json";
import { ThinSliceChat } from "./ThinSliceChat";

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  sent: string[] = [];

  constructor(url: string) {
    void url;
    MockWebSocket.instances.push(this);
  }

  send(data: string) {
    this.sent.push(data);
  }

  close() {
    this.onclose?.();
  }
}

describe("ThinSliceChat", () => {
  beforeEach(() => {
    MockWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockWebSocket);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("sends a question over WebSocket and renders streamed tokens", () => {
    render(
      <NextIntlClientProvider locale="en" messages={enMessages}>
        <ThinSliceChat />
      </NextIntlClientProvider>,
    );

    const ws = MockWebSocket.instances[0];
    expect(ws).toBeDefined();
    if (!ws) {
      throw new Error("Expected WebSocket instance");
    }

    act(() => {
      ws.onopen?.();
    });
    expect(screen.getByTestId("ws-status")).toHaveTextContent("Connected");

    const input = screen.getByPlaceholderText(
      enMessages.dashboard.thinSlice.placeholder,
    );
    fireEvent.change(input, { target: { value: "Hello?" } });
    fireEvent.submit(input.closest("form")!);

    expect(ws.sent).toEqual([JSON.stringify({ question: "Hello?" })]);

    act(() => {
      ws.onmessage?.({ data: JSON.stringify({ type: "token", text: "Hi " }) });
      ws.onmessage?.({ data: JSON.stringify({ type: "token", text: "there!" }) });
      ws.onmessage?.({ data: JSON.stringify({ type: "done", sources: ["stub"] }) });
    });

    expect(screen.getByText("Hi there!")).toBeInTheDocument();
  });
});
