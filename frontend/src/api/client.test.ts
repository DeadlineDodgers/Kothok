import { describe, expect, it } from "vitest";
import { apiClient } from "./client";

describe("generated API client (CI-02)", () => {
  it("exposes typed HTTP methods", () => {
    expect(typeof apiClient.GET).toBe("function");
    expect(typeof apiClient.POST).toBe("function");
  });
});
