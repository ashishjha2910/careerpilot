import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, buildUrl, errorMessage, readCookie } from "./api";

function mockFetch(status: number, body: unknown, headers: Record<string, string> = {}) {
  const fn = vi.fn().mockImplementation(async () =>
    new Response(body === undefined ? null : JSON.stringify(body), { status, headers })
  );
  vi.stubGlobal("fetch", fn);
  return fn;
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.cookie = "jobpilot_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
});

describe("api client", () => {
  it("builds versioned URLs and skips empty query values", () => {
    expect(buildUrl("/search", { q: "dev ops", limit: 5, empty: "", none: undefined })).toBe("/api/v1/search?q=dev+ops&limit=5");
  });

  it("reads cookies by exact name", () => {
    expect(readCookie("a", "ab=1; a=two%20words; c=3")).toBe("two words");
    expect(readCookie("missing", "a=1")).toBeNull();
  });

  it("sends the CSRF header on unsafe methods only", async () => {
    document.cookie = "jobpilot_csrf=tok123; path=/";
    const fetchMock = mockFetch(200, { ok: true });
    await api("/profile", { method: "PUT", body: { full_name: "X" } });
    expect(fetchMock.mock.calls[0][1].headers["X-CSRF-Token"]).toBe("tok123");
    expect(fetchMock.mock.calls[0][1].credentials).toBe("same-origin");

    await api("/profile");
    expect(fetchMock.mock.calls[1][1].headers["X-CSRF-Token"]).toBeUndefined();
  });

  it("returns undefined for 204", async () => {
    mockFetch(204, undefined);
    await expect(api("/auth/logout", { method: "POST" })).resolves.toBeUndefined();
  });

  it("maps the backend error envelope to ApiError", async () => {
    mockFetch(422, { error: { code: "validation_error", message: "Some fields are invalid.", details: [{ field: "email", message: "bad" }] }, request_id: "abc" });
    const err = (await api("/auth/login", { method: "POST", body: {} }).catch((e: unknown) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(422);
    expect(err.code).toBe("validation_error");
    expect(err.requestId).toBe("abc");
    expect(errorMessage(err)).toBe("email: bad");
  });

  it("reports network failures clearly", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const err = (await api("/health").catch((e: unknown) => e)) as ApiError;
    expect(err.code).toBe("network_error");
    expect(err.status).toBe(0);
  });

  it("handles non-JSON server errors", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>Bad gateway</html>", { status: 502 })));
    const err = (await api("/health").catch((e: unknown) => e)) as ApiError;
    expect(err.status).toBe(502);
    expect(err.message).toMatch(/server ran into a problem/i);
  });
});
