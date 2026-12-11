import { CheckCircle2, ExternalLink, ListChecks, Undo2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, EmptyState, ErrorState, Field, PageHeader, ScorePill } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { useApprovals, useJobpilotMutation, useResumes } from "@/hooks/jobpilot";
import { formatDate } from "@/lib/format";
import { localInputToIso } from "@/lib/jobpilot";
import { isSafeUrl } from "@/lib/portfolio";
import { errorMessage } from "@/services/api";
import { jobpilotApi } from "@/services/jobpilotApi";
import type { Application } from "@/services/jobpilotTypes";
import { JobPilotNav } from "./shared";

function ApprovalCard({ app }: { app: Application }) {
  const resumes = useResumes(app.job_id);
  const [reviewed, setReviewed] = useState(false);
  const [checked, setChecked] = useState(false);
  const [appliedAt, setAppliedAt] = useState("");
  const setResume = useJobpilotMutation((rid: string) => jobpilotApi.setResume(app.id, rid));
  const approve = useJobpilotMutation(() => jobpilotApi.approve(app.id));
  const sendBack = useJobpilotMutation(() => jobpilotApi.sendBack(app.id));
  const applied = useJobpilotMutation(() => jobpilotApi.markApplied(app.id, { applied_at: localInputToIso(appliedAt) }));
  const fail = (e: unknown) => toast.error(errorMessage(e));
  const link = app.application_url && isSafeUrl(app.application_url) ? app.application_url : null;
  const approved = !!app.approved_at;

  return (
    <Card className="space-y-4 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Link to={`/jobs/${app.job_id}`} className="font-medium hover:underline">{app.job_title}</Link>
            <ScorePill score={app.score} />
            {approved ? <Badge variant="success">Approved {formatDate(app.approved_at)}</Badge> : <Badge variant="warning">Needs your review</Badge>}
          </div>
          <p className="text-sm text-muted-foreground">{app.company_name}{app.location ? ` · ${app.location}` : ""}</p>
        </div>
        {link && <Button variant="outline" size="sm" asChild><a href={link} target="_blank" rel="noopener noreferrer nofollow"><ExternalLink /> Open posting</a></Button>}
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Resume to send" htmlFor={`res-${app.id}`}
          hint={app.resume_id ? <Link className="underline" to={`/resume-studio?resume=${app.resume_id}`}>Review it in Resume Studio</Link> : "Generate one from the job page first."}>
          <NativeSelect id={`res-${app.id}`} value={app.resume_id ?? ""} disabled={setResume.isPending}
            onChange={(e) => e.target.value && setResume.mutate(e.target.value, { onError: fail, onSuccess: () => { setReviewed(false); } })}>
            <option value="">{resumes.data?.length ? "Choose a resume…" : "No resume for this job yet"}</option>
            {resumes.data?.map((r) => <option key={r.id} value={r.id}>{r.title} · v{r.version}</option>)}
          </NativeSelect>
        </Field>
        {app.notes && <p className="text-sm text-foreground/80"><span className="font-medium">Notes:</span> {app.notes}</p>}
      </div>

      {!approved ? (
        <div className="space-y-3 rounded-md border bg-muted/30 p-3">
          <p className="text-sm font-medium">Before approving</p>
          <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-0.5" checked={reviewed} onChange={(e) => setReviewed(e.target.checked)} />
            I've read the resume and everything on it is true.</label>
          <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-0.5" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
            I've checked the job details (company, role, location, requirements).</label>
          <div className="flex flex-wrap gap-2">
            <Button disabled={!reviewed || !checked || !app.resume_id} loading={approve.isPending} onClick={() => approve.mutate(undefined, { onError: fail })}>
              <CheckCircle2 /> Approve
            </Button>
            <Button variant="ghost" loading={sendBack.isPending} onClick={() => sendBack.mutate(undefined, { onError: fail, onSuccess: () => toast.success("Moved back to Saved.") })}>
              <Undo2 /> Send back
            </Button>
          </div>
        </div>
      ) : (
        <div className="space-y-3 rounded-md border border-success/40 bg-success/5 p-3">
          <p className="text-sm">Approved. Now apply on the employer's site yourself{link ? " (Open posting above)" : ""}, then record it here. CareerPilot never submits for you.</p>
          <div className="flex flex-wrap items-end gap-2">
            <Field label="Applied on (optional)" htmlFor={`at-${app.id}`} className="w-56">
              <Input id={`at-${app.id}`} type="datetime-local" value={appliedAt} onChange={(e) => setAppliedAt(e.target.value)} />
            </Field>
            <Button loading={applied.isPending} onClick={() => applied.mutate(undefined, { onError: fail, onSuccess: () => toast.success("Moved to Applied in the tracker.") })}>
              I've applied
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}

export function ApprovalsPage() {
  const q = useApprovals();
  return (
    <>
      <PageHeader title="Approval Center" description="Every application waits here for your review. Approving doesn't send anything: you apply yourself, then mark it." />
      <JobPilotNav />
      {q.isPending && <div className="space-y-3"><CardSkeleton rows={3} /><CardSkeleton rows={3} /></div>}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && q.data.length === 0 && (
        <EmptyState icon={ListChecks} title="Nothing waiting for approval"
          description="Open a job you like and choose “Prepare for approval”."
          action={<Button variant="outline" asChild><Link to="/jobs">Browse jobs</Link></Button>} />
      )}
      {q.data && q.data.length > 0 && <div className="space-y-3">{q.data.map((a) => <ApprovalCard key={a.id} app={a} />)}</div>}
    </>
  );
}
