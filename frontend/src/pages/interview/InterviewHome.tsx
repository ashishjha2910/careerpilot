import { BookOpenCheck, Clock, Layers, ListChecks, MessagesSquare, Mic, Play, Target, Timer } from "lucide-react";
import { Link, NavLink, Outlet } from "react-router";
import { CardSkeleton, EmptyState, ErrorState, PageHeader } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useInterviewAnalytics, useSessions } from "@/hooks/interview";
import { timeAgo } from "@/lib/format";
import { formatClock, KIND_LABEL, MOCK_LABEL, percentLabel, scoreVariant, STATUS_LABEL, STATUS_VARIANT, TOPIC_STATUS_LABEL, TOPIC_STATUS_VARIANT } from "@/lib/interview";
import { cn } from "@/lib/utils";
import type { SessionKind, SessionListItem } from "@/services/interviewTypes";

const TABS = [
  { to: "/interview", label: "Overview", end: true },
  { to: "/interview/questions", label: "Question bank" },
  { to: "/interview/practice", label: "Practice" },
  { to: "/interview/history", label: "History" },
  { to: "/interview/insights", label: "Weak topics" },
];

export function InterviewLayout() {
  return (
    <>
      <PageHeader title="Interview Preparation" description="Practise with a curated question bank. Scores are computed on the server and are practice feedback, not hiring predictions." />
      <nav aria-label="Interview preparation sections" className="-mx-1 mb-5 flex gap-1 overflow-x-auto border-b px-1">
        {TABS.map((t) => (
          <NavLink key={t.to} to={t.to} end={t.end}
            className={({ isActive }) => cn("whitespace-nowrap border-b-2 px-3 py-2 text-sm transition-colors",
              isActive ? "border-primary font-medium text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}>
            {t.label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </>
  );
}

const MODES: { kind: SessionKind; icon: typeof Layers; blurb: string }[] = [
  { kind: "flashcards", icon: Layers, blurb: "Question first, reveal the answer, mark Known or Needs practice." },
  { kind: "quiz", icon: ListChecks, blurb: "Multiple choice, scored on the server with explanations afterwards." },
  { kind: "assessment", icon: Timer, blurb: "A quiz with a server-enforced time limit." },
  { kind: "mock_interview", icon: Mic, blurb: "One question at a time: write your answer, then compare and rate yourself." },
];

export function sessionTitle(s: Pick<SessionListItem, "kind" | "mock_type">) {
  return s.kind === "mock_interview" && s.mock_type ? `Mock interview · ${MOCK_LABEL[s.mock_type]}` : KIND_LABEL[s.kind];
}

export function SessionRow({ s }: { s: SessionListItem }) {
  const left = s.status === "in_progress" && s.deadline_at ? Math.max(0, (Date.parse(s.deadline_at) - Date.now()) / 1000) : null;
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5">
      <div className="min-w-0 flex-1">
        <Link to={`/interview/sessions/${s.id}`} className="font-medium hover:underline">{sessionTitle(s)}</Link>
        <p className="truncate text-xs text-muted-foreground">
          {s.topics.slice(0, 3).join(", ")}{s.topics.length > 3 ? ` +${s.topics.length - 3}` : ""} · {s.answered}/{s.question_count} answered · {timeAgo(s.finished_at ?? s.started_at)}
        </p>
      </div>
      {left !== null && <span className="inline-flex items-center gap-1 text-xs text-muted-foreground"><Clock className="size-3" aria-hidden /> {formatClock(left)} left</span>}
      {s.score_total !== null && <Badge variant={scoreVariant(s.percentage)}>{s.score_correct}/{s.score_total} · {percentLabel(s.percentage)}</Badge>}
      <Badge variant={STATUS_VARIANT[s.status]}>{STATUS_LABEL[s.status]}</Badge>
    </li>
  );
}

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <Card className="p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 text-xl font-semibold tabular-nums">{value}</p>
      {hint && <p className="truncate text-[0.7rem] text-muted-foreground">{hint}</p>}
    </Card>
  );
}

export function InterviewDashboard() {
  const a = useInterviewAnalytics();
  const recent = useSessions({ limit: 5 });

  return (
    <div className="space-y-5">
      <section aria-label="Start practising" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {MODES.map(({ kind, icon: Icon, blurb }) => (
          <Card key={kind} className="flex flex-col gap-2 p-4">
            <div className="flex items-center gap-2 font-medium"><Icon className="size-4 text-primary" aria-hidden /> {KIND_LABEL[kind]}</div>
            <p className="flex-1 text-xs text-muted-foreground">{blurb}</p>
            <Button asChild size="sm" variant="outline" className="self-start"><Link to={`/interview/practice?kind=${kind}`}><Play /> Start</Link></Button>
          </Card>
        ))}
      </section>

      {a.isPending && <CardSkeleton rows={4} />}
      {a.isError && <ErrorState error={a.error} onRetry={() => a.refetch()} />}
      {a.data && (
        <>
          {a.data.active_sessions.length > 0 && (
            <Card className="p-4">
              <h2 className="mb-1 flex items-center gap-2 text-sm font-semibold"><Play className="size-4 text-primary" aria-hidden /> Continue where you left off</h2>
              <ul className="divide-y">{a.data.active_sessions.map((s) => <SessionRow key={s.id} s={s} />)}</ul>
            </Card>
          )}
          <section aria-label="Practice summary" className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Questions practised" value={a.data.totals.questions_practised} hint={`of ${a.data.totals.catalogue_questions} in the bank`} />
            <Stat label="Quiz accuracy" value={percentLabel(a.data.totals.accuracy)} hint={`${a.data.totals.correct_answers}/${a.data.totals.graded_answers} graded answers`} />
            <Stat label="Sessions finished" value={a.data.totals.sessions_completed} hint={`${a.data.totals.flashcards_reviewed} flashcard reviews`} />
            <Stat label="Practice days" value={a.data.totals.practice_days_last_30} hint="in the last 30 days" />
          </section>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="p-4">
              <div className="mb-2 flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-sm font-semibold"><Target className="size-4 text-primary" aria-hidden /> Topics to focus on</h2>
                <Link to="/interview/insights" className="text-xs text-primary hover:underline">All topics</Link>
              </div>
              {a.data.topics.filter((t) => t.status === "weak" || t.status === "needs_revision").length === 0 ? (
                <EmptyState compact icon={BookOpenCheck} title="No weak topics identified"
                  description={a.data.totals.graded_answers < a.data.thresholds.min_attempts
                    ? `Topics are judged after ${a.data.thresholds.min_attempts} graded answers. Take a quiz to start building data.`
                    : "Nothing below the revision threshold right now."} />
              ) : (
                <ul className="divide-y">
                  {a.data.topics.filter((t) => t.status === "weak" || t.status === "needs_revision").slice(0, 4).map((t) => (
                    <li key={`${t.category}-${t.topic}`} className="flex items-center gap-2 py-2 text-sm">
                      <span className="flex-1 truncate">{t.topic}<span className="text-xs text-muted-foreground"> · {t.category}</span></span>
                      <span className="text-xs tabular-nums text-muted-foreground">{percentLabel(t.accuracy)} of {t.attempted}</span>
                      <Badge variant={TOPIC_STATUS_VARIANT[t.status]}>{TOPIC_STATUS_LABEL[t.status]}</Badge>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card className="p-4">
              <div className="mb-1 flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-sm font-semibold"><MessagesSquare className="size-4 text-primary" aria-hidden /> Recent sessions</h2>
                <Link to="/interview/history" className="text-xs text-primary hover:underline">History</Link>
              </div>
              {recent.data && recent.data.items.length === 0 && (
                <EmptyState compact icon={ListChecks} title="No practice yet" description="Start with a short quiz or a few flashcards." />
              )}
              {recent.data && recent.data.items.length > 0 && <ul className="divide-y">{recent.data.items.map((s) => <SessionRow key={s.id} s={s} />)}</ul>}
              {recent.isError && <ErrorState error={recent.error} onRetry={() => recent.refetch()} />}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
