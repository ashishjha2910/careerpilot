import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft, ArrowRight, CheckCircle2, CircleSlash, Clock, Eye, Flag, ListChecks, RotateCcw, Send, Sparkles, ThumbsDown, ThumbsUp, XCircle,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, ConfirmDialog, EmptyState, ErrorState } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { LessonMarkdown } from "@/components/learning/LessonMarkdown";
import { Textarea } from "@/components/ui/input";
import { Progress } from "@/components/ui/misc";
import { ikeys, usePracticeSession, useSessionMutation } from "@/hooks/interview";
import { formatDate } from "@/lib/format";
import {
  clockOffsetMs, DIFFICULTY_LABEL, formatClock, percentLabel, RATING_LABEL, remainingSeconds, resumeIndex, scoreVariant, STATUS_LABEL, STATUS_VARIANT,
} from "@/lib/interview";
import { isSafeUrl } from "@/lib/portfolio";
import { cn } from "@/lib/utils";
import { ApiError, errorMessage } from "@/services/api";
import { interviewApi } from "@/services/interviewApi";
import type { AnswerIn, Attempt, PracticeSession, SelfRating } from "@/services/interviewTypes";
import { sessionTitle } from "./InterviewHome";

/* ------------------------------------------------------------------ shared */

/** On 409 (finished or time up) re-read the session from the server, which then shows the results. */
function useSessionErrorHandler(sessionId: string) {
  const qc = useQueryClient();
  return (err: unknown) => {
    toast.error(errorMessage(err));
    if (err instanceof ApiError && err.status === 409) void qc.invalidateQueries({ queryKey: ikeys.session(sessionId) });
  };
}

function Answer({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</h4>
      <div className="whitespace-pre-line text-sm leading-relaxed">{children}</div>
    </section>
  );
}

function Reference({ a }: { a: Attempt }) {
  if (!a.reference_url || !isSafeUrl(a.reference_url)) return null;
  return (
    <p className="text-xs text-muted-foreground">
      <a href={a.reference_url} target="_blank" rel="noopener noreferrer" className="text-primary hover:underline">Reference</a>
      {a.reference_checked_on ? ` · link checked ${formatDate(a.reference_checked_on)}` : " · link not checked"}
    </p>
  );
}

function RevealedAnswer({ a }: { a: Attempt }) {
  return (
    <div className="space-y-3 rounded-lg border bg-muted/30 p-4">
      {a.expected_answer && <Answer title="Expected answer">{a.expected_answer}</Answer>}
      {a.explanation && <Answer title="Why it matters">{a.explanation}</Answer>}
      {a.example && <Answer title="Example">{a.example}</Answer>}
      {a.follow_ups && a.follow_ups.length > 0 && (
        <Answer title="Likely follow-ups"><ul className="list-disc space-y-0.5 pl-5">{a.follow_ups.map((f) => <li key={f}>{f}</li>)}</ul></Answer>
      )}
      <Reference a={a} />
    </div>
  );
}

function Countdown({ s, fetchedAt, onExpire }: { s: PracticeSession; fetchedAt: number; onExpire: () => void }) {
  // Offset between the server clock and this browser, so a wrong local clock can't stretch the time.
  const offset = useMemo(() => clockOffsetMs(s.server_now, fetchedAt), [s.server_now, fetchedAt]);
  const [left, setLeft] = useState(() => remainingSeconds(s.deadline_at, offset) ?? 0);
  const fired = useRef(false);
  const expire = useRef(onExpire);
  expire.current = onExpire;
  useEffect(() => {
    const tick = () => {
      const r = remainingSeconds(s.deadline_at, offset) ?? 0;
      setLeft(r);
      if (r <= 0 && !fired.current) {
        fired.current = true;
        expire.current();
      }
    };
    tick();
    const t = window.setInterval(tick, 1000);
    return () => window.clearInterval(t);
  }, [s.deadline_at, offset]);
  const urgent = left <= 60;
  return (
    <span role="timer" aria-live={urgent ? "assertive" : "off"} aria-label={`Time remaining ${formatClock(left)}`}
      className={cn("inline-flex items-center gap-1 rounded-md border px-2 py-1 font-mono text-sm tabular-nums", urgent && "border-destructive text-destructive")}>
      <Clock className="size-3.5" aria-hidden /> {formatClock(left)}
    </span>
  );
}

function RunnerHeader({ s, index, done, right, onAbandon }: { s: PracticeSession; index: number; done: number; right?: ReactNode; onAbandon: () => void }) {
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="mr-auto text-base font-semibold">{sessionTitle(s)}</h2>
        {right}
        <Button size="sm" variant="ghost" onClick={onAbandon}><CircleSlash /> Abandon</Button>
      </div>
      <div className="flex items-center gap-3 text-xs text-muted-foreground">
        <span>Question {index + 1} of {s.questions.length}</span>
        <Progress value={(done / s.questions.length) * 100} label="Progress" className="max-w-xs flex-1" />
        <span>{done} done</span>
      </div>
    </div>
  );
}

function QuestionMeta({ a }: { a: Attempt }) {
  return <p className="text-xs text-muted-foreground">{a.category} · {a.topic} · {DIFFICULTY_LABEL[a.difficulty]}</p>;
}

function useAbandon(s: PracticeSession) {
  const [open, setOpen] = useState(false);
  const m = useSessionMutation(() => interviewApi.abandon(s.id));
  const dialog = (
    <ConfirmDialog open={open} onOpenChange={setOpen} destructive confirmLabel="Abandon session" title="Abandon this session?"
      description="It won't be scored and you can't continue it. Answers you saved stay in your history."
      onConfirm={() => m.mutateAsync(undefined).catch((e: unknown) => { toast.error(errorMessage(e)); })} />
  );
  return { open: () => setOpen(true), dialog };
}

/* ------------------------------------------------------------------ quiz & timed assessment */

function QuizRunner({ s, fetchedAt }: { s: PracticeSession; fetchedAt: number }) {
  const [index, setIndex] = useState(() => resumeIndex(s));
  const [local, setLocal] = useState<Record<string, number | null>>({});
  const [confirmSubmit, setConfirmSubmit] = useState(false);
  const onError = useSessionErrorHandler(s.id);
  const save = useSessionMutation((a: AnswerIn) => interviewApi.saveAnswers(s.id, [a]));
  const submit = useSessionMutation(() => interviewApi.submit(s.id));
  const abandon = useAbandon(s);
  const q = s.questions[index];
  const chosen = (a: Attempt) => (a.question_id in local ? local[a.question_id] : a.selected_choice);
  const answered = s.questions.filter((a) => chosen(a) !== null).length;
  const unanswered = s.questions.length - answered;

  const choose = (i: number) => {
    setLocal((l) => ({ ...l, [q.question_id]: i }));
    save.mutate({ question_id: q.question_id, choice: i }, {
      onError: (e) => {
        setLocal((l) => {
          const next = { ...l };
          delete next[q.question_id];
          return next;
        });
        onError(e);
      },
    });
  };
  const doSubmit = () => submit.mutateAsync(undefined).catch(onError);
  const onExpire = () => {
    toast.info("Time is up. Submitting your saved answers.");
    void submit.mutateAsync(undefined).catch(onError);
  };

  return (
    <div className="space-y-4">
      <RunnerHeader s={s} index={index} done={answered} onAbandon={abandon.open}
        right={s.kind === "assessment" && s.deadline_at ? <Countdown s={s} fetchedAt={fetchedAt} onExpire={onExpire} /> : undefined} />
      <Card className="p-5">
        <fieldset className="space-y-3" aria-describedby="quiz-save-state">
          <legend className="w-full">
            <QuestionMeta a={q} />
            <span className="mt-1 block text-lg font-medium leading-snug">{q.question}</span>
          </legend>
          {(q.choices ?? []).map((c, i) => (
            <label key={`${q.question_id}-${i}`}
              className={cn("flex cursor-pointer items-start gap-3 rounded-lg border p-3 text-sm transition-colors focus-within:ring-2 focus-within:ring-ring",
                chosen(q) === i ? "border-primary bg-accent/60" : "hover:bg-muted")}>
              <input type="radio" name={`q-${q.question_id}`} className="mt-0.5 size-4 accent-[var(--primary)]" checked={chosen(q) === i} onChange={() => choose(i)} />
              <span>{c}</span>
            </label>
          ))}
          <p id="quiz-save-state" className="text-xs text-muted-foreground" aria-live="polite">
            {save.isPending ? "Saving…" : chosen(q) !== null ? "Answer saved" : "Choose one option"}
          </p>
        </fieldset>
      </Card>
      <nav className="flex flex-wrap gap-1.5" aria-label="Questions">
        {s.questions.map((a, i) => (
          <button key={a.question_id} type="button" onClick={() => setIndex(i)} aria-current={i === index ? "step" : undefined}
            aria-label={`Question ${i + 1}${chosen(a) !== null ? ", answered" : ""}`}
            className={cn("size-8 rounded-md border text-xs tabular-nums", i === index && "ring-2 ring-ring",
              chosen(a) !== null ? "border-primary bg-primary/10 text-primary" : "bg-card text-muted-foreground")}>
            {i + 1}
          </button>
        ))}
      </nav>
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" disabled={index === 0} onClick={() => setIndex(index - 1)}><ArrowLeft /> Previous</Button>
        <Button variant="outline" disabled={index === s.questions.length - 1} onClick={() => setIndex(index + 1)}>Next <ArrowRight /></Button>
        <Button className="ml-auto" loading={submit.isPending} disabled={save.isPending}
          onClick={() => (unanswered > 0 ? setConfirmSubmit(true) : void doSubmit())}><Send /> Submit</Button>
      </div>
      <ConfirmDialog open={confirmSubmit} onOpenChange={setConfirmSubmit} confirmLabel="Submit anyway" title={`${unanswered} question${unanswered === 1 ? "" : "s"} unanswered`}
        description="Unanswered questions count as incorrect. You can't change answers after submitting." onConfirm={doSubmit} />
      {abandon.dialog}
    </div>
  );
}

/* ------------------------------------------------------------------ flashcards */

function FlashcardRunner({ s }: { s: PracticeSession }) {
  const [index, setIndex] = useState(() => resumeIndex(s));
  const onError = useSessionErrorHandler(s.id);
  const reveal = useSessionMutation((qid: string) => interviewApi.reveal(s.id, qid));
  const rate = useSessionMutation((a: AnswerIn) => interviewApi.saveAnswers(s.id, [a]));
  const submit = useSessionMutation(() => interviewApi.submit(s.id));
  const abandon = useAbandon(s);
  const q = s.questions[index];
  const reviewed = s.questions.filter((a) => a.self_rating).length;
  const last = index === s.questions.length - 1;

  const mark = (rating: SelfRating) =>
    rate.mutate({ question_id: q.question_id, self_rating: rating }, { onSuccess: () => { if (!last) setIndex(index + 1); }, onError });

  return (
    <div className="space-y-4">
      <RunnerHeader s={s} index={index} done={reviewed} onAbandon={abandon.open} />
      <Card className="flex min-h-64 flex-col gap-4 p-5" aria-live="polite">
        <QuestionMeta a={q} />
        <p className="text-lg font-medium leading-snug">{q.question}</p>
        {q.revealed_at ? <RevealedAnswer a={q} /> : (
          <Button className="self-start" loading={reveal.isPending} onClick={() => reveal.mutate(q.question_id, { onError })}><Eye /> Show answer</Button>
        )}
        {q.revealed_at && (
          <div className="mt-auto flex flex-wrap items-center gap-2">
            <span className="mr-auto text-xs text-muted-foreground">{q.self_rating ? `Marked: ${RATING_LABEL[q.self_rating]}` : "How did you do?"}</span>
            <Button variant="outline" disabled={rate.isPending} aria-pressed={q.self_rating === "needs_practice"} onClick={() => mark("needs_practice")}>
              <ThumbsDown /> Needs practice
            </Button>
            <Button disabled={rate.isPending} aria-pressed={q.self_rating === "known"} onClick={() => mark("known")}><ThumbsUp /> Known</Button>
          </div>
        )}
      </Card>
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" disabled={index === 0} onClick={() => setIndex(index - 1)}><ArrowLeft /> Previous</Button>
        <Button variant="outline" disabled={last} onClick={() => setIndex(index + 1)}>Skip <ArrowRight /></Button>
        <Button className="ml-auto" variant={reviewed === s.questions.length ? "default" : "outline"} loading={submit.isPending}
          onClick={() => submit.mutate(undefined, { onError })}><Flag /> Finish</Button>
      </div>
      {abandon.dialog}
    </div>
  );
}

/* ------------------------------------------------------------------ mock interview */

function MockQuestion({ s, q, onNext, last }: { s: PracticeSession; q: Attempt; onNext: () => void; last: boolean }) {
  const [draft, setDraft] = useState(q.answer_text ?? "");
  const onError = useSessionErrorHandler(s.id);
  const save = useSessionMutation((a: AnswerIn) => interviewApi.saveAnswers(s.id, [a]));
  const reveal = useSessionMutation((skip: boolean) => interviewApi.reveal(s.id, q.question_id, skip));
  const dirty = draft.trim() !== (q.answer_text ?? "");

  const saveAndReveal = async () => {
    try {
      if (draft.trim() && dirty) await save.mutateAsync({ question_id: q.question_id, answer_text: draft });
      await reveal.mutateAsync(!draft.trim());
    } catch (e) {
      onError(e);
    }
  };
  const rateIt = (r: SelfRating) => save.mutate({ question_id: q.question_id, self_rating: r }, { onSuccess: () => { if (!last) onNext(); }, onError });

  return (
    <Card className="space-y-4 p-5">
      <QuestionMeta a={q} />
      <p className="text-lg font-medium leading-snug">{q.question}</p>
      {!q.revealed_at ? (
        <>
          <label htmlFor={`ans-${q.question_id}`} className="text-sm font-medium">Your answer or notes</label>
          <Textarea id={`ans-${q.question_id}`} value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={10000} className="min-h-40"
            placeholder="Answer as you would out loud: structure, key points, an example…" />
          <p className="text-xs text-muted-foreground">Your answer locks when you reveal the expected answer, so the comparison stays honest.</p>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" disabled={!dirty || !draft.trim()} loading={save.isPending && !reveal.isPending}
              onClick={() => save.mutate({ question_id: q.question_id, answer_text: draft }, { onSuccess: () => toast.success("Answer saved"), onError })}>Save answer</Button>
            <Button loading={reveal.isPending} onClick={() => void saveAndReveal()}><Eye /> {draft.trim() ? "Reveal expected answer" : "Skip and reveal"}</Button>
          </div>
        </>
      ) : (
        <>
          <Answer title="Your answer">{q.answer_text ?? <span className="italic text-muted-foreground">Skipped</span>}</Answer>
          <RevealedAnswer a={q} />
          {q.answer_text && <AiFeedback sessionId={s.id} questionId={q.question_id} />}
          <div className="flex flex-wrap items-center gap-2">
            <span className="mr-auto text-xs text-muted-foreground">{q.self_rating ? `You rated: ${RATING_LABEL[q.self_rating]}` : "Compare honestly and rate your answer"}</span>
            {(["needs_practice", "partial", "known"] as SelfRating[]).map((r) => (
              <Button key={r} size="sm" variant={q.self_rating === r ? "default" : "outline"} aria-pressed={q.self_rating === r} disabled={save.isPending}
                onClick={() => rateIt(r)}>{RATING_LABEL[r]}</Button>
            ))}
          </div>
        </>
      )}
    </Card>
  );
}

/** Optional AI coaching on a written mock answer. Only offered after the reference is revealed; nothing is saved. */
export function AiFeedback({ sessionId, questionId }: { sessionId: string; questionId: string }) {
  const [open, setOpen] = useState(false);
  const [consent, setConsent] = useState(false);
  const ask = useMutation({ mutationFn: () => interviewApi.aiFeedback(sessionId, questionId) });
  if (!open) {
    return (
      <Button variant="outline" size="sm" className="self-start" onClick={() => setOpen(true)}>
        <Sparkles /> Get AI feedback (optional)
      </Button>
    );
  }
  return (
    <section aria-label="AI feedback" className="space-y-3 rounded-md border bg-muted/30 p-3 text-sm">
      {ask.data ? (
        <>
          <LessonMarkdown body={ask.data.feedback} />
          <p className="text-xs text-muted-foreground">{ask.data.note}</p>
        </>
      ) : (
        <>
          <label className="flex items-start gap-2">
            <input type="checkbox" className="mt-0.5" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            <span>Send this question, the reference answer and my answer to the configured AI provider for feedback.</span>
          </label>
          {ask.isError && <p role="alert" className="text-destructive">{errorMessage(ask.error)}</p>}
          <div className="flex gap-2">
            <Button size="sm" disabled={!consent} loading={ask.isPending} onClick={() => ask.mutate()}>Get feedback</Button>
            <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
          </div>
        </>
      )}
    </section>
  );
}

function MockRunner({ s }: { s: PracticeSession }) {
  const [index, setIndex] = useState(() => resumeIndex(s));
  const onError = useSessionErrorHandler(s.id);
  const submit = useSessionMutation(() => interviewApi.submit(s.id));
  const abandon = useAbandon(s);
  const done = s.questions.filter((a) => a.revealed_at && a.self_rating).length;
  const last = index === s.questions.length - 1;
  return (
    <div className="space-y-4">
      <RunnerHeader s={s} index={index} done={done} onAbandon={abandon.open} />
      <MockQuestion key={s.questions[index].question_id} s={s} q={s.questions[index]} last={last} onNext={() => setIndex(index + 1)} />
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" disabled={index === 0} onClick={() => setIndex(index - 1)}><ArrowLeft /> Previous</Button>
        <Button variant="outline" disabled={last} onClick={() => setIndex(index + 1)}>Next <ArrowRight /></Button>
        <Button className="ml-auto" variant={done === s.questions.length ? "default" : "outline"} loading={submit.isPending}
          onClick={() => submit.mutate(undefined, { onError })}><Flag /> Finish interview</Button>
      </div>
      {abandon.dialog}
    </div>
  );
}

/* ------------------------------------------------------------------ results */

function ReviewItem({ s, a }: { s: PracticeSession; a: Attempt }) {
  const mc = s.kind === "quiz" || s.kind === "assessment";
  return (
    <li className="space-y-3 py-4">
      <div className="flex items-start gap-2">
        {mc && (a.is_correct
          ? <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-label="Correct" />
          : <XCircle className="mt-0.5 size-4 shrink-0 text-destructive" aria-label={a.selected_choice === null ? "Not answered" : "Incorrect"} />)}
        <div className="min-w-0 flex-1">
          <QuestionMeta a={a} />
          <p className="font-medium leading-snug">{a.position + 1}. {a.question}</p>
        </div>
        {a.self_rating && <Badge variant={a.self_rating === "known" ? "success" : a.self_rating === "partial" ? "warning" : "destructive"}>{RATING_LABEL[a.self_rating]}</Badge>}
      </div>
      {mc && a.choices && (
        <ul className="space-y-1 text-sm">
          {a.choices.map((c, i) => (
            <li key={`${a.question_id}-${i}`} className={cn("rounded-md border px-3 py-1.5",
              i === a.correct_choice && "border-success bg-success/10", i === a.selected_choice && i !== a.correct_choice && "border-destructive bg-destructive/10")}>
              {c}
              {i === a.correct_choice && <span className="ml-2 text-xs font-medium text-success">Correct answer</span>}
              {i === a.selected_choice && <span className="ml-2 text-xs text-muted-foreground">Your choice</span>}
            </li>
          ))}
          {a.selected_choice === null && <li className="text-xs text-muted-foreground">Not answered</li>}
        </ul>
      )}
      {s.kind === "mock_interview" && <Answer title="Your answer">{a.answer_text ?? <span className="italic text-muted-foreground">No written answer</span>}</Answer>}
      <RevealedAnswer a={a} />
    </li>
  );
}

function SessionResults({ s }: { s: PracticeSession }) {
  const mc = s.kind === "quiz" || s.kind === "assessment";
  const again = `/interview/practice?kind=${s.kind}${s.mock_type ? `&mock=${s.mock_type}` : ""}`;
  return (
    <div className="space-y-4">
      <Card className="space-y-4 p-5">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="mr-auto text-base font-semibold">{sessionTitle(s)}</h2>
          <Badge variant={STATUS_VARIANT[s.status]}>{STATUS_LABEL[s.status]}</Badge>
        </div>
        {mc && s.score_total !== null && (
          <div className="flex flex-wrap items-end gap-4">
            <p className="text-4xl font-semibold tabular-nums">{s.score_correct}<span className="text-xl text-muted-foreground">/{s.score_total}</span></p>
            <Badge variant={scoreVariant(s.percentage)} className="mb-1 text-sm">{percentLabel(s.percentage)}</Badge>
          </div>
        )}
        {s.status === "expired" && <p className="text-sm text-warning">Time ran out. The assessment was scored with the answers saved before the deadline.</p>}
        {s.status === "abandoned" && <p className="text-sm text-muted-foreground">This session was abandoned and isn't scored.</p>}
        {!mc && s.summary && (
          <p className="text-sm text-muted-foreground">
            {s.summary.answered} of {s.questions.length} {s.kind === "flashcards" ? "cards marked" : "questions answered"}
            {Object.entries(s.summary.rating_counts).map(([k, n]) => ` · ${RATING_LABEL[k as SelfRating]}: ${n}`).join("")}
          </p>
        )}
        {s.summary && s.summary.by_topic.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="sr-only">Results by topic</caption>
              <thead className="text-left text-xs text-muted-foreground">
                <tr><th className="py-1 pr-3 font-medium">Topic</th><th className="py-1 pr-3 font-medium">Questions</th>
                  {mc && <th className="py-1 pr-3 font-medium">Correct</th>}<th className="py-1 font-medium">To practise</th></tr>
              </thead>
              <tbody className="divide-y">
                {s.summary.by_topic.map((t) => (
                  <tr key={`${t.category}-${t.topic}`}>
                    <td className="py-1.5 pr-3">{t.topic}</td><td className="py-1.5 pr-3 tabular-nums">{t.total}</td>
                    {mc && <td className="py-1.5 pr-3 tabular-nums">{t.correct}</td>}
                    <td className="py-1.5 tabular-nums">{t.needs_practice > 0
                      ? <Link className="text-primary hover:underline" to={`/interview/practice?kind=flashcards&topic=${encodeURIComponent(t.topic)}`}>{t.needs_practice} · practise</Link>
                      : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="text-xs text-muted-foreground">Practice feedback only: it doesn't predict interview outcomes, and it never changes your skill levels.</p>
        <div className="flex flex-wrap gap-2">
          <Button asChild><Link to={again}><RotateCcw /> Practise again</Link></Button>
          <Button asChild variant="outline"><Link to="/interview/insights">Weak topics</Link></Button>
        </div>
      </Card>
      <Card className="px-5">
        <h3 className="border-b py-3 text-sm font-semibold">Review</h3>
        <ul className="divide-y">{s.questions.map((a) => <ReviewItem key={a.question_id} s={s} a={a} />)}</ul>
      </Card>
    </div>
  );
}

/* ------------------------------------------------------------------ page */

export function SessionPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const q = usePracticeSession(id);
  if (q.isPending) return <CardSkeleton rows={6} />;
  if (q.isError) {
    if (q.error instanceof ApiError && q.error.status === 404) {
      return (
        <Card><EmptyState icon={ListChecks} title="Session not found" description="It may have been removed, or it belongs to another account."
          action={<Button onClick={() => navigate("/interview/practice")}>Start a new session</Button>} /></Card>
      );
    }
    return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  }
  const s = q.data;
  if (s.status !== "in_progress") return <SessionResults s={s} />;
  if (s.kind === "flashcards") return <FlashcardRunner s={s} />;
  if (s.kind === "mock_interview") return <MockRunner s={s} />;
  return <QuizRunner s={s} fetchedAt={q.dataUpdatedAt} />;
}

