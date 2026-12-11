import { BarChart3, Table2 } from "lucide-react";
import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { CardSkeleton, EmptyState, ErrorState, PageHeader } from "@/components/common";
import { DailySeriesChart, DistributionChart } from "@/components/common/charts";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PRESETS, formatMinutes, presetRange, rangeError, type Preset } from "@/lib/analytics";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { analyticsApi, type Analytics } from "@/services/analyticsApi";

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-lg border bg-card p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-0.5 text-xl font-semibold tabular-nums">{value}</p>
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}

const pct = (v: number | null) => (v === null ? "—" : `${Math.round(v)}%`);

/** Accessible alternative to the daily charts: the same numbers as a table. */
function DailyTable({ rows, columns }: { rows: Record<string, string | number>[]; columns: { key: string; label: string }[] }) {
  const nonZero = rows.filter((r) => columns.slice(1).some((c) => Number(r[c.key]) > 0));
  if (!nonZero.length) return <p className="text-sm text-muted-foreground">No recorded activity in this range.</p>;
  return (
    <div className="max-h-72 overflow-y-auto">
      <table className="w-full text-sm">
        <thead className="sticky top-0 bg-card text-left text-xs text-muted-foreground">
          <tr>{columns.map((c) => <th key={c.key} className="py-1 font-medium">{c.label}</th>)}</tr>
        </thead>
        <tbody className="divide-y">
          {nonZero.map((r) => (
            <tr key={String(r.date)}>{columns.map((c) => <td key={c.key} className="py-1 tabular-nums">{c.key === "date" ? formatDate(String(r.date)) : r[c.key]}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DailyCard({ title, description, rows, dataKey, unit, columns }: {
  title: string; description: string; rows: { date: string }[]; dataKey: string; unit: string; columns: { key: string; label: string }[];
}) {
  const [table, setTable] = useState(false);
  const empty = rows.every((r) => !Number((r as Record<string, unknown>)[dataKey]));
  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between gap-2">
        <div><CardTitle>{title}</CardTitle><CardDescription>{description}</CardDescription></div>
        <Button variant="ghost" size="sm" aria-pressed={table} onClick={() => setTable((t) => !t)}><Table2 /> {table ? "Chart" : "Table"}</Button>
      </CardHeader>
      <CardContent>
        {table ? <DailyTable rows={rows as unknown as Record<string, string | number>[]} columns={columns} />
          : empty ? <p className="py-10 text-center text-sm text-muted-foreground">Nothing recorded in this range.</p>
          : <DailySeriesChart data={rows} dataKey={dataKey} unit={unit} />}
      </CardContent>
    </Card>
  );
}

function Body({ a }: { a: Analytics }) {
  const L = a.learning, J = a.jobs;
  return (
    <div className="space-y-6">
      <section aria-labelledby="learn-h" className="space-y-3">
        <h2 id="learn-h" className="text-sm font-semibold">Learning</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
          <Stat label="Study time logged" value={formatMinutes(L.study_minutes)} hint={`${L.study_sessions} sessions`} />
          <Stat label="Average per week" value={`${L.avg_hours_per_week} h`} />
          <Stat label="Tasks completed" value={String(L.tasks_completed)} />
          <Stat label="Active days" value={`${L.active_days} / ${a.days}`} hint={`${pct(L.consistency_pct)} consistency`} />
          <Stat label="Practice sessions" value={String(L.interview_sessions)} hint={L.interview_avg_score === null ? "no scored sessions" : `${pct(L.interview_avg_score)} average score`} />
          <Stat label="Projects completed" value={String(L.projects_completed)} />
        </div>
        <DailyCard title="Study minutes per day" description="From study sessions you logged" rows={L.daily} dataKey="minutes" unit="Minutes"
          columns={[{ key: "date", label: "Day" }, { key: "minutes", label: "Minutes" }, { key: "tasks", label: "Tasks completed" }]} />
      </section>

      <section aria-labelledby="jobs-h" className="space-y-3">
        <h2 id="jobs-h" className="text-sm font-semibold">Job search</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
          <Stat label="Jobs discovered" value={String(J.discovered)} />
          <Stat label="Average match" value={J.avg_match_score === null ? "—" : `${Math.round(J.avg_match_score)}`} hint="of jobs discovered" />
          <Stat label="Applied" value={String(J.applied)} hint={`${J.prepared} prepared for approval`} />
          <Stat label="Interviews" value={String(J.interviews)} hint={J.interview_rate_pct === null ? "no applications yet" : `${pct(J.interview_rate_pct)} of applications`} />
          <Stat label="Offers" value={String(J.offers)} />
          <Stat label="Rejections" value={String(J.rejections)} />
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <DailyCard title="Jobs discovered per day" description="Imports and Gmail alerts" rows={J.daily} dataKey="discovered" unit="Jobs"
            columns={[{ key: "date", label: "Day" }, { key: "discovered", label: "Discovered" }, { key: "applied", label: "Applied" }]} />
          <Card>
            <CardHeader><CardTitle>Pipeline in this range</CardTitle><CardDescription>Each stage counts the moment you recorded it</CardDescription></CardHeader>
            <CardContent><DistributionChart data={J.funnel} /></CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Match quality</CardTitle><CardDescription>Jobs discovered in this range, by score band</CardDescription></CardHeader>
            <CardContent>{J.discovered ? <DistributionChart data={J.match_bands} /> : <p className="text-sm text-muted-foreground">No jobs in this range.</p>}</CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Where jobs came from</CardTitle></CardHeader>
            <CardContent>{J.by_source.length ? <DistributionChart data={J.by_source} /> : <p className="text-sm text-muted-foreground">No jobs in this range.</p>}</CardContent>
          </Card>
        </div>
      </section>
      <p className="text-xs text-muted-foreground">{a.note}</p>
    </div>
  );
}

export function AnalyticsPage() {
  const [preset, setPreset] = useState<Preset | "custom">(30);
  const [range, setRange] = useState(() => presetRange(30));
  const [draft, setDraft] = useState(range);
  const error = preset === "custom" ? rangeError(draft.from, draft.to) : null;
  const q = useQuery({ queryKey: ["analytics", range.from, range.to], queryFn: () => analyticsApi.get(range.from, range.to), placeholderData: keepPreviousData });

  return (
    <>
      <PageHeader title="Analytics" description="Learning and job-search activity over the dates you choose." />
      <div className="mb-5 flex flex-wrap items-end gap-2" role="group" aria-label="Date range">
        {PRESETS.map((d) => (
          <Button key={d} size="sm" variant={preset === d ? "default" : "outline"} aria-pressed={preset === d}
            onClick={() => { setPreset(d); const r = presetRange(d); setRange(r); setDraft(r); }}>
            {d === 365 ? "1 year" : `${d} days`}
          </Button>
        ))}
        <Button size="sm" variant={preset === "custom" ? "default" : "outline"} aria-pressed={preset === "custom"} onClick={() => setPreset("custom")}>Custom</Button>
        {preset === "custom" && (
          <>
            <label className="text-xs text-muted-foreground">From<Input type="date" className="mt-1 w-40" value={draft.from} onChange={(e) => setDraft({ ...draft, from: e.target.value })} /></label>
            <label className="text-xs text-muted-foreground">To<Input type="date" className="mt-1 w-40" value={draft.to} onChange={(e) => setDraft({ ...draft, to: e.target.value })} /></label>
            <Button size="sm" disabled={!!error} onClick={() => setRange(draft)}>Apply</Button>
            {error && <p role="alert" className="w-full text-xs text-destructive">{error}</p>}
          </>
        )}
        <span className={cn("ml-auto text-xs text-muted-foreground", q.isFetching && "animate-pulse")}>{formatDate(range.from)} – {formatDate(range.to)}</span>
      </div>
      {q.isPending && <div className="space-y-3"><CardSkeleton rows={3} /><CardSkeleton rows={5} /></div>}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && q.data.learning.study_minutes === 0 && q.data.jobs.discovered === 0 && q.data.learning.tasks_completed === 0 && q.data.jobs.applied === 0 ? (
        <EmptyState icon={BarChart3} title="No recorded activity in this range" description="Log study sessions, complete roadmap tasks or import jobs, and they'll show up here. Try a longer range." />
      ) : q.data ? <Body a={q.data} /> : null}
    </>
  );
}
