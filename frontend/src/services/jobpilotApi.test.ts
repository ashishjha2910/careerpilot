import { afterEach, describe, expect, it, vi } from "vitest";
import { jobpilotApi } from "./jobpilotApi";

const base = { messages_scanned: 0, jobs_found: 0, jobs_created: 0, duplicates_skipped: 0, error_message: null, started_at: "2026-12-20T10:00:00Z", finished_at: null };
const json = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));

afterEach(() => vi.unstubAllGlobals());

describe("gmailSync (background sync)", () => {
  it("starts the sync, polls until it finishes and returns the final result", async () => {
    const polls = [
      { ...base, id: "s1", status: "running", messages_scanned: 3 },
      { ...base, id: "s1", status: "success", messages_scanned: 8, jobs_created: 5, finished_at: "2026-12-20T10:00:09Z" },
    ];
    const fetchMock = vi.fn((input: RequestInfo | URL, init: RequestInit = {}) => {
      const path = new URL(String(input), "http://localhost").pathname;
      if (init.method === "POST" && path === "/api/v1/integrations/gmail/sync") return json({ ...base, id: "s1", status: "running" }, 202);
      if (path === "/api/v1/integrations/gmail/syncs/s1") return json(polls.shift());
      return json({ error: { code: "not_found", message: "nope" } }, 404);
    });
    vi.stubGlobal("fetch", fetchMock);
    const result = await jobpilotApi.gmailSync(7, 1);
    expect(result.status).toBe("success");
    expect(result.jobs_created).toBe(5);
    expect(fetchMock).toHaveBeenCalledTimes(3); // 1 start + 2 polls
  });

  it("returns straight away when the sync is already finished", async () => {
    const fetchMock = vi.fn(() => json({ ...base, id: "s2", status: "failed", error_message: "Gmail access expired." }, 202));
    vi.stubGlobal("fetch", fetchMock);
    const result = await jobpilotApi.gmailSync(7, 1);
    expect(result.status).toBe("failed");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
