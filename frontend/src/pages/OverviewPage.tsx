import {
  BarChart3,
  Briefcase,
  CalendarClock,
  CheckCircle2,
  Circle,
  ClipboardCheck,
  FileText,
  Inbox,
  Mail,
  Send,
  Sparkles,
  Star,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { CardSkeleton, EmptyState, ErrorState, InfoTip, PageHeader, ScorePill } from "@/components/common";
import { DistributionChart, statusLabel, TrendChart, WeeklyChart } from "@/components/common/charts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress, Skeleton } from "@/components/ui/misc";
import { useAuth } from "@/context/AuthContext";
import { useDashboard, useProfile } from "@/hooks/queries";
import { timeAgo } from "@/lib/format";
import type { DashboardSummary, RecentJob } from "@/services/types";
import { LearningOverview } from "./LearningOverview";

const STATS: { key: keyof DashboardSummary["stats"]; label: string; icon: LucideIcon; tip: string }[] = [
  { key: "total_jobs", label: "Jobs discovered", icon: Briefcase, tip: "All jobs collected from Gmail alerts, imports and career pages." },
  { key: "new_jobs_today", label: "New today", icon: Sparkles, tip: "Jobs discovered since midnight in your timezone." },
  { key: "strong_matches", label: "Strong matches", icon: Star, tip: "Jobs scoring 85 or more. This is a prioritisation aid, not a prediction of selection." },
  { key: "awaiting_review", label: "Awaiting review", icon: Inbox, tip: "Recommended jobs, ready resumes and items waiting for your approval." },
  { key: "resumes_generated", label: "Resumes generated", icon: FileText, tip: "Job-specific resumes created in Resume Studio (excludes your master resume)." },
  { key: "applications_submitted", label: "Applications sent", icon: Send, tip: "Jobs you marked as applied after submitting them yourself on the portal." },
  { key: "interviews_scheduled", label: "Upcoming interviews", icon: CalendarClock, tip: "Interviews scheduled from today onward." },
];

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export function OverviewPage() {
  const { user } = useAuth();
  const dash = useDashboard();
  const firstName = user?.full_name.split(" ")[0] ?? "";

  return (
    <>
      <PageHeader
        title={`${greeting()}${firstName ? `, ${firstName}` : ""}`}
        description="Your learning and job search at a glance. Every number comes from your own recorded data; estimates are labelled."
        actions={dash.data?.has_sample_data && <Badge variant="sample">Job search shows sample data</Badge>}
      />
      <section aria-labelledby="learning-heading" className="mb-8">
        <h2 id="learning-heading" className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted-foreground">Learning &amp; readiness</h2>
        <LearningOverview />
      </section>
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted-foreground">Job search · JobPilot AI</h2>
      {dash.isPending && <OverviewSkeleton />}
      {dash.isError && <ErrorState error={dash.error} onRetry={() => dash.refetch()} />}
      {dash.data && <OverviewContent data={dash.data} />}
    </>
  );
}

function OverviewSkeleton() {
  return (
    <div className="space-y-6" aria-busy>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-7">
        {STATS.map((s) => <Card key={s.key} className="space-y-3 p-4"><Skeleton className="h-3 w-2/3" /><Skeleton className="h-6 w-1/3" /></Card>)}
      </div>
      <div className="grid gap-4 lg:grid-cols-3"><CardSkeleton rows={6} className="lg:col-span-2" /><CardSkeleton rows={6} /></div>
    </div>
  );
}

function OverviewContent({ data }: { data: DashboardSummary }) {
  const noJobs = data.stats.total_jobs === 0;
  const anyApplications = data.status_distribution.length > 0;
  const anyMatches = data.match_distribution.some((b) => b.count > 0);

  return (
    <div className="space-y-6">
      <section aria-label="Statistics" className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-7">
        {STATS.map((s) => (
          <Card key={s.key} className="p-4">
            <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <s.icon className="size-3.5" aria-hidden />
              <span className="truncate">{s.label}</span>
              <span className="ml-auto"><InfoTip>{s.tip}</InfoTip></span>
            </div>
            <p className="mt-2 text-2xl font-semibold tabular-nums">{data.stats[s.key].toLocaleString()}</p>
          </Card>
        ))}
      </section>

      {noJobs && <GettingStarted gmailState={data.gmail.state} />}

      <div className="grid gap-4 lg:grid-cols-3">
        <ChartCard title="Job discovery" description="Jobs found per day, last 30 days" className="lg:col-span-2">
          {noJobs ? <ChartEmpty text="No jobs discovered yet." /> : <TrendChart data={data.discovery_trend} />}
        </ChartCard>
        <ChartCard title="Match scores" description="How well jobs fit your profile"
          tip="Bands are configurable prioritisation thresholds, not guarantees of selection.">
          {anyMatches ? <DistributionChart data={data.match_distribution} colorByIndex /> : <ChartEmpty text="Scores appear once you import or sync jobs in JobPilot." />}
        </ChartCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <ChartCard title="Weekly applications" description="Applications you marked as submitted, last 8 weeks" className="lg:col-span-2">
          {data.weekly_applications.some((w) => w.count > 0) ? <WeeklyChart data={data.weekly_applications} /> : <ChartEmpty text="No applications recorded yet." />}
        </ChartCard>
        <ChartCard title="Application status" description="Where your applications stand">
          {anyApplications ? <DistributionChart data={data.status_distribution} labelFormat={statusLabel} /> : <ChartEmpty text="Nothing in the pipeline yet." />}
        </ChartCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <ListCard title="Recommended opportunities" description="Highest-scoring open jobs" icon={Star} items={data.recommended_jobs}
          empty="Recommendations appear after jobs are scored against your profile." />
        <ListCard title="Recently discovered" description="Newest jobs first" icon={Briefcase} items={data.recent_jobs}
          empty="New jobs from Gmail alerts and imports will show up here." />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Pending approvals</CardTitle><CardDescription>Nothing is ever submitted without you</CardDescription></CardHeader>
          <CardContent>
            {data.pending_approvals.length === 0 ? (
              <EmptyState compact icon={ClipboardCheck} title="Nothing waiting" description="Jobs you choose to pursue will wait here for your review." />
            ) : (
              <ul className="divide-y">
                {data.pending_approvals.map((p) => (
                  <li key={p.application_id} className="flex items-center gap-3 py-2.5">
                    <div className="min-w-0 flex-1"><p className="truncate text-sm font-medium">{p.title}</p><p className="truncate text-xs text-muted-foreground">{p.company_name} · {timeAgo(p.created_at)}</p></div>
                    <ScorePill score={p.overall_score} />
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Recent resumes</CardTitle><CardDescription>Tailored documents from Resume Studio</CardDescription></CardHeader>
          <CardContent>
            {data.recent_resumes.length === 0 ? (
              <EmptyState compact icon={FileText} title="No resumes yet" description="Generate one from a job in JobPilot, or a general one in Resume Studio." />
            ) : (
              <ul className="divide-y">
                {data.recent_resumes.map((r) => (
                  <li key={r.id} className="py-2.5">
                    <p className="truncate text-sm font-medium">{r.title}</p>
                    <p className="truncate text-xs text-muted-foreground">v{r.version} · {r.kind === "cover_letter" ? "Cover letter" : "Resume"} · {timeAgo(r.created_at)}</p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
        <GmailCard gmail={data.gmail} />
      </div>
    </div>
  );
}

function ChartCard({ title, description, tip, className, children }: { title: string; description: string; tip?: string; className?: string; children: ReactNode }) {
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle className="flex items-center gap-1.5">{title}{tip && <InfoTip>{tip}</InfoTip>}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}

function ChartEmpty({ text }: { text: string }) {
  return (
    <div className="flex h-[180px] flex-col items-center justify-center gap-2 rounded-lg border border-dashed text-center text-sm text-muted-foreground">
      <BarChart3 className="size-5" aria-hidden />
      {text}
    </div>
  );
}

function ListCard({ title, description, icon, items, empty }: { title: string; description: string; icon: LucideIcon; items: RecentJob[]; empty: string }) {
  return (
    <Card>
      <CardHeader><CardTitle>{title}</CardTitle><CardDescription>{description}</CardDescription></CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <EmptyState compact icon={icon} title="Nothing here yet" description={empty} />
        ) : (
          <ul className="divide-y">
            {items.map((j) => (
              <li key={j.id} className="flex items-center gap-3 py-2.5">
                <div className="grid size-9 shrink-0 place-items-center rounded-md bg-muted text-xs font-semibold text-muted-foreground" aria-hidden>
                  {j.company_name.slice(0, 2).toUpperCase()}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="flex items-center gap-1.5 truncate text-sm font-medium">
                    <span className="truncate">{j.title}</span>
                    {j.is_sample && <Badge variant="sample">Sample</Badge>}
                  </p>
                  <p className="truncate text-xs text-muted-foreground">{j.company_name}{j.location ? ` · ${j.location}` : ""} · {j.source} · {timeAgo(j.discovered_at)}</p>
                </div>
                <ScorePill score={j.overall_score} />
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function GmailCard({ gmail }: { gmail: DashboardSummary["gmail"] }) {
  const tone = gmail.state === "connected" ? "success" : gmail.state === "error" ? "destructive" : "outline";
  const label = { connected: "Connected", error: "Needs attention", not_connected: "Not connected", not_configured: "Not configured" }[gmail.state];
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2"><Mail className="size-4 text-muted-foreground" aria-hidden /> Gmail sync</CardTitle>
          <Badge variant={tone}>{label}</Badge>
        </div>
        <CardDescription>Read-only access to job alert emails</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {gmail.email_address && <p className="font-medium">{gmail.email_address}</p>}
        <p className="text-muted-foreground">{gmail.message}</p>
        {gmail.last_synced_at && <p className="text-xs text-muted-foreground">Last sync {timeAgo(gmail.last_synced_at)} · {gmail.last_sync_jobs_created ?? 0} new jobs</p>}
        <Button asChild variant="outline" size="sm"><Link to="/integrations">View integrations</Link></Button>
      </CardContent>
    </Card>
  );
}

function GettingStarted({ gmailState }: { gmailState: string }) {
  const profile = useProfile();
  const completeness = profile.data?.completeness ?? 0;
  const steps = [
    { done: completeness >= 80, label: "Complete your professional profile", detail: `${completeness}% complete`, to: "/profile" },
    { done: (profile.data?.skills.length ?? 0) >= 5, label: "Add at least 5 skills with honest proficiency levels", detail: `${profile.data?.skills.length ?? 0} added`, to: "/profile?tab=skills" },
    { done: gmailState === "connected", label: "Connect Gmail for job alerts (optional)", detail: gmailState === "not_configured" ? "Needs Google credentials in .env" : "Read-only", to: "/integrations" },
  ];
  return (
    <Card>
      <CardHeader>
        <CardTitle>Get set up</CardTitle>
        <CardDescription>A good profile is what makes matching and resume tailoring accurate.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <Progress value={completeness} label="Profile completeness" />
        <ul className="grid gap-2 md:grid-cols-3">
          {steps.map((s) => (
            <li key={s.label}>
              <Link to={s.to} className="flex h-full items-start gap-3 rounded-lg border p-3 transition-colors hover:bg-accent/50">
                {s.done ? <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-label="Done" /> : <Circle className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-label="To do" />}
                <span><span className="block text-sm font-medium">{s.label}</span><span className="text-xs text-muted-foreground">{s.detail}</span></span>
              </Link>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
