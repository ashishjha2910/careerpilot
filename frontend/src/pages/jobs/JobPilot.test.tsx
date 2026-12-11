import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TooltipProvider } from "@/components/ui/misc";
import type { Application, JobPage } from "@/services/jobpilotTypes";
import { ApprovalsPage } from "./ApprovalsPage";
import { JobsPage } from "./JobsPage";

const APP: Application = {
  id: "a1", job_id: "j1", job_title: "Backend Engineer", company_name: "Acme", location: "Bengaluru",
  application_url: "javascript:alert(1)", status: "awaiting_approval", score: 81, resume_id: "r1", resume_title: "Backend Engineer — Acme",
  approved_at: null, applied_at: null, next_follow_up_at: null, notes: null, created_at: "2026-12-01T00:00:00Z", updated_at: "2026-12-01T00:00:00Z",
  events: [],
};

const JOBS: JobPage = {
  items: [{
    id: "j1", title: "Backend Engineer", company_name: "Acme", location: "Bengaluru", is_remote: false, source: "manual", source_name: "Manual URL import",
    status: "recommended", score: 81, recommendation: "worth_reviewing", salary_text: null, has_description: true,
    discovered_at: "2026-12-01T00:00:00Z", posted_at: null, application_id: null, is_sample: false,
  }],
  total: 1, limit: 20, offset: 0,
};

const json = (status: number, body: unknown) => Promise.resolve(new Response(body === undefined ? null : JSON.stringify(body), { status }));

function mockApi(overrides: (url: URL, init: RequestInit) => Promise<Response> | undefined = () => undefined) {
  const fn = vi.fn((input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), "http://localhost");
    const o = overrides(url, init);
    if (o) return o;
    const method = init.method ?? "GET";
    if (method === "GET" && url.pathname === "/api/v1/applications/approvals") return json(200, [APP]);
    if (method === "GET" && url.pathname === "/api/v1/resumes") return json(200, [{ id: "r1", title: "Backend Engineer — Acme", version: 1, job_id: "j1",
      job_title: "Backend Engineer", company_name: "Acme", ats_coverage: 70, has_docx: false, has_pdf: false, created_at: APP.created_at, updated_at: APP.updated_at }]);
    if (method === "GET" && url.pathname === "/api/v1/jobs") return json(200, JOBS);
    if (method === "GET" && url.pathname === "/api/v1/integrations/gmail") return json(200, { configured: false, connected: false, email_address: null,
      status: null, last_synced_at: null, last_error: null, history: [], ai_configured: false });
    return json(404, { error: { code: "not_found", message: "Not found" } });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function renderAt(path: string, ui: ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}><TooltipProvider><MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter></TooltipProvider></QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("ApprovalsPage", () => {
  it("keeps Approve disabled until both checklist items are ticked, and never links unsafe URLs", async () => {
    const fetchMock = mockApi((url, init) =>
      init.method === "POST" && url.pathname === "/api/v1/applications/a1/approve" ? json(200, { ...APP, approved_at: "2026-12-02T00:00:00Z" }) : undefined);
    renderAt("/approvals", <ApprovalsPage />);
    const approve = await screen.findByRole("button", { name: /approve/i });
    expect(approve).toBeDisabled();
    expect(screen.queryByRole("link", { name: /open posting/i })).toBeNull(); // javascript: URL is not rendered
    fireEvent.click(screen.getByLabelText(/everything on it is true/i));
    expect(approve).toBeDisabled();
    fireEvent.click(screen.getByLabelText(/checked the job details/i));
    expect(approve).toBeEnabled();
    fireEvent.click(approve);
    await waitFor(() => expect(fetchMock.mock.calls.some(([u, i]) => String(u).includes("/applications/a1/approve") && i?.method === "POST")).toBe(true));
    const call = fetchMock.mock.calls.find(([u]) => String(u).includes("/approve"));
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ resume_reviewed: true, details_checked: true });
  });
});

describe("JobsPage", () => {
  it("lists scored jobs and points to Gmail setup when not configured", async () => {
    mockApi();
    renderAt("/jobs", <JobsPage />);
    expect(await screen.findByRole("link", { name: "Backend Engineer" })).toHaveAttribute("href", "/jobs/j1");
    expect(screen.getByText("81%")).toBeInTheDocument();
    expect(screen.getByText("Worth reviewing", { selector: "span" })).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: /set up gmail/i })).toHaveAttribute("href", "/integrations");
  });

  it("validates the import form before calling the API", async () => {
    const fetchMock = mockApi();
    renderAt("/jobs", <JobsPage />);
    fireEvent.click(await screen.findByRole("button", { name: /import job/i }));
    fireEvent.click(screen.getByRole("button", { name: /import and score/i }));
    expect(await screen.findByText(/at least 50 characters/i)).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/jobs/import"))).toBe(false);
  });
});
