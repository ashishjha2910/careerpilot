import { BookOpen, Briefcase, ExternalLink, Flag, FolderKanban, Gauge, MessagesSquare, Play, Route, Target } from "lucide-react";
import { Link } from "react-router";
import { CardSkeleton, EmptyState, ErrorState, InfoTip } from "@/components/common";
import { DailyMinutesChart } from "@/components/common/charts";
import { LevelBadge, SeverityBadge, TodayPanel } from "@/components/learning/shared";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/misc";
import { useLearningDashboard } from "@/hooks/learning";
import { formatDate, humanize } from "@/lib/format";
import { minutesLabel } from "@/lib/learning";

export function LearningOverview() {
  const d = useLearningDashboard();
  if (d.isPending) return <div className="grid gap-4 lg:grid-cols-3"><CardSkeleton rows={3} /><CardSkeleton rows={3} /><CardSkeleton rows={3} /></div>;
  if (d.isError) return <ErrorState error={d.error} onRetry={() => d.refetch()} />;
  const data = d.data;
  const activeRoadmap = data.roadmaps.find((r) => r.status === "active");
  const weekMinutes = data.weekly_activity.reduce((s, x) => s + x.minutes, 0);

  const quick = [
    { label: "Start learning", to: "/roadmaps", icon: Play },
    { label: "Continue roadmap", to: activeRoadmap ? `/roadmaps/${activeRoadmap.id}` : "/roadmaps", icon: Route },
    { label: "Check skill gaps", to: "/skills", icon: Gauge },
    { label: "Add project", to: "/projects?new=project", icon: FolderKanban },
    { label: "Explore jobs", to: "/jobs", icon: Briefcase },
    { label: "Interview prep", to: "/interview", icon: MessagesSquare },
  ];

  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-[1fr_1fr_1.2fr]">
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><Target className="size-4 text-muted-foreground" aria-hidden /> Primary goal</CardTitle></CardHeader>
          <CardContent>
            {data.primary_goal ? (
              <div className="space-y-2">
                <p className="text-lg font-semibold">{data.primary_goal.title}</p>
                <div className="flex items-center justify-between text-xs text-muted-foreground">
                  <span className="flex items-center gap-1">Required skills at target <InfoTip>From your own profile levels. Not a hiring prediction.</InfoTip></span>
                  <span className="tabular-nums">{data.primary_goal.coverage.required_met}/{data.primary_goal.coverage.required_total}</span>
                </div>
                <Progress value={data.primary_goal.coverage.percent} label="Primary goal skill coverage" />
                {data.primary_goal.target_date && <p className="text-xs text-muted-foreground">Target {formatDate(data.primary_goal.target_date)}</p>}
              </div>
            ) : (
              <EmptyState compact icon={Target} title="No career goal yet" description="Pick a target role to unlock gap analysis and roadmaps."
                action={<Button asChild size="sm"><Link to="/goals">Set a goal</Link></Button>} />
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Roadmap progress</CardTitle>
            <CardDescription>{minutesLabel(weekMinutes)} recorded in the last 7 days</CardDescription>
          </CardHeader>
          <CardContent>
            {data.roadmaps.length === 0 ? (
              <EmptyState compact icon={Route} title="No active roadmap" action={<Button asChild size="sm" variant="outline"><Link to="/roadmaps">Create one</Link></Button>} />
            ) : (
              <ul className="space-y-3">
                {data.roadmaps.slice(0, 3).map((r) => (
                  <li key={r.id}>
                    <Link to={`/roadmaps/${r.id}`} className="block space-y-1 hover:opacity-80">
                      <div className="flex items-center justify-between gap-2 text-sm">
                        <span className="truncate font-medium">{r.title}</span>
                        <span className="shrink-0 tabular-nums text-xs text-muted-foreground">{r.progress.percent}%</span>
                      </div>
                      <Progress value={r.progress.percent} label={`${r.title} progress`} />
                      <p className="text-xs text-muted-foreground">
                        {r.status === "paused" ? "Paused" : r.estimated_completion ? `Est. finish ${formatDate(r.estimated_completion)}` : "—"} · {minutesLabel(r.spent_minutes)} recorded
                      </p>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Quick actions</CardTitle></CardHeader>
          <CardContent className="grid grid-cols-2 gap-2">
            {quick.map((q) => (
              <Button key={q.label} asChild variant="outline" className="justify-start"><Link to={q.to}><q.icon /> {q.label}</Link></Button>
            ))}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <TodayPanel compact />
        <Card>
          <CardHeader><CardTitle>Weekly study activity</CardTitle><CardDescription>Minutes you recorded per day</CardDescription></CardHeader>
          <CardContent>
            {weekMinutes === 0 ? <p className="flex h-[160px] items-center justify-center rounded-lg border border-dashed text-sm text-muted-foreground">No study time logged this week.</p>
              : <DailyMinutesChart data={data.weekly_activity} />}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Top skill gaps</CardTitle><CardDescription>{data.primary_goal ? `For ${data.primary_goal.title}` : "Across active goals"}</CardDescription></CardHeader>
          <CardContent>
            {data.top_gaps.length === 0 ? <p className="text-sm text-muted-foreground">{data.has_goals ? "No gaps: your profile meets the targets." : "Add a goal to see gaps."}</p> : (
              <ul className="divide-y">
                {data.top_gaps.map((g) => (
                  <li key={g.skill_id} className="flex items-center gap-2 py-2">
                    <span className="min-w-0 flex-1 truncate text-sm">{g.skill_name}</span>
                    <LevelBadge level={g.current_level} />
                    <SeverityBadge severity={g.severity} />
                  </li>
                ))}
              </ul>
            )}
            <Button asChild variant="link" size="sm" className="mt-2 h-auto p-0"><Link to="/skills">Full assessment →</Link></Button>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Upcoming milestones</CardTitle><CardDescription>Estimated dates</CardDescription></CardHeader>
          <CardContent>
            {data.upcoming_milestones.length === 0 ? <p className="text-sm text-muted-foreground">Milestones from active roadmaps appear here.</p> : (
              <ul className="space-y-2">
                {data.upcoming_milestones.map((m) => (
                  <li key={m.task_id} className="flex items-start gap-2 text-sm">
                    <Flag className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
                    <Link to={`/roadmaps/${m.roadmap_id}`} className="min-w-0 flex-1 hover:underline"><span className="line-clamp-2">{m.title}</span></Link>
                    <span className="shrink-0 text-xs tabular-nums text-muted-foreground">{formatDate(m.estimated_date, { day: "numeric", month: "short" })}</span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Recommended resources</CardTitle><CardDescription>From your library, for your top gaps</CardDescription></CardHeader>
          <CardContent>
            {data.recommended_resources.length === 0 ? (
              <EmptyState compact icon={BookOpen} title="Nothing to recommend yet" description="Save resources for the skills in your goals."
                action={<Button asChild size="sm" variant="outline"><Link to="/learning-hub">Open Learning Hub</Link></Button>} />
            ) : (
              <ul className="space-y-2">
                {data.recommended_resources.map((r) => (
                  <li key={r.id} className="text-sm">
                    <a href={r.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-start gap-1 text-primary hover:underline">
                      <ExternalLink className="mt-0.5 size-3 shrink-0" aria-hidden /><span className="line-clamp-1">{r.title}</span>
                    </a>
                    <p className="text-xs text-muted-foreground">{r.skill_name} · {humanize(r.status)}</p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
