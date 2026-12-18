import { afterEach, describe, expect, it, vi } from "vitest";
import { apiClient, readCookie } from "./client";

describe("generated API client (CI-02)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    document.cookie = "kothok_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
  });

  it("exposes typed HTTP methods", () => {
    expect(typeof apiClient.GET).toBe("function");
    expect(typeof apiClient.POST).toBe("function");
  });

  it("reads kothok_csrf cookie and attaches X-CSRF-Token on POST", async () => {
    document.cookie = "kothok_csrf=test-csrf-token";
    expect(readCookie("kothok_csrf")).toBe("test-csrf-token");

    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );

    await apiClient.POST("/api/v1/auth/logout");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const requestArg = fetchSpy.mock.calls[0]?.[0] as Request;
    expect(requestArg.headers.get("X-CSRF-Token")).toBe("test-csrf-token");
    expect(requestArg.credentials).toBe("include");
  });
});
