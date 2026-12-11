import { BookOpen, CheckCircle2, History, Info, ListChecks, Map as MapIcon, Target, XCircle } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { CardSkeleton, EmptyState, ErrorState } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/input";
import { useAttempts, useInterviewAnalytics, useSessions } from "@/hooks/interview";
import { formatDate, timeAgo } from "@/lib/format";
import { KIND_LABEL, percentLabel, RATING_LABEL, STATUS_LABEL, TOPIC_STATUS_LABEL, TOPIC_STATUS_VARIANT } from "@/lib/interview";
import { isSafeUrl } from "@/lib/portfolio";
import { cn } from "@/lib/utils";
import type { AttemptFilters, SessionFilters, SessionKind, SessionStatus, TopicAnalysis } from "@/services/interviewTypes";
import { SessionRow } from "./InterviewHome";

const PAGE = 20;
const KINDS: SessionKind[] = ["flashcards", "quiz", "assessment", "mock_interview"];

function Pager({ offset, total, onChange }: { offset: number; total: number; onChange: (o: number) => void }) {
  if (total <= PAGE) return null;
  return (
    <nav className="flex items-center justify-between border-t py-2 text-sm text-muted-foreground" aria-label="Pagination">
      <span>{offset + 1}–{Math.min(offset + PAGE, total)} of {total}</span>
      <div className="flex gap-2">
        <Button size="sm" variant="outline" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - PAGE))}>Previous</Button>
        <Button size="sm" variant="outline" disabled={offset + PAGE >= total} onClick={() => onChange(offset + PAGE)}>Next</Button>
      </div>
    </nav>
  );
}

/* ------------------------------------------------------------------ history */

export function HistoryPage() {
  const [view, setView] = useState<"sessions" | "questions">("sessions");
  const [sf, setSf] = useState<SessionFilters>({});
  const [af, setAf] = useState<AttemptFilters>({});
  const [offset, setOffset] = useState(0);
  const sessions = useSessions({ ...sf, limit: PAGE, offset });
  const attempts = useAttempts({ ...af, limit: PAGE, offset });
  const switchTo = (v: typeof view) => { setView(v); setOffset(0); };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="inline-flex rounded-md border p-0.5" role="group" aria-label="History view">
          {(["sessions", "questions"] as const).map((v) => (
            <button key={v} type="button" aria-pressed={view === v} onClick={() => switchTo(v)}
              className={cn("rounded px-3 py-1 text-sm", view === v ? "bg-accent font-medium text-accent-foreground" : "text-muted-foreground hover:text-foreground")}>
              {v === "sessions" ? "Sessions" : "Questions"}
            </button>
          ))}
        </div>
        <NativeSelect aria-label="Practice mode" className="w-44" value={(view === "sessions" ? sf.kind : af.kind) ?? ""}
          onChange={(e) => {
            const kind = (e.target.value || undefined) as SessionKind | undefined;
            if (view === "sessions") setSf((f) => ({ ...f, kind }));
            else setAf((f) => ({ ...f, kind }));
            setOffset(0);
          }}>
          <option value="">All modes</option>
          {KINDS.map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}
        </NativeSelect>
        {view === "sessions" ? (
          <NativeSelect aria-label="Session status" className="w-40" value={sf.status ?? ""}
            onChange={(e) => { setSf((f) => ({ ...f, status: (e.target.value || undefined) as SessionStatus | undefined })); setOffset(0); }}>
            <option value="">Any status</option>
            {(Object.keys(STATUS_LABEL) as SessionStatus[]).map((st) => <option key={st} value={st}>{STATUS_LABEL[st]}</option>)}
          </NativeSelect>
        ) : (
          <NativeSelect aria-label="Result" className="w-44" value={af.result ?? ""}
            onChange={(e) => { setAf((f) => ({ ...f, result: (e.target.value || undefined) as AttemptFilters["result"] })); setOffset(0); }}>
            <option value="">Any result</option><option value="correct">Correct</option><option value="incorrect">Incorrect</option>
            <option value="needs_practice">Needs practice</option>
          </NativeSelect>
        )}
      </div>

      {view === "sessions" && (
        <Card className="px-4">
          {sessions.isPending && <CardSkeleton className="my-4 border-0 shadow-none" />}
          {sessions.isError && <ErrorState className="my-4" error={sessions.error} onRetry={() => sessions.refetch()} />}
          {sessions.data && sessions.data.total === 0 && (
            <EmptyState icon={History} title="No sessions yet" description="Finished and in-progress practice sessions appear here."
              action={<Button asChild><Link to="/interview/practice">Start practising</Link></Button>} />
          )}
          {sessions.data && sessions.data.items.length > 0 && (
            <>
              <ul className="divide-y">{sessions.data.items.map((s) => <SessionRow key={s.id} s={s} />)}</ul>
              <Pager offset={offset} total={sessions.data.total} onChange={setOffset} />
            </>
          )}
        </Card>
      )}

      {view === "questions" && (
        <Card className="px-4">
          {attempts.isPending && <CardSkeleton className="my-4 border-0 shadow-none" />}
          {attempts.isError && <ErrorState className="my-4" error={attempts.error} onRetry={() => attempts.refetch()} />}
          {attempts.data && attempts.data.total === 0 && (
            <EmptyState icon={ListChecks} title="No answers recorded" description="Quiz answers appear after you submit; flashcard and mock answers as soon as you mark them." />
          )}
          {attempts.data && attempts.data.items.length > 0 && (
            <>
              <ul className="divide-y">
                {attempts.data.items.map((a) => (
                  <li key={`${a.session_id}-${a.question_id}`} className="flex items-start gap-3 py-2.5">
                    {a.is_correct === true && <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-label="Correct" />}
                    {a.is_correct === false && <XCircle className="mt-0.5 size-4 shrink-0 text-destructive" aria-label={a.answered ? "Incorrect" : "Not answered"} />}
                    {a.is_correct === null && <span className="mt-0.5 size-4 shrink-0" aria-hidden />}
                    <div className="min-w-0 flex-1">
                      <Link to={`/interview/questions/${a.question_id}`} className="line-clamp-2 text-sm hover:underline">{a.question}</Link>
                      <p className="text-xs text-muted-foreground">{a.topic} · {KIND_LABEL[a.session_kind]} · {timeAgo(a.practiced_at)}</p>
                    </div>
                    {a.self_rating && <Badge variant="outline">{RATING_LABEL[a.self_rating]}</Badge>}
                    <Link to={`/interview/sessions/${a.session_id}`} className="shrink-0 text-xs text-primary hover:underline">Session</Link>
                  </li>
                ))}
              </ul>
              <Pager offset={offset} total={attempts.data.total} onChange={setOffset} />
            </>
          )}
        </Card>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ weak topics */

function TopicCard({ t }: { t: TopicAnalysis }) {
  const quiz = `/interview/practice?kind=quiz&topic=${encodeURIComponent(t.topic)}`;
  const cards = `/interview/practice?kind=flashcards&topic=${encodeURIComponent(t.topic)}`;
  return (
    <Card className="space-y-3 p-4" aria-label={`Topic: ${t.topic}`}>
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <h3 className="font-medium">{t.topic}</h3>
          <p className="text-xs text-muted-foreground">{t.category}{t.last_practiced_at ? ` · practised ${timeAgo(t.last_practiced_at)}` : ""}</p>
        </div>
        <Badge variant={TOPIC_STATUS_VARIANT[t.status]}>{TOPIC_STATUS_LABEL[t.status]}</Badge>
      </div>
      <dl className="grid grid-cols-3 gap-2 text-xs">
        <div><dt className="text-muted-foreground">Accuracy</dt><dd className="text-base font-semibold tabular-nums">{percentLabel(t.accuracy)}</dd></div>
        <div><dt className="text-muted-foreground">Graded answers</dt><dd className="text-base font-semibold tabular-nums">{t.correct}/{t.attempted}</dd></div>
        <div><dt className="text-muted-foreground">Recent ({t.recent_attempted})</dt><dd className="text-base font-semibold tabular-nums">{percentLabel(t.recent_accuracy)}</dd></div>
      </dl>
      <p className="text-xs text-muted-foreground">{t.reason}
        {t.flashcards_needs_practice + t.mock_needs_practice > 0 &&
          ` You marked ${t.flashcards_needs_practice + t.mock_needs_practice} question${t.flashcards_needs_practice + t.mock_needs_practice === 1 ? "" : "s"} for more practice.`}</p>
      {(t.roadmap_tasks.length > 0 || t.resources.length > 0) && (
        <div className="space-y-1 rounded-md bg-muted/40 p-3 text-xs">
          <p className="font-medium">Revisit{t.skill ? ` (linked skill: ${t.skill.name})` : ""}</p>
          <ul className="space-y-1">
            {t.roadmap_tasks.map((task) => (
              <li key={task.id} className="flex items-center gap-1.5"><MapIcon className="size-3 text-primary" aria-hidden />
                <Link to={`/roadmaps/${task.path_id}`} className="hover:underline">{task.title}</Link>
                <span className="text-muted-foreground">· {task.path_title}</span></li>
            ))}
            {t.resources.filter((r) => isSafeUrl(r.url)).map((r) => (
              <li key={r.id} className="flex items-center gap-1.5"><BookOpen className="size-3 text-primary" aria-hidden />
                <a href={r.url} target="_blank" rel="noopener noreferrer" className="hover:underline">{r.title}</a></li>
            ))}
          </ul>
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        <Button asChild size="sm" variant="outline"><Link to={cards}>Flashcards</Link></Button>
        <Button asChild size="sm" variant="outline"><Link to={quiz}>Quiz</Link></Button>
      </div>
    </Card>
  );
}

export function WeakTopicsPage() {
  const a = useInterviewAnalytics();
  if (a.isPending) return <CardSkeleton rows={6} />;
  if (a.isError) return <ErrorState error={a.error} onRetry={() => a.refetch()} />;
  const { topics, thresholds: th, untested_topics: untested, trend } = a.data;
  const focus = topics.filter((t) => t.status === "weak" || t.status === "needs_revision");
  const rest = topics.filter((t) => !focus.includes(t));

  return (
    <div className="space-y-5">
      <Card className="flex gap-3 p-4 text-sm">
        <Info className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
        <div className="space-y-1 text-muted-foreground">
          <p>Based only on your submitted quizzes and assessments. A topic is labelled after <strong className="text-foreground">{th.min_attempts}</strong> graded answers:
            below {th.weak_below}% is weak, below {th.revise_below}% needs revision, {th.strong_from}%+ is strong. A recent drop of 15 points or more
            (last {th.recent_window} answers) also flags revision.</p>
          <p>This never changes your skill levels, goals, roadmap progress or job matches. Update proficiency yourself on <Link to="/skills" className="text-primary hover:underline">Skills Assessment</Link> if you want to.</p>
        </div>
      </Card>

      {trend.length > 1 && (
        <Card className="p-4">
          <h2 className="mb-3 text-sm font-semibold">Last {trend.length} scored sessions</h2>
          <ol className="flex h-24 items-end gap-1.5" aria-label="Recent quiz and assessment scores">
            {trend.map((p) => (
              <li key={p.session_id} className="flex flex-1 flex-col items-center gap-1">
                <Link to={`/interview/sessions/${p.session_id}`} title={`${KIND_LABEL[p.kind]} · ${formatDate(p.finished_at)} · ${percentLabel(p.percentage)}`}
                  className="w-full max-w-8 rounded-t bg-primary/70 hover:bg-primary" style={{ height: `${Math.max(4, p.percentage ?? 0)}%` }}>
                  <span className="sr-only">{KIND_LABEL[p.kind]} on {formatDate(p.finished_at)}: {percentLabel(p.percentage)}</span>
                </Link>
              </li>
            ))}
          </ol>
        </Card>
      )}

      {topics.length === 0 ? (
        <Card><EmptyState icon={Target} title="No practice data yet"
          description={`Submit a quiz or assessment to start building topic statistics. Each topic needs ${th.min_attempts} graded answers before it's judged.`}
          action={<Button asChild><Link to="/interview/practice?kind=quiz">Take a quiz</Link></Button>} /></Card>
      ) : (
        <>
          <section aria-labelledby="focus-heading" className="space-y-2">
            <h2 id="focus-heading" className="text-sm font-semibold">Focus on these ({focus.length})</h2>
            {focus.length === 0
              ? <p className="text-sm text-muted-foreground">Nothing below the revision threshold right now.</p>
              : <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{focus.map((t) => <TopicCard key={`${t.category}-${t.topic}`} t={t} />)}</div>}
          </section>
          {rest.length > 0 && (
            <section aria-labelledby="other-heading" className="space-y-2">
              <h2 id="other-heading" className="text-sm font-semibold">Other practised topics ({rest.length})</h2>
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{rest.map((t) => <TopicCard key={`${t.category}-${t.topic}`} t={t} />)}</div>
            </section>
          )}
        </>
      )}

      {untested.length > 0 && (
        <Card className="p-4">
          <h2 className="mb-2 text-sm font-semibold">Not practised yet ({untested.length})</h2>
          <div className="flex flex-wrap gap-1.5">
            {untested.map((t) => (
              <Link key={t} to={`/interview/practice?kind=flashcards&topic=${encodeURIComponent(t)}`}
                className="rounded-full border px-2.5 py-0.5 text-xs text-muted-foreground hover:border-primary hover:text-foreground">{t}</Link>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
