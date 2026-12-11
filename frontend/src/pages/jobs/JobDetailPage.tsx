import { ArrowLeft, ExternalLink, FileText, ListChecks, MapPin, PauseCircle, Trash2, TriangleAlert, Wifi } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, ConfirmDialog, ErrorState, ScorePill } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/misc";
import { useJob, useJobpilotMutation } from "@/hooks/jobpilot";
import { formatDate } from "@/lib/format";
import { JOB_STATUS_LABEL, JOB_STATUS_VARIANT, LEVEL_SHORT, RECOMMENDATION_LABEL, RECOMMENDATION_VARIANT } from "@/lib/jobpilot";
import { isSafeUrl } from "@/lib/portfolio";
import { errorMessage } from "@/services/api";
import { jobpilotApi } from "@/services/jobpilotApi";
import type { JobDetail, Match } from "@/services/jobpilotTypes";
import { JobPilotNav } from "./shared";

const PARTS: { key: keyof Pick<Match, "skills" | "experience" | "location" | "eligibility">; label: string }[] = [
  { key: "skills", label: "Skills" }, { key: "experience", label: "Experience" }, { key: "location", label: "Location" },
  { key: "eligibility", label: "Eligibility" },
];

function MatchCard({ match }: { match: Match }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">Match <ScorePill score={match.overall} />
          <Badge variant={RECOMMENDATION_VARIANT[match.recommendation]}>{RECOMMENDATION_LABEL[match.recommendation]}</Badge>
        </CardTitle>
        <CardDescription>Deterministic and explainable. Learning-level skills earn only partial credit, and nothing here changes your profile.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          {PARTS.map((p) => (
            <div key={p.key}>
              <div className="mb-1 flex justify-between text-xs"><span>{p.label} <span className="text-muted-foreground">({Math.round((match.weights[p.key] ?? 0) * 100)}%)</span></span>
                <span className="tabular-nums">{Math.round(match[p.key])}</span></div>
              <Progress value={match[p.key]} label={`${p.label} score`} />
            </div>
          ))}
        </div>
        {!match.hard_eligibility_passed && (
          <p className="flex items-start gap-2 rounded-md bg-warning/10 p-2 text-sm"><TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
            Hard gaps found, so the score is capped below the review threshold.</p>
        )}
        <ul className="space-y-1 text-sm text-foreground/85">{match.reasons.map((r) => <li key={r}>• {r}</li>)}</ul>
        <p className="text-xs text-muted-foreground">Calculated {formatDate(match.computed_at)}</p>
      </CardContent>
    </Card>
  );
}

function SkillsCard({ job }: { job: JobDetail }) {
  if (!job.skills.length) {
    return <Card><CardContent className="pt-6 text-sm text-muted-foreground">No recognisable skills in this posting{job.has_description ? "" : " (only the title is known)"}.</CardContent></Card>;
  }
  const missing = job.skills.filter((s) => s.requirement === "mandatory" && s.profile_level !== "verified" && s.profile_level !== "practical_exposure");
  return (
    <Card>
      <CardHeader>
        <CardTitle>Skills in this posting</CardTitle>
        <CardDescription>Compared with your profile levels</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <ul className="divide-y text-sm">
          {job.skills.map((s) => (
            <li key={`${s.name}-${s.requirement}`} className="flex items-center justify-between gap-2 py-1.5">
              <span>{s.name} <span className="text-xs text-muted-foreground">{s.requirement === "mandatory" ? "required" : "preferred"}</span></span>
              {s.profile_level
                ? <Badge variant={s.profile_level === "learning" ? "secondary" : "success"}>{LEVEL_SHORT[s.profile_level]}</Badge>
                : <Badge variant="outline">Not on profile</Badge>}
            </li>
          ))}
        </ul>
        {missing.length > 0 && (
          <div className="rounded-md border p-3 text-sm">
            <p className="font-medium">Required skills to work on: {missing.map((m) => m.name).join(", ")}</p>
            <p className="mt-1 text-muted-foreground">Don't add them to a resume until you've used them. Plan them in your roadmap or find resources instead.</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button size="sm" variant="outline" asChild><Link to="/skills">Skills assessment</Link></Button>
              <Button size="sm" variant="outline" asChild><Link to={`/learning-hub?q=${encodeURIComponent(missing[0].name)}`}>Find resources</Link></Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export function JobDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const job = useJob(id);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const triage = useJobpilotMutation((status: "saved" | "on_hold" | "discovered") => jobpilotApi.triage(id, status));
  const genResume = useJobpilotMutation(() => jobpilotApi.createResume(id));
  const prepare = useJobpilotMutation(() => jobpilotApi.prepare(id));
  const remove = useJobpilotMutation(() => jobpilotApi.deleteJob(id));

  if (job.isPending) return <><JobPilotNav /><CardSkeleton rows={6} /></>;
  if (job.isError) return <><JobPilotNav /><ErrorState error={job.error} onRetry={() => job.refetch()} /></>;
  const j = job.data;
  const link = j.application_url && isSafeUrl(j.application_url) ? j.application_url : null;
  const canTriage = ["discovered", "recommended", "saved", "on_hold"].includes(j.status);
  const fail = (e: unknown) => toast.error(errorMessage(e));

  return (
    <>
      <JobPilotNav />
      <Button variant="ghost" size="sm" asChild className="mb-3"><Link to="/jobs"><ArrowLeft /> All jobs</Link></Button>
      <div className="mb-5 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight">{j.title}</h1>
            <Badge variant={JOB_STATUS_VARIANT[j.status]}>{JOB_STATUS_LABEL[j.status]}</Badge>
            {j.is_sample && <Badge variant="sample">Sample</Badge>}
          </div>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-foreground">
            <span className="font-medium text-foreground/85">{j.company_name}</span>
            {j.location && <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" aria-hidden />{j.location}</span>}
            {(j.is_remote || j.work_mode) && <span className="inline-flex items-center gap-1"><Wifi className="size-3.5" aria-hidden />{j.work_mode ?? "remote"}</span>}
            {j.experience_text && <span>{j.experience_text}</span>}
            {j.salary_text && <span>{j.salary_text}</span>}
            <span>{j.source_name}</span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {link && <Button variant="outline" asChild><a href={link} target="_blank" rel="noopener noreferrer nofollow"><ExternalLink /> Open posting</a></Button>}
          {canTriage && j.status !== "saved" && <Button variant="outline" loading={triage.isPending} onClick={() => triage.mutate("saved", { onError: fail })}>Save</Button>}
          {canTriage && j.status !== "on_hold" && (
            <Button variant="ghost" loading={triage.isPending} onClick={() => triage.mutate("on_hold", { onError: fail })}><PauseCircle /> Not now</Button>
          )}
          <Button variant="ghost" size="icon" aria-label="Delete job" onClick={() => setConfirmDelete(true)}><Trash2 /></Button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_22rem]">
        <div className="space-y-4">
          {j.match ? <MatchCard match={j.match} /> : <Card><CardContent className="pt-6 text-sm text-muted-foreground">Not scored yet.</CardContent></Card>}
          <Card>
            <CardHeader><CardTitle>Description</CardTitle></CardHeader>
            <CardContent>
              {j.description_text
                ? <div className="max-h-[32rem] overflow-y-auto whitespace-pre-wrap text-sm leading-relaxed text-foreground/85">{j.description_text}</div>
                : <p className="text-sm text-muted-foreground">This job came from an alert email, which only has the title. Paste the description with
                  "Import job" (same company and title, plus the link) to get a full analysis.</p>}
            </CardContent>
          </Card>
        </div>
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Next steps</CardTitle>
              <CardDescription>You review and send everything yourself. CareerPilot never applies for you.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              <Button className="w-full" variant="outline" loading={genResume.isPending}
                onClick={() => genResume.mutate(undefined, { onSuccess: (r) => navigate(`/resume-studio?resume=${r.id}`), onError: fail })}>
                <FileText /> Generate tailored resume
              </Button>
              {j.resumes.length > 0 && (
                <ul className="text-sm">
                  {j.resumes.map((r) => <li key={r.id}><Link className="hover:underline" to={`/resume-studio?resume=${r.id}`}>{r.title} · v{r.version}</Link></li>)}
                </ul>
              )}
              {j.application_id
                ? <Button className="w-full" asChild><Link to="/tracker"><ListChecks /> View in tracker</Link></Button>
                : <Button className="w-full" loading={prepare.isPending}
                    onClick={() => prepare.mutate(undefined, { onSuccess: () => { toast.success("Added to the Approval Center."); navigate("/approvals"); }, onError: fail })}>
                    <ListChecks /> Prepare for approval
                  </Button>}
            </CardContent>
          </Card>
          <SkillsCard job={j} />
        </div>
      </div>
      <ConfirmDialog open={confirmDelete} onOpenChange={setConfirmDelete} destructive confirmLabel="Delete job" title="Delete this job?"
        description="The job, its match and any application record for it are removed. Resumes stay in Resume Studio."
        onConfirm={async () => {
          try {
            await remove.mutateAsync(undefined);
            navigate("/jobs");
          } catch (e) {
            fail(e);
          }
        }} />
    </>
  );
}
