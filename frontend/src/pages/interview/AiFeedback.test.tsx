import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AiFeedback } from "./SessionRunner";

const json = (status: number, body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status }));

function renderBox() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  render(<QueryClientProvider client={qc}><AiFeedback sessionId="s1" questionId="q1" /></QueryClientProvider>);
}

afterEach(() => vi.unstubAllGlobals());

describe("AiFeedback", () => {
  it("only sends after consent, then shows the feedback and the caveat", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL, init: RequestInit = {}) => {
      expect(new URL(String(input), "http://localhost").pathname).toBe("/api/v1/interview/sessions/s1/questions/q1/ai-feedback");
      expect(JSON.parse(String(init.body))).toEqual({ consent_to_send: true });
      return json(200, { feedback: "**What worked** Clear structure.", provider: "anthropic", note: "AI feedback can be wrong; nothing was saved." });
    });
    vi.stubGlobal("fetch", fetchMock);
    renderBox();
    fireEvent.click(screen.getByRole("button", { name: /Get AI feedback/ }));
    const send = screen.getByRole("button", { name: "Get feedback" });
    expect(send).toBeDisabled();
    expect(fetchMock).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(send);
    expect(await screen.findByText(/Clear structure/)).toBeInTheDocument();
    expect(screen.getByText(/nothing was saved/)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("shows the server's reason when AI is off", async () => {
    vi.stubGlobal("fetch", vi.fn(() => json(422, { error: { code: "validation_error", message: "AI feedback is off. Set LLM_PROVIDER and LLM_API_KEY in .env to enable it." } })));
    renderBox();
    fireEvent.click(screen.getByRole("button", { name: /Get AI feedback/ }));
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Get feedback" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("AI feedback is off"));
  });
});
