import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { TooltipProvider } from "@/components/ui/misc";
import type { Certification, Page, PortfolioSummary, Project } from "@/services/portfolioTypes";
import { PortfolioPage } from "./PortfolioPage";

const SUMMARY: PortfolioSummary = {
  projects: { total: 1, planning: 0, in_progress: 0, completed: 1, archived: 0, featured: 1 },
  certifications: { total: 1, valid: 1, expiring_soon: 0, expired: 0, verified: 0, unverified: 1 },
  expiring_soon_days: 90,
};

const PROJECT: Project = {
  id: "p1", name: "DNS Audit Tool", role: "Sole developer", description: "Checks DNS records across domains.", problem_statement: null, solution: null,
  category: "personal", status: "completed", technologies: ["Python", "dnspython"], skills: [{ id: "s1", name: "DNS" }], start_date: "2026-01-01",
  completion_date: "2026-03-01", repository_url: "https://github.com/me/dns-audit", demo_url: "javascript:alert(1)", documentation_url: null,
  is_featured: true, outcomes: ["Cut audit time from 2 h to 3 min"], achievements: [], created_at: "2026-03-01T00:00:00Z", updated_at: "2026-03-01T00:00:00Z",
};

const CERT: Certification = {
  id: "c1", name: "AWS Cloud Practitioner", issuer: "Amazon Web Services", credential_id: "ABC-123", issue_date: "2026-02-01", expiry_date: "2029-02-01",
  credential_url: "https://www.credly.com/badges/x", skills: [], is_verified: false, verified_at: null, verification_note: null, status: "active",
  days_until_expiry: 800, created_at: "2026-02-01T00:00:00Z", updated_at: "2026-02-01T00:00:00Z",
};

const page = <T,>(items: T[]): Page<T> => ({ items, total: items.length, limit: 12, offset: 0 });
const json = (status: number, body: unknown) => Promise.resolve(new Response(body === undefined ? null : JSON.stringify(body), { status }));

type Handler = (url: URL, init: RequestInit) => Promise<Response> | undefined;

function mockApi(extra: Handler = () => undefined, data: { projects?: Project[]; certs?: Certification[] } = {}) {
  const fn = vi.fn((input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), "http://localhost");
    const handled = extra(url, init);
    if (handled) return handled;
    const method = init.method ?? "GET";
    if (method === "GET" && url.pathname === "/api/v1/portfolio/summary") return json(200, SUMMARY);
    if (method === "GET" && url.pathname === "/api/v1/projects") return json(200, page(data.projects ?? [PROJECT]));
    if (method === "GET" && url.pathname === "/api/v1/certifications") return json(200, page(data.certs ?? [CERT]));
    return json(404, { error: { code: "not_found", message: "Not found" } });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function renderPage(path = "/projects") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <TooltipProvider>
        <MemoryRouter initialEntries={[path]}><PortfolioPage /></MemoryRouter>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

const calls = (fn: ReturnType<typeof mockApi>, method: string, path: string) =>
  fn.mock.calls.filter(([u, init]) => (init?.method ?? "GET") === method && new URL(String(u), "http://localhost").pathname === path);

beforeAll(() => {
  // jsdom has no ResizeObserver; Radix Switch measures itself with one.
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});

afterEach(() => vi.unstubAllGlobals());

describe("PortfolioPage — projects", () => {
  it("renders summary counts and project cards with status and tech tags", async () => {
    mockApi();
    renderPage();
    const card = await screen.findByLabelText("Project: DNS Audit Tool");
    expect(within(card).getByText("Completed")).toBeInTheDocument();
    expect(within(card).getByText("Python")).toBeInTheDocument();
    expect(within(card).getByText("DNS")).toBeInTheDocument();
    expect(within(card).getByRole("link", { name: /Repository/ })).toHaveAttribute("href", "https://github.com/me/dns-audit");
    // An unsafe stored link is never rendered as a clickable link.
    expect(within(card).queryByRole("link", { name: /Live demo/ })).toBeNull();
    expect(screen.getByLabelText("Portfolio summary")).toHaveTextContent("1 completed");
  });

  it("shows a loading state while projects load", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    renderPage();
    expect(screen.getByLabelText("Loading projects")).toBeInTheDocument();
  });

  it("shows an empty state with a call to action", async () => {
    mockApi(undefined, { projects: [] });
    renderPage();
    expect(await screen.findByText("No projects yet")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Add your first project/ }));
    expect(await screen.findByRole("dialog", { name: "Add a project" })).toBeInTheDocument();
  });

  it("shows an error state with retry when loading fails", async () => {
    mockApi((url) => (url.pathname === "/api/v1/projects" ? json(500, { error: { code: "internal_error", message: "Something went wrong on our side." } }) : undefined));
    renderPage();
    expect(await screen.findByText(/Something went wrong on our side/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Try again/ })).toBeInTheDocument();
  });

  it("validates the form client-side before calling the API", async () => {
    const fetchMock = mockApi();
    renderPage("/projects?new=project");
    const dialog = await screen.findByRole("dialog", { name: "Add a project" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Add project" }));
    expect(await within(dialog).findByText("Project name is required.")).toBeInTheDocument();
    fireEvent.change(within(dialog).getByLabelText(/Project name/), { target: { value: "SSL monitor" } });
    fireEvent.change(within(dialog).getByLabelText("Repository URL"), { target: { value: "javascript:alert(1)" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Add project" }));
    expect(await within(dialog).findByText("Use a full http:// or https:// link.")).toBeInTheDocument();
    expect(calls(fetchMock, "POST", "/api/v1/projects")).toHaveLength(0);
  });

  it("creates a project once even if submit is clicked twice", async () => {
    let resolve: (r: Response) => void = () => {};
    const fetchMock = mockApi((url, init) => (init.method === "POST" && url.pathname === "/api/v1/projects"
      ? new Promise<Response>((r) => { resolve = r; }) : undefined));
    renderPage("/projects?new=project");
    const dialog = await screen.findByRole("dialog", { name: "Add a project" });
    fireEvent.change(within(dialog).getByLabelText(/Project name/), { target: { value: "SSL monitor" } });
    fireEvent.change(within(dialog).getByLabelText("Repository URL"), { target: { value: "https://github.com/me/ssl" } });
    const submit = within(dialog).getByRole("button", { name: "Add project" });
    fireEvent.click(submit);
    fireEvent.click(submit);
    await waitFor(() => expect(calls(fetchMock, "POST", "/api/v1/projects")).toHaveLength(1));
    const body = JSON.parse(String(calls(fetchMock, "POST", "/api/v1/projects")[0][1]?.body));
    expect(body).toMatchObject({ name: "SSL monitor", repository_url: "https://github.com/me/ssl", status: "planning" });
    expect(body).not.toHaveProperty("id");
    resolve(new Response(JSON.stringify({ ...PROJECT, id: "p2", name: "SSL monitor" }), { status: 201 }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Add a project" })).toBeNull());
  });

  it("shows API validation errors on the form", async () => {
    mockApi((url, init) => (init.method === "POST" && url.pathname === "/api/v1/projects"
      ? json(422, { error: { code: "validation_error", message: "Some fields are invalid.", details: [
        { field: "demo_url", message: "Only http and https links are allowed." },
        { field: "", message: "Value error, A project in planning can't have a completion date." },
      ] } }) : undefined));
    renderPage("/projects?new=project");
    const dialog = await screen.findByRole("dialog", { name: "Add a project" });
    fireEvent.change(within(dialog).getByLabelText(/Project name/), { target: { value: "SSL monitor" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Add project" }));
    expect(await within(dialog).findByText("Only http and https links are allowed.")).toBeInTheDocument();
    expect(within(dialog).getByRole("alert")).toHaveTextContent("A project in planning can't have a completion date.");
  });

  it("edits a project with a prefilled form", async () => {
    const fetchMock = mockApi((url, init) => (init.method === "PUT" && url.pathname === "/api/v1/projects/p1"
      ? json(200, { ...PROJECT, name: "DNS Audit Tool v2" }) : undefined), { projects: [{ ...PROJECT, demo_url: null }] });
    renderPage();
    fireEvent.click(await screen.findByRole("button", { name: "Edit DNS Audit Tool" }));
    const dialog = await screen.findByRole("dialog", { name: "Edit project" });
    const name = within(dialog).getByLabelText(/Project name/);
    expect(name).toHaveValue("DNS Audit Tool");
    fireEvent.change(name, { target: { value: "DNS Audit Tool v2" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(calls(fetchMock, "PUT", "/api/v1/projects/p1")).toHaveLength(1));
    const body = JSON.parse(String(calls(fetchMock, "PUT", "/api/v1/projects/p1")[0][1]?.body));
    expect(body).toMatchObject({ name: "DNS Audit Tool v2", skills: ["DNS"], technologies: ["Python", "dnspython"] });
  });

  it("asks for confirmation before deleting", async () => {
    const fetchMock = mockApi((url, init) => (init.method === "DELETE" && url.pathname === "/api/v1/projects/p1" ? json(204, undefined) : undefined));
    renderPage();
    fireEvent.click(await screen.findByRole("button", { name: "Delete DNS Audit Tool" }));
    const confirm = await screen.findByRole("dialog", { name: /Delete “DNS Audit Tool”/ });
    expect(calls(fetchMock, "DELETE", "/api/v1/projects/p1")).toHaveLength(0);
    fireEvent.click(within(confirm).getByRole("button", { name: "Delete project" }));
    await waitFor(() => expect(calls(fetchMock, "DELETE", "/api/v1/projects/p1")).toHaveLength(1));
  });
});

describe("PortfolioPage — certifications", () => {
  it("renders certification cards with issuer, dates and an unverified badge", async () => {
    mockApi();
    renderPage("/projects?tab=certifications");
    const card = await screen.findByLabelText("Certification: AWS Cloud Practitioner");
    expect(within(card).getByText("Amazon Web Services")).toBeInTheDocument();
    expect(within(card).getByText("Unverified")).toBeInTheDocument();
    expect(within(card).getByText("Expires in 800 days")).toBeInTheDocument();
    expect(within(card).getByText("ABC-123")).toBeInTheDocument();
  });

  it("shows an empty state for certifications", async () => {
    mockApi(undefined, { certs: [] });
    renderPage("/projects?tab=certifications");
    expect(await screen.findByText("No certifications yet")).toBeInTheDocument();
  });

  it("marks a certification verified only after explicit confirmation", async () => {
    const fetchMock = mockApi((url, init) => (init.method === "PUT" && url.pathname === "/api/v1/certifications/c1/verification"
      ? json(200, { ...CERT, is_verified: true, verified_at: "2026-11-29T10:00:00Z" }) : undefined));
    renderPage("/projects?tab=certifications");
    const card = await screen.findByLabelText("Certification: AWS Cloud Practitioner");
    fireEvent.click(within(card).getByRole("button", { name: /Mark verified/ }));
    const confirm = await screen.findByRole("dialog", { name: "Mark as verified?" });
    fireEvent.click(within(confirm).getByRole("button", { name: "Mark verified" }));
    await waitFor(() => expect(calls(fetchMock, "PUT", "/api/v1/certifications/c1/verification")).toHaveLength(1));
    expect(JSON.parse(String(calls(fetchMock, "PUT", "/api/v1/certifications/c1/verification")[0][1]?.body))).toEqual({ is_verified: true, note: null });
  });

  it("does not send is_verified=true just because a URL was entered", async () => {
    const fetchMock = mockApi((url, init) => (init.method === "POST" && url.pathname === "/api/v1/certifications" ? json(201, CERT) : undefined));
    renderPage("/projects?tab=certifications&new=certification");
    const dialog = await screen.findByRole("dialog", { name: "Add a certification" });
    fireEvent.change(within(dialog).getByLabelText(/Certification name/), { target: { value: "CCNA" } });
    fireEvent.change(within(dialog).getByLabelText("Verification URL"), { target: { value: "https://cisco.com/verify/1" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Add certification" }));
    await waitFor(() => expect(calls(fetchMock, "POST", "/api/v1/certifications")).toHaveLength(1));
    const body = JSON.parse(String(calls(fetchMock, "POST", "/api/v1/certifications")[0][1]?.body));
    expect(body).toMatchObject({ name: "CCNA", credential_url: "https://cisco.com/verify/1", is_verified: false });
  });
});
