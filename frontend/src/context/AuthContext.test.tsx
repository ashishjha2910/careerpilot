import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider, useAuth } from "./AuthContext";

const USER = { id: "u1", email: "owner@example.com", full_name: "Owner", created_at: "2026-01-01T00:00:00Z", last_login_at: null };
const json = (status: number, body: unknown) =>
  Promise.resolve(new Response(body === null ? null : JSON.stringify(body), { status }));

function mockServer() {
  let signedIn = false;
  const fn = vi.fn((input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), "http://localhost");
    const method = init.method ?? "GET";
    if (url.pathname === "/api/v1/auth/me") {
      return signedIn ? json(200, USER) : json(401, { error: { code: "not_authenticated", message: "Please sign in." } });
    }
    if (method === "POST" && (url.pathname === "/api/v1/auth/login" || url.pathname === "/api/v1/auth/register")) {
      signedIn = true;
      return json(url.pathname.endsWith("register") ? 201 : 200, USER);
    }
    if (method === "POST" && url.pathname === "/api/v1/auth/logout") {
      signedIn = false;
      return json(204, null);
    }
    return json(404, { error: { code: "not_found", message: "nope" } });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function Probe() {
  const { user, isLoading, login, register, logout } = useAuth();
  if (isLoading) return <p>loading</p>;
  return (
    <div>
      <p data-testid="who">{user ? user.email : "signed out"}</p>
      <button onClick={() => void login("owner@example.com", "pw")}>login</button>
      <button onClick={() => void register("Owner", "owner@example.com", "pw")}>register</button>
      <button onClick={() => void logout()}>logout</button>
    </div>
  );
}

function renderAuth() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  qc.setQueryData(["jobs", "list"], ["stale data from a previous user"]);
  render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <Probe />
      </AuthProvider>
    </QueryClientProvider>,
  );
  return qc;
}

afterEach(() => vi.unstubAllGlobals());

describe("AuthProvider", () => {
  // Regression: queryClient.clear() detached the active ["auth","me"] observer, so the
  // signed-in user never reached the UI and the login page stayed up until a reload.
  it("shows the user right after login without a reload", async () => {
    mockServer();
    const qc = renderAuth();
    expect(await screen.findByText("signed out")).toBeInTheDocument();
    fireEvent.click(screen.getByText("login"));
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("owner@example.com"));
    expect(qc.getQueryData(["jobs", "list"])).toBeUndefined();
  });

  it("shows the user right after registering the owner account", async () => {
    mockServer();
    renderAuth();
    await screen.findByText("signed out");
    fireEvent.click(screen.getByText("register"));
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("owner@example.com"));
  });

  it("signs out and drops the previous user's cached data", async () => {
    mockServer();
    const qc = renderAuth();
    await screen.findByText("signed out");
    fireEvent.click(screen.getByText("login"));
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("owner@example.com"));
    qc.setQueryData(["jobs", "list"], ["owner's jobs"]);
    fireEvent.click(screen.getByText("logout"));
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("signed out"));
    expect(qc.getQueryData(["jobs", "list"])).toBeUndefined();
  });
});
