import { ExternalLink, Gauge, Info, ListChecks, Route, Target, TrendingUp } from "lucide-react";
import { Link, useSearchParams } from "react-router";
import { CardSkeleton, EmptyState, ErrorState, InfoTip, PageHeader } from "@/components/common";
import { LevelBadge, SeverityBadge } from "@/components/learning/shared";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/input";
import { Progress, Tooltip } from "@/components/ui/misc";
import { useInterviewAnalytics } from "@/hooks/interview";
import { useGaps, useGoals } from "@/hooks/learning";
import { assessmentBySkill, TOPIC_STATUS_LABEL, TOPIC_STATUS_VARIANT, type SkillAssessment } from "@/lib/interview";
import type { GapRow } from "@/services/learningTypes";

export function SkillsAssessmentPage() {
  const [params, setParams] = useSearchParams();
  const goalId = params.get("goal") ?? undefined;
  const goals = useGoals();
  const gaps = useGaps(goalId);
  const hasGoals = (goals.data?.length ?? 0) > 0;
  const interview = useInterviewAnalytics();
  const assessed = assessmentBySkill(interview.data?.topics ?? []);

  return (
    <>
      <PageHeader title="Skills assessment"
        description="Your profile levels compared with what your career goals need, prioritised by gap size, goal priority and job demand."
        actions={
          <div className="flex items-center gap-2">
            <NativeSelect aria-label="Career goal" value={goalId ?? ""} onChange={(e) => setParams(e.target.value ? { goal: e.target.value } : {}, { replace: true })} className="w-56">
              <option value="">All active goals</option>
              {goals.data?.map((g) => <option key={g.id} value={g.id}>{g.title}</option>)}
            </NativeSelect>
            <Button variant="outline" asChild><Link to="/profile?tab=skills">Update my levels</Link></Button>
          </div>
        } />
      {gaps.isPending && <div className="space-y-4"><CardSkeleton rows={2} /><CardSkeleton rows={8} /></div>}
      {gaps.isError && <ErrorState error={gaps.error} onRetry={() => gaps.refetch()} />}
      {gaps.data && !hasGoals && (
        <Card><EmptyState icon={Target} title="Set a career goal first" description="Gap analysis compares your profile with the skills a target role needs."
          action={<Button asChild><Link to="/goals">Add a career goal</Link></Button>} /></Card>
      )}
      {gaps.data && hasGoals && gaps.data.rows.length === 0 && (
        <Card><EmptyState icon={ListChecks} title="No skill requirements yet" description="Add required skills to your goal to see gaps."
          action={<Button asChild variant="outline"><Link to="/goals">Edit goals</Link></Button>} /></Card>
      )}
      {gaps.data && gaps.data.rows.length > 0 && (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Required skills at target" value={`${gaps.data.coverage.percent}%`} sub={`${gaps.data.coverage.required_met} of ${gaps.data.coverage.required_total}`}
              tip="A skills-coverage figure from your own profile levels, not a hiring prediction." progress={gaps.data.coverage.percent} />
            <Stat label="High gaps" value={String(gaps.data.coverage.high_gaps)} sub="Required skills not in your profile at all" />
            <Stat label="Skills tracked" value={String(gaps.data.rows.length)} sub="Across the selected goals" />
            <Stat label="Jobs analysed" value={String(gaps.data.jobs_analyzed)} sub={gaps.data.jobs_analyzed ? "Used as market demand" : "Demand signal arrives with JobPilot"} />
          </div>
          <Card className="overflow-hidden">
            <CardHeader><CardTitle>Gap analysis</CardTitle><CardDescription>Highest priority first. Hover a score to see exactly how it was calculated.</CardDescription></CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[860px] text-sm">
                <thead className="border-y bg-muted/40 text-left text-xs text-muted-foreground">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Skill</th><th className="px-3 py-2.5 font-medium">Your level</th><th className="px-3 py-2.5 font-medium">Target</th>
                    <th className="px-3 py-2.5 font-medium">Gap</th><th className="px-3 py-2.5 font-medium">Priority</th><th className="px-3 py-2.5 font-medium">Demand</th>
                    <th className="px-3 py-2.5 font-medium">Learning</th><th className="px-3 py-2.5 font-medium">Assessment</th>
                  </tr>
                </thead>
                <tbody className="divide-y">{gaps.data.rows.map((r) => <GapTableRow key={r.skill_id} row={r} assessment={assessed.get(r.skill_id)} />)}</tbody>
              </table>
            </div>
          </Card>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><TrendingUp className="size-4 text-muted-foreground" aria-hidden /> Market signals</CardTitle>
                <CardDescription>Skills often asked for in your collected jobs that none of your goals list</CardDescription></CardHeader>
              <CardContent>
                {gaps.data.market_signals.length === 0 ? <p className="text-sm text-muted-foreground">No signals yet. They appear once JobPilot analyses job descriptions.</p> : (
                  <ul className="divide-y">{gaps.data.market_signals.map((m) => (
                    <li key={m.skill_id} className="flex items-center justify-between gap-2 py-2 text-sm"><span>{m.skill_name}</span>
                      <span className="flex items-center gap-2"><LevelBadge level={m.current_level} /><span className="text-xs tabular-nums text-muted-foreground">{m.jobs} jobs</span></span></li>
                  ))}</ul>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><Info className="size-4 text-muted-foreground" aria-hidden /> How this works</CardTitle></CardHeader>
              <CardContent><ul className="list-disc space-y-1.5 pl-5 text-sm text-foreground/85">{gaps.data.notes.map((n) => <li key={n}>{n}</li>)}</ul></CardContent>
            </Card>
          </div>
        </div>
      )}
    </>
  );
}

function Stat({ label, value, sub, tip, progress }: { label: string; value: string; sub: string; tip?: string; progress?: number }) {
  return (
    <Card className="p-4">
      <p className="flex items-center gap-1 text-xs text-muted-foreground">{label}{tip && <InfoTip>{tip}</InfoTip>}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
      {progress !== undefined && <Progress value={progress} className="my-1.5" label={label} />}
      <p className="text-xs text-muted-foreground">{sub}</p>
    </Card>
  );
}

function GapTableRow({ row, assessment }: { row: GapRow; assessment?: SkillAssessment }) {
  return (
    <tr className="align-top">
      <td className="px-4 py-3">
        <p className="font-medium">{row.skill_name}</p>
        <p className="text-xs text-muted-foreground">{row.importance === "required" ? "Required" : "Optional"} · {row.goals.join(", ")}</p>
      </td>
      <td className="px-3 py-3"><LevelBadge level={row.current_level} /></td>
      <td className="px-3 py-3"><LevelBadge level={row.required_level} /></td>
      <td className="px-3 py-3"><SeverityBadge severity={row.severity} /></td>
      <td className="px-3 py-3">
        <Tooltip content={<ul className="space-y-0.5">{row.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}>
          <span className="inline-flex cursor-help items-center gap-1 tabular-nums"><Gauge className="size-3.5 text-muted-foreground" aria-hidden />{row.priority_score}</span>
        </Tooltip>
      </td>
      <td className="px-3 py-3 text-xs tabular-nums text-muted-foreground">{row.demand_jobs ? `${row.demand_jobs} jobs` : "—"}</td>
      <td className="max-w-72 px-3 py-3">
        {row.gap === 0 ? <span className="text-xs text-muted-foreground">Nothing needed</span> : (
          <div className="space-y-1 text-xs">
            {row.open_tasks.map((t) => (
              <Link key={t.id} to={`/roadmaps/${t.roadmap_id}`} className="flex items-start gap-1 hover:underline"><Route className="mt-0.5 size-3 shrink-0 text-muted-foreground" aria-hidden /><span className="line-clamp-1">{t.title}</span></Link>
            ))}
            {row.resources.map((r) => (
              <a key={r.id} href={r.url} target="_blank" rel="noopener noreferrer" className="flex items-start gap-1 text-primary hover:underline">
                <ExternalLink className="mt-0.5 size-3 shrink-0" aria-hidden /><span className="line-clamp-1">{r.title}</span>
              </a>
            ))}
            {!row.open_tasks.length && !row.resources.length && (
              <Link to={`/learning-hub`} className="text-muted-foreground hover:underline">No resources yet: find some in the Learning Hub</Link>
            )}
            {row.completed_tasks > 0 && <p className="text-muted-foreground">{row.completed_tasks} roadmap task{row.completed_tasks === 1 ? "" : "s"} done</p>}
          </div>
        )}
      </td>
      <td className="px-3 py-3">
        {/* Read-only: quiz results are shown for context and never change the level in your profile. */}
        {assessment && assessment.attempted > 0 ? (
          <Tooltip content={`${assessment.correct}/${assessment.attempted} correct in submitted quizzes and assessments on ${assessment.topics.join(", ")}. Shown for context only; your proficiency only changes when you edit it.`}>
            <Link to="/interview/insights" className="inline-flex"><Badge variant={TOPIC_STATUS_VARIANT[assessment.status]}>{TOPIC_STATUS_LABEL[assessment.status]} · {assessment.accuracy}%</Badge></Link>
          </Tooltip>
        ) : (
          <Tooltip content="No submitted quiz or assessment answers for this skill yet."><Link to="/interview/practice?kind=quiz" className="inline-flex"><Badge variant="outline">Not assessed</Badge></Link></Tooltip>
        )}
      </td>
    </tr>
  );
}
