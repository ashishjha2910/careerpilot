import { Bookmark, BookmarkCheck, Briefcase, Mail, MapPin, Plus, RefreshCw, Search, Wifi } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, EmptyState, ErrorState, InfoTip, PageHeader, ScorePill } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { useGmail, useJobpilotMutation, useJobs } from "@/hooks/jobpilot";
import { useDebounced } from "@/hooks/queries";
import { timeAgo } from "@/lib/format";
import { JOB_STATUS_LABEL, JOB_STATUS_VARIANT, RECOMMENDATION_LABEL, RECOMMENDATION_VARIANT, SOURCE_OPTIONS } from "@/lib/jobpilot";
import { errorMessage } from "@/services/api";
import { jobpilotApi } from "@/services/jobpilotApi";
import type { JobFilters, JobListItem, Recommendation } from "@/services/jobpilotTypes";
import { ImportDialog, JobPilotNav } from "./shared";

const PAGE = 20;

function GmailSyncButton() {
  const gmail = useGmail();
  const sync = useJobpilotMutation(() => jobpilotApi.gmailSync(14));
  if (!gmail.data?.connected) {
    return <Button variant="outline" asChild><Link to="/integrations"><Mail /> {gmail.data?.configured ? "Connect Gmail" : "Set up Gmail"}</Link></Button>;
  }
  return (
    <Button variant="outline" loading={sync.isPending}
      onClick={async () => {
        try {
          const r = await sync.mutateAsync(undefined);
          if (r.status === "success") toast.success(`Scanned ${r.messages_scanned} alert emails: ${r.jobs_created} new jobs, ${r.duplicates_skipped} already known.`);
          else if (r.status === "running") toast.info("Still syncing in the background. New jobs will appear here when it finishes.");
          else toast.warning(r.error_message ?? "Sync finished with problems.");
        } catch (err) {
          toast.error(errorMessage(err));
        }
      }}>
      <RefreshCw /> Sync Gmail
    </Button>
  );
}

function JobRow({ job }: { job: JobListItem }) {
  const triage = useJobpilotMutation(({ id, status }: { id: string; status: "saved" | "discovered" }) => jobpilotApi.triage(id, status));
  const saved = job.status === "saved";
  const canTriage = ["discovered", "recommended", "saved", "on_hold"].includes(job.status);
  return (
    <Card className="flex items-start gap-4 p-4">
      <ScorePill score={job.score} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <Link to={`/jobs/${job.id}`} className="font-medium hover:underline">{job.title}</Link>
          {job.recommendation && <Badge variant={RECOMMENDATION_VARIANT[job.recommendation]}>{RECOMMENDATION_LABEL[job.recommendation]}</Badge>}
          <Badge variant={JOB_STATUS_VARIANT[job.status]}>{JOB_STATUS_LABEL[job.status]}</Badge>
          {job.is_sample && <Badge variant="sample">Sample</Badge>}
        </div>
        <p className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-foreground">
          <span>{job.company_name}</span>
          {job.location && <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" aria-hidden />{job.location}</span>}
          {job.is_remote && <span className="inline-flex items-center gap-1"><Wifi className="size-3.5" aria-hidden />Remote</span>}
          {job.salary_text && <span>{job.salary_text}</span>}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          {job.source_name} · found {timeAgo(job.discovered_at)}
          {!job.has_description && " · title only (no description yet)"}
        </p>
      </div>
      {canTriage && (
        <Button variant="ghost" size="icon-sm" aria-label={saved ? "Remove from saved" : "Save job"} loading={triage.isPending}
          onClick={() => triage.mutate({ id: job.id, status: saved ? "discovered" : "saved" }, { onError: (e) => toast.error(errorMessage(e)) })}>
          {saved ? <BookmarkCheck className="text-primary" /> : <Bookmark />}
        </Button>
      )}
    </Card>
  );
}

export function JobsPage() {
  const [importing, setImporting] = useState(false);
  const [q, setQ] = useState("");
  const [filters, setFilters] = useState<JobFilters>({ sort: "score", offset: 0 });
  const debounced = useDebounced(q);
  const query: JobFilters = { ...filters, q: debounced || undefined, limit: PAGE };
  const jobs = useJobs(query);
  const rescore = useJobpilotMutation(() => jobpilotApi.rescore());
  const set = (patch: Partial<JobFilters>) => setFilters((f) => ({ ...f, ...patch, offset: 0 }));
  const total = jobs.data?.total ?? 0;
  const offset = filters.offset ?? 0;

  return (
    <>
      <PageHeader title="JobPilot AI"
        description="Jobs from your Gmail alerts and imports, scored against your profile. Scores are explained and never act on their own."
        actions={<>
          <GmailSyncButton />
          <Button onClick={() => setImporting(true)}><Plus /> Import job</Button>
        </>} />
      <JobPilotNav />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative min-w-56 flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted-foreground" aria-hidden />
          <Input className="pl-8" placeholder="Search title, company or location" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search jobs" />
        </div>
        <NativeSelect aria-label="Source" className="w-36" value={filters.source ?? ""} onChange={(e) => set({ source: e.target.value || undefined })}>
          <option value="">All sources</option>
          {SOURCE_OPTIONS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
        </NativeSelect>
        <NativeSelect aria-label="Match" className="w-40" value={filters.recommendation ?? ""}
          onChange={(e) => set({ recommendation: (e.target.value || undefined) as Recommendation | undefined })}>
          <option value="">Any match</option>
          {(Object.keys(RECOMMENDATION_LABEL) as Recommendation[]).map((r) => <option key={r} value={r}>{RECOMMENDATION_LABEL[r]}</option>)}
        </NativeSelect>
        <NativeSelect aria-label="Status" className="w-36" value={filters.status ?? ""} onChange={(e) => set({ status: e.target.value || undefined })}>
          <option value="">Open jobs</option>
          <option value="saved">Saved</option>
          <option value="recommended">Recommended</option>
          <option value="on_hold">On hold</option>
          <option value="rejected">Rejected</option>
          <option value="withdrawn">Withdrawn</option>
        </NativeSelect>
        <NativeSelect aria-label="Sort" className="w-36" value={filters.sort} onChange={(e) => set({ sort: e.target.value as JobFilters["sort"] })}>
          <option value="score">Best match</option>
          <option value="newest">Newest</option>
          <option value="company">Company</option>
        </NativeSelect>
        <label className="flex items-center gap-1.5 text-sm text-muted-foreground">
          <input type="checkbox" checked={!!filters.remote} onChange={(e) => set({ remote: e.target.checked || undefined })} /> Remote only
        </label>
        <Button variant="ghost" size="sm" loading={rescore.isPending}
          onClick={() => rescore.mutate(undefined, { onSuccess: (r) => toast.success(`Recalculated ${r.rescored} matches.`), onError: (e) => toast.error(errorMessage(e)) })}>
          Recalculate scores
        </Button>
        <InfoTip>Scores use your current profile: 50% skills (verified counts fully, practical 60%, learning 25%), 20% experience, 15% location,
          15% eligibility. Hard gaps (missing degree, most required skills missing, 3+ years short) cap a job below 70. Recalculate after editing your profile.</InfoTip>
      </div>

      {jobs.isPending && <div className="space-y-3"><CardSkeleton rows={2} /><CardSkeleton rows={2} /></div>}
      {jobs.isError && <ErrorState error={jobs.error} onRetry={() => jobs.refetch()} />}
      {jobs.data && jobs.data.items.length === 0 && (
        <EmptyState icon={Briefcase} title={debounced || filters.source || filters.status || filters.recommendation ? "No jobs match these filters" : "No jobs yet"}
          description="Import a job you found, or connect Gmail so your LinkedIn, Naukri, Indeed and Foundit alerts arrive here."
          action={<Button onClick={() => setImporting(true)}><Plus /> Import job</Button>} />
      )}
      {jobs.data && jobs.data.items.length > 0 && (
        <>
          <div className="space-y-2">{jobs.data.items.map((j) => <JobRow key={j.id} job={j} />)}</div>
          <div className="mt-4 flex items-center justify-between text-sm text-muted-foreground">
            <span>{offset + 1}–{Math.min(offset + PAGE, total)} of {total}</span>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" disabled={offset === 0} onClick={() => setFilters((f) => ({ ...f, offset: Math.max(0, offset - PAGE) }))}>Previous</Button>
              <Button variant="outline" size="sm" disabled={offset + PAGE >= total} onClick={() => setFilters((f) => ({ ...f, offset: offset + PAGE }))}>Next</Button>
            </div>
          </div>
        </>
      )}
      <ImportDialog open={importing} onOpenChange={setImporting} />
    </>
  );
}
