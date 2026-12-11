import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { TooltipProvider } from "@/components/ui/misc";
import type { Attempt, Page, PracticeSession, QuestionListItem, TopicsOut } from "@/services/interviewTypes";
import { PracticeSetupPage } from "./PracticeSetup";
import { QuestionBankPage } from "./QuestionBank";
import { SessionPage } from "./SessionRunner";

const NOW = "2026-11-30T10:00:00Z";

const TOPICS: TopicsOut = {
  total_questions: 3, total_multiple_choice: 2,
  categories: [{ category: "Networking & CDN", questions: 3, multiple_choice: 2,
    topics: [{ topic: "DNS", questions: 2, multiple_choice: 1 }, { topic: "TLS", questions: 1, multiple_choice: 1 }] }],
};

const Q: QuestionListItem = {
  id: "q1", category: "Networking & CDN", topic: "DNS", difficulty: "beginner", question_type: "conceptual", question: "What is a DNS TTL?",
  tags: [], has_choices: true, has_reference: true, bookmarked: false, attempts: 0, last_practiced_at: null, last_self_rating: null, created_at: NOW,
};

const attempt = (over: Partial<Attempt>): Attempt => ({
  question_id: "q1", position: 0, category: "Networking & CDN", topic: "DNS", difficulty: "beginner", question_type: "conceptual",
  question: "What is a DNS TTL?", choices: null, selected_choice: null, answer_text: null, self_rating: null, answered_at: null, revealed_at: null,
  expected_answer: null, explanation: null, example: null, follow_ups: null, reference_url: null, reference_checked_on: null, correct_choice: null,
  is_correct: null, ...over,
});

const session = (over: Partial<PracticeSession>): PracticeSession => ({
  id: "s1", kind: "quiz", mock_type: null, status: "in_progress", difficulty: null, filters: {}, question_count: 2, time_limit_seconds: null,
  started_at: NOW, deadline_at: null, finished_at: null, server_now: NOW, remaining_seconds: null, score_correct: null, score_total: null,
  percentage: null, answered: 0, summary: null,
  questions: [
    attempt({ question_id: "q1", position: 0, choices: ["How long resolvers may cache a record", "Hop limit"] }),
    attempt({ question_id: "q2", position: 1, topic: "TLS", question: "What does SNI do?", choices: ["Indicates the hostname", "Compresses data"] }),
  ],
  ...over,
});

const json = (status: number, body: unknown) => Promise.resolve(new Response(body === undefined ? null : JSON.stringify(body), { status }));
type Handler = (url: URL, init: RequestInit) => Promise<Response> | undefined;

function mockApi(handler: Handler) {
  const fn = vi.fn((input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), "http://localhost");
    return handler(url, init) ?? json(404, { error: { code: "not_found", message: "Not found" } });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

const calls = (fn: ReturnType<typeof mockApi>, method: string, path: string) =>
  fn.mock.calls.filter(([u, init]) => (init?.method ?? "GET") === method && new URL(String(u), "http://localhost").pathname === path);
const body = (fn: ReturnType<typeof mockApi>, method: string, path: string, i = 0) =>
  JSON.parse(String(calls(fn, method, path)[i][1]?.body));

function renderAt(path: string, element: ReactElement, routePath: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <TooltipProvider>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path={routePath} element={element} />
            <Route path="/interview/sessions/:id" element={<SessionPage />} />
          </Routes>
        </MemoryRouter>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

beforeAll(() => {
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

// ---------------------------------------------------------------- question bank
describe("Question bank", () => {
  it("lists questions and sends filters to the API", async () => {
    const fetchMock = mockApi((url) => {
      if (url.pathname === "/api/v1/interview/topics") return json(200, TOPICS);
      if (url.pathname === "/api/v1/interview/questions") return json(200, { items: [Q], total: 1, limit: 20, offset: 0 } satisfies Page<QuestionListItem>);
      return undefined;
    });
    renderAt("/interview/questions", <QuestionBankPage />, "/interview/questions");
    expect(await screen.findByRole("link", { name: "What is a DNS TTL?" })).toHaveAttribute("href", "/interview/questions/q1");
    await screen.findByRole("option", { name: "DNS (2)" });
    fireEvent.change(screen.getByLabelText("Topic"), { target: { value: "DNS" } });
    fireEvent.change(screen.getByLabelText("Difficulty"), { target: { value: "advanced" } });
    await waitFor(() => {
      const last = new URL(String(calls(fetchMock, "GET", "/api/v1/interview/questions").at(-1)?.[0]), "http://localhost");
      expect(last.searchParams.get("topic")).toBe("DNS");
      expect(last.searchParams.get("difficulty")).toBe("advanced");
    });
  });

  it("shows an error state with retry", async () => {
    mockApi((url) => {
      if (url.pathname === "/api/v1/interview/topics") return json(200, TOPICS);
      if (url.pathname === "/api/v1/interview/questions") return json(500, { error: { code: "internal_error", message: "Something went wrong on our side." } });
      return undefined;
    });
    renderAt("/interview/questions", <QuestionBankPage />, "/interview/questions");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/Something went wrong/);
    expect(within(alert).getByRole("button", { name: /Try again/ })).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------- setup
describe("Practice setup", () => {
  it("validates locally, then shows API errors", async () => {
    const fetchMock = mockApi((url, init) => {
      if (url.pathname === "/api/v1/interview/topics") return json(200, TOPICS);
      if (url.pathname === "/api/v1/interview/sessions" && init.method === "POST") {
        return json(422, { error: { code: "validation_error", message: "No questions match these settings.", details: [] } });
      }
      return undefined;
    });
    renderAt("/interview/practice?kind=quiz", <PracticeSetupPage />, "/interview/practice");
    fireEvent.change(screen.getByLabelText("Number of questions"), { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: /Start quiz/ }));
    expect(await screen.findByText("Choose between 1 and 50 questions.")).toBeInTheDocument();
    expect(calls(fetchMock, "POST", "/api/v1/interview/sessions")).toHaveLength(0);

    fireEvent.change(screen.getByLabelText("Number of questions"), { target: { value: "5" } });
    fireEvent.click(screen.getByRole("button", { name: /Start quiz/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No questions match these settings.");
    expect(body(fetchMock, "POST", "/api/v1/interview/sessions")).toMatchObject({ kind: "quiz", question_count: 5, time_limit_minutes: null });
  });

  it("requires a time limit field for assessments and opens the new session", async () => {
    const fetchMock = mockApi((url, init) => {
      if (url.pathname === "/api/v1/interview/topics") return json(200, TOPICS);
      if (url.pathname === "/api/v1/interview/sessions" && init.method === "POST") return json(201, session({ kind: "assessment" }));
      if (url.pathname === "/api/v1/interview/sessions/s1") return json(200, session({ kind: "assessment", deadline_at: "2026-11-30T10:15:00Z", time_limit_seconds: 900 }));
      return undefined;
    });
    renderAt("/interview/practice?kind=assessment", <PracticeSetupPage />, "/interview/practice");
    fireEvent.change(screen.getByLabelText(/Time limit/), { target: { value: "20" } });
    fireEvent.click(screen.getByRole("button", { name: /Start timed assessment/ }));
    expect(await screen.findByText("What is a DNS TTL?")).toBeInTheDocument();
    expect(body(fetchMock, "POST", "/api/v1/interview/sessions")).toMatchObject({ kind: "assessment", time_limit_minutes: 20 });
  });
});

// ---------------------------------------------------------------- quiz
describe("Quiz", () => {
  it("saves answers, confirms unanswered questions and shows server-scored results", async () => {
    let current = session({});
    const fetchMock = mockApi((url, init) => {
      if (url.pathname === "/api/v1/interview/sessions/s1") return json(200, current);
      if (url.pathname === "/api/v1/interview/sessions/s1/answers") {
        current = session({ answered: 1, questions: [{ ...current.questions[0], selected_choice: 0, answered_at: NOW }, current.questions[1]] });
        return json(200, current);
      }
      if (url.pathname === "/api/v1/interview/sessions/s1/submit" && init.method === "POST") {
        current = session({
          status: "submitted", finished_at: NOW, score_correct: 1, score_total: 2, percentage: 50, answered: 1,
          summary: { answered: 1, unanswered: 1, rating_counts: {}, topics_to_practise: ["TLS"],
            by_topic: [{ category: "Networking & CDN", topic: "TLS", total: 1, correct: 0, needs_practice: 1 }] },
          questions: [
            { ...current.questions[0], selected_choice: 0, correct_choice: 0, is_correct: true, expected_answer: "Cache lifetime." },
            { ...current.questions[1], correct_choice: 0, is_correct: false, expected_answer: "Sends the hostname." },
          ],
        });
        return json(200, current);
      }
      return undefined;
    });
    renderAt("/interview/sessions/s1", <SessionPage />, "/interview/sessions/:id");
    expect(await screen.findByText("What is a DNS TTL?")).toBeInTheDocument();
    expect(screen.queryByText("Cache lifetime.")).toBeNull(); // no answers before submit

    fireEvent.click(screen.getByLabelText("How long resolvers may cache a record"));
    await waitFor(() => expect(calls(fetchMock, "POST", "/api/v1/interview/sessions/s1/answers")).toHaveLength(1));
    expect(body(fetchMock, "POST", "/api/v1/interview/sessions/s1/answers")).toEqual({ answers: [{ question_id: "q1", choice: 0 }] });
    expect(await screen.findByText("Answer saved")).toBeInTheDocument(); // the save finished, so Submit is enabled

    fireEvent.click(screen.getByRole("button", { name: /Submit/ }));
    const confirm = await screen.findByRole("dialog", { name: "1 question unanswered" });
    fireEvent.click(within(confirm).getByRole("button", { name: "Submit anyway" }));
    expect(await screen.findByText("Cache lifetime.")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "1 · practise" })).toHaveAttribute("href", "/interview/practice?kind=flashcards&topic=TLS");
  });

  it("re-reads the session when the server says time is up", async () => {
    let gets = 0;
    const fetchMock = mockApi((url) => {
      if (url.pathname === "/api/v1/interview/sessions/s1") {
        gets += 1;
        return json(200, gets === 1 ? session({}) : session({ status: "expired", finished_at: NOW, score_correct: 0, score_total: 2, percentage: 0, kind: "assessment" }));
      }
      if (url.pathname === "/api/v1/interview/sessions/s1/answers") {
        return json(409, { error: { code: "conflict", message: "Time is up.", details: [{ field: "session", message: "expired" }] } });
      }
      return undefined;
    });
    renderAt("/interview/sessions/s1", <SessionPage />, "/interview/sessions/:id");
    fireEvent.click(await screen.findByLabelText("How long resolvers may cache a record"));
    expect((await screen.findAllByText(/Time ran out/)).length).toBeGreaterThan(0);
    expect(calls(fetchMock, "GET", "/api/v1/interview/sessions/s1").length).toBeGreaterThanOrEqual(2);
  });
});

// ---------------------------------------------------------------- timed assessment
describe("Timed assessment", () => {
  it("shows the server-based countdown", async () => {
    mockApi((url) => (url.pathname === "/api/v1/interview/sessions/s1"
      ? json(200, session({ kind: "assessment", time_limit_seconds: 600, deadline_at: "2026-11-30T10:10:00Z", server_now: NOW }))
      : undefined));
    renderAt("/interview/sessions/s1", <SessionPage />, "/interview/sessions/:id");
    const timer = await screen.findByRole("timer");
    // Local clock differences don't matter: the countdown is measured against server_now.
    expect(timer.textContent).toMatch(/(10:00|9:5\d)/);
  });

  it("submits automatically when the time runs out", async () => {
    const fetchMock = mockApi((url, init) => {
      if (url.pathname === "/api/v1/interview/sessions/s1") {
        return json(200, session({ kind: "assessment", time_limit_seconds: 60, deadline_at: NOW, server_now: NOW }));
      }
      if (url.pathname === "/api/v1/interview/sessions/s1/submit" && init.method === "POST") {
        return json(200, session({ kind: "assessment", status: "expired", finished_at: NOW, score_correct: 0, score_total: 2, percentage: 0 }));
      }
      return undefined;
    });
    renderAt("/interview/sessions/s1", <SessionPage />, "/interview/sessions/:id");
    await waitFor(() => expect(calls(fetchMock, "POST", "/api/v1/interview/sessions/s1/submit")).toHaveLength(1));
    expect((await screen.findAllByText(/Time ran out/)).length).toBeGreaterThan(0);
  });
});

// ---------------------------------------------------------------- flashcards & mock interviews
describe("Flashcards", () => {
  it("reveals the answer on demand and records Known", async () => {
    let current = session({ kind: "flashcards", questions: [attempt({ question_id: "q1" }), attempt({ question_id: "q2", position: 1, question: "Second card?" })] });
    const fetchMock = mockApi((url) => {
      if (url.pathname === "/api/v1/interview/sessions/s1") return json(200, current);
      if (url.pathname === "/api/v1/interview/sessions/s1/questions/q1/reveal") {
        current = { ...current, questions: [{ ...current.questions[0], revealed_at: NOW, expected_answer: "Cache lifetime." }, current.questions[1]] };
        return json(200, current);
      }
      if (url.pathname === "/api/v1/interview/sessions/s1/answers") {
        current = { ...current, answered: 1, questions: [{ ...current.questions[0], self_rating: "known" }, current.questions[1]] };
        return json(200, current);
      }
      return undefined;
    });
    renderAt("/interview/sessions/s1", <SessionPage />, "/interview/sessions/:id");
    expect(await screen.findByText("What is a DNS TTL?")).toBeInTheDocument();
    expect(screen.queryByText("Cache lifetime.")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Show answer/ }));
    expect(await screen.findByText("Cache lifetime.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Known/ }));
    await waitFor(() => expect(body(fetchMock, "POST", "/api/v1/interview/sessions/s1/answers")).toEqual({ answers: [{ question_id: "q1", self_rating: "known" }] }));
    expect(await screen.findByText("Second card?")).toBeInTheDocument(); // advanced to the next card
  });
});

describe("Mock interview", () => {
  it("saves the written answer before revealing, then records a self-rating", async () => {
    let current = session({ kind: "mock_interview", mock_type: "behavioural", question_count: 1,
      questions: [attempt({ question_id: "q1", question: "Tell me about a disagreement.", question_type: "behavioural" })] });
    const fetchMock = mockApi((url, init) => {
      if (url.pathname === "/api/v1/interview/sessions/s1") return json(200, current);
      if (url.pathname === "/api/v1/interview/sessions/s1/answers") {
        const sent = JSON.parse(String(init.body)).answers[0];
        current = { ...current, questions: [{ ...current.questions[0], ...("answer_text" in sent ? { answer_text: sent.answer_text, answered_at: NOW } : { self_rating: sent.self_rating }) }] };
        return json(200, current);
      }
      if (url.pathname === "/api/v1/interview/sessions/s1/questions/q1/reveal") {
        current = { ...current, questions: [{ ...current.questions[0], revealed_at: NOW, expected_answer: "Use STAR and show you can disagree and commit." }] };
        return json(200, current);
      }
      return undefined;
    });
    renderAt("/interview/sessions/s1", <SessionPage />, "/interview/sessions/:id");
    fireEvent.change(await screen.findByLabelText("Your answer or notes"), { target: { value: "I proposed a quick proof of concept." } });
    fireEvent.click(screen.getByRole("button", { name: /Reveal expected answer/ }));
    expect(await screen.findByText("Use STAR and show you can disagree and commit.")).toBeInTheDocument();
    expect(body(fetchMock, "POST", "/api/v1/interview/sessions/s1/answers")).toEqual({ answers: [{ question_id: "q1", answer_text: "I proposed a quick proof of concept." }] });
    expect(calls(fetchMock, "POST", "/api/v1/interview/sessions/s1/questions/q1/reveal")).toHaveLength(1);
    expect(screen.queryByLabelText("Your answer or notes")).toBeNull(); // locked after reveal
    fireEvent.click(screen.getByRole("button", { name: "Partly" }));
    await waitFor(() => expect(body(fetchMock, "POST", "/api/v1/interview/sessions/s1/answers", 1)).toEqual({ answers: [{ question_id: "q1", self_rating: "partial" }] }));
  });
});

// ---------------------------------------------------------------- loading & missing
describe("Session states", () => {
  it("shows a loading skeleton, then a not-found message for another user's session", async () => {
    let resolve: (r: Response) => void = () => {};
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((r) => { resolve = r; })));
    const { container } = renderAt("/interview/sessions/nope", <SessionPage />, "/interview/sessions/:id");
    expect(container.querySelector(".animate-pulse")).not.toBeNull();
    resolve(new Response(JSON.stringify({ error: { code: "not_found", message: "Practice session not found." } }), { status: 404 }));
    expect(await screen.findByText("Session not found")).toBeInTheDocument();
  });
});
