import { ArrowDown, ArrowUp, Download, EyeOff, FilePlus2, FileText, Plus, Sparkles, Trash2, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, ConfirmDialog, EmptyState, ErrorState, Field, PageHeader } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { useGmail, useJobpilotMutation, useResume, useResumes } from "@/hooks/jobpilot";
import { useProfile } from "@/hooks/queries";
import { timeAgo } from "@/lib/format";
import { ATS_LABEL, ATS_VARIANT, LEVEL_SHORT, moveItem } from "@/lib/jobpilot";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/services/api";
import { jobpilotApi } from "@/services/jobpilotApi";
import type { Resume, ResumeEdit } from "@/services/jobpilotTypes";
import { JobPilotNav } from "./shared";

interface Draft {
  title: string;
  summary: string;
  skills: string[];
  bullets: string[]; // one textarea per experience entry, one bullet per line
  projects: string[];
}

function toDraft(r: Resume): Draft {
  return {
    title: r.title,
    summary: r.content.summary ?? "",
    skills: r.content.skills.map((s) => s.name),
    bullets: r.content.experience.map((e) => e.bullets.join("\n")),
    projects: r.content.projects.map((p) => p.name),
  };
}

function draftToEdit(d: Draft, original: Resume): ResumeEdit {
  const edit: ResumeEdit = { title: d.title.trim() || original.title, summary: d.summary, skills: d.skills, project_order: d.projects };
  edit.experience_bullets = Object.fromEntries(
    d.bullets.map((text, i) => [i, text.split("\n").map((b) => b.trim()).filter(Boolean)]),
  );
  return edit;
}

function AiSuggest({ resume, onUse }: { resume: Resume; onUse: (text: string) => void }) {
  const [open, setOpen] = useState(false);
  const [result, setResult] = useState<{ suggestion: string; note: string } | null>(null);
  const ask = useJobpilotMutation(() => jobpilotApi.aiSummary(resume.id));
  return (
    <>
      <Button type="button" variant="outline" size="sm" onClick={() => { setResult(null); setOpen(true); }}><Sparkles /> Suggest with AI</Button>
      <Dialog open={open} onOpenChange={(o) => !ask.isPending && setOpen(o)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>AI summary suggestion</DialogTitle>
            <DialogDescription>
              Your resume's headline, skills, experience bullets and projects{resume.job_id ? ", plus this job's description," : ""} will be sent to the
              AI provider configured on your server. The suggestion isn't saved unless you use it and save.
            </DialogDescription>
          </DialogHeader>
          {result && (
            <div className="space-y-2">
              <p className="rounded-md border bg-muted/40 p-3 text-sm">{result.suggestion}</p>
              <p className="text-xs text-muted-foreground">{result.note}</p>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)} disabled={ask.isPending}>Close</Button>
            {result
              ? <Button onClick={() => { onUse(result.suggestion); setOpen(false); }}>Use this text</Button>
              : <Button loading={ask.isPending} onClick={() => ask.mutate(undefined, { onSuccess: setResult, onError: (e) => toast.error(errorMessage(e)) })}>
                  Send and suggest
                </Button>}
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

function Editor({ resume, onDeleted }: { resume: Resume; onDeleted: () => void }) {
  const profile = useProfile();
  const gmail = useGmail();
  const [draft, setDraft] = useState<Draft>(() => toDraft(resume));
  const [confirm, setConfirm] = useState(false);
  const save = useJobpilotMutation((body: ResumeEdit) => jobpilotApi.updateResume(resume.id, body));
  const remove = useJobpilotMutation(() => jobpilotApi.deleteResume(resume.id));
  useEffect(() => setDraft(toDraft(resume)), [resume]);

  const eligible = useMemo(() => (profile.data?.skills ?? [])
    .filter((s) => s.proficiency === "verified" || s.proficiency === "practical_exposure")
    .map((s) => s.skill_name)
    .filter((n) => !draft.skills.some((x) => x.toLowerCase() === n.toLowerCase()))
    .sort((a, b) => a.localeCompare(b)), [profile.data, draft.skills]);
  const levelOf = (name: string) => resume.content.skills.find((s) => s.name.toLowerCase() === name.toLowerCase())?.level
    ?? profile.data?.skills.find((s) => s.skill_name.toLowerCase() === name.toLowerCase())?.proficiency;
  const dirty = JSON.stringify(draft) !== JSON.stringify(toDraft(resume));
  const hiddenProjects = resume.content.projects.map((p) => p.name).filter((n) => !draft.projects.includes(n));

  const submit = async () => {
    try {
      await save.mutateAsync(draftToEdit(draft, resume));
      toast.success("Resume saved. Download again to get the updated file.");
    } catch (e) {
      toast.error(errorMessage(e));
    }
  };

  return (
    <div className="grid gap-4 xl:grid-cols-[1fr_20rem]">
      <Card>
        <CardHeader className="flex-row flex-wrap items-start justify-between gap-3">
          <div>
            <CardTitle>{resume.title} <span className="text-sm font-normal text-muted-foreground">v{resume.version}</span></CardTitle>
            <CardDescription>{resume.content.provenance}</CardDescription>
          </div>
          <div className="flex flex-wrap gap-2">
            {(["pdf", "docx"] as const).map((fmt) => dirty
              ? <Button key={fmt} variant="outline" size="sm" disabled><Download /> {fmt.toUpperCase()}</Button>
              : <Button key={fmt} variant="outline" size="sm" asChild><a href={jobpilotApi.downloadUrl(resume.id, fmt)}><Download /> {fmt.toUpperCase()}</a></Button>)}
            <Button variant="ghost" size="icon-sm" aria-label="Delete resume" onClick={() => setConfirm(true)}><Trash2 /></Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-5">
          {dirty && <p className="text-xs text-warning">Unsaved changes. Save before downloading.</p>}
          <Field label="Title" htmlFor="rs-title">
            <Input id="rs-title" value={draft.title} maxLength={300} onChange={(e) => setDraft({ ...draft, title: e.target.value })} />
          </Field>
          <Field label="Summary" htmlFor="rs-summary" hint="Keep it to claims you can back up in an interview.">
            <Textarea id="rs-summary" rows={4} maxLength={2000} value={draft.summary} onChange={(e) => setDraft({ ...draft, summary: e.target.value })} />
          </Field>
          {gmail.data?.ai_configured && <AiSuggest resume={resume} onUse={(t) => setDraft((d) => ({ ...d, summary: t }))} />}

          <section>
            <h3 className="mb-2 text-sm font-medium">Skills <span className="font-normal text-muted-foreground">(only practical or verified skills from your profile)</span></h3>
            <div className="flex flex-wrap gap-1.5">
              {draft.skills.map((s, i) => {
                const level = levelOf(s);
                return (
                  <span key={s} className="inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs">
                    {s}{level && <span className="text-muted-foreground">· {LEVEL_SHORT[level]}</span>}
                    <button type="button" aria-label={`Move ${s} earlier`} className="text-muted-foreground hover:text-foreground disabled:opacity-30" disabled={i === 0}
                      onClick={() => setDraft({ ...draft, skills: moveItem(draft.skills, i, -1) })}><ArrowUp className="size-3" /></button>
                    <button type="button" aria-label={`Remove ${s}`} className="text-muted-foreground hover:text-destructive"
                      onClick={() => setDraft({ ...draft, skills: draft.skills.filter((x) => x !== s) })}><X className="size-3" /></button>
                  </span>
                );
              })}
            </div>
            {eligible.length > 0 && (
              <NativeSelect aria-label="Add a skill from your profile" className="mt-2 w-60" value=""
                onChange={(e) => e.target.value && setDraft({ ...draft, skills: [...draft.skills, e.target.value] })}>
                <option value="">Add a skill from your profile…</option>
                {eligible.map((n) => <option key={n} value={n}>{n}</option>)}
              </NativeSelect>
            )}
          </section>

          {resume.content.experience.length > 0 && (
            <section className="space-y-3">
              <h3 className="text-sm font-medium">Experience bullets <span className="font-normal text-muted-foreground">(one per line; reword, reorder or remove)</span></h3>
              {resume.content.experience.map((e, i) => (
                <Field key={`${e.company}-${i}`} label={`${e.title} · ${e.company} (${e.start ?? "?"} – ${e.end ?? "?"})`} htmlFor={`rs-exp-${i}`}>
                  <Textarea id={`rs-exp-${i}`} rows={Math.max(3, (draft.bullets[i] ?? "").split("\n").length + 1)} value={draft.bullets[i] ?? ""}
                    onChange={(ev) => setDraft({ ...draft, bullets: draft.bullets.map((b, k) => (k === i ? ev.target.value : b)) })} />
                </Field>
              ))}
            </section>
          )}

          {resume.content.projects.length > 0 && (
            <section>
              <h3 className="mb-2 text-sm font-medium">Projects <span className="font-normal text-muted-foreground">(order and visibility)</span></h3>
              <ul className="space-y-1">
                {draft.projects.map((name, i) => (
                  <li key={name} className="flex items-center gap-2 rounded-md border px-2 py-1.5 text-sm">
                    <span className="flex-1">{name}</span>
                    <Button variant="ghost" size="icon-sm" aria-label={`Move ${name} up`} disabled={i === 0} onClick={() => setDraft({ ...draft, projects: moveItem(draft.projects, i, -1) })}><ArrowUp /></Button>
                    <Button variant="ghost" size="icon-sm" aria-label={`Move ${name} down`} disabled={i === draft.projects.length - 1}
                      onClick={() => setDraft({ ...draft, projects: moveItem(draft.projects, i, 1) })}><ArrowDown /></Button>
                    <Button variant="ghost" size="icon-sm" aria-label={`Hide ${name}`} onClick={() => setDraft({ ...draft, projects: draft.projects.filter((p) => p !== name) })}><EyeOff /></Button>
                  </li>
                ))}
              </ul>
              {hiddenProjects.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5 text-xs text-muted-foreground">Hidden:
                  {hiddenProjects.map((n) => (
                    <button key={n} type="button" className="inline-flex items-center gap-1 rounded border px-1.5 py-0.5 hover:text-foreground"
                      onClick={() => setDraft({ ...draft, projects: [...draft.projects, n] })}><Plus className="size-3" />{n}</button>
                  ))}
                </div>
              )}
            </section>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="outline" disabled={!dirty || save.isPending} onClick={() => setDraft(toDraft(resume))}>Discard changes</Button>
            <Button disabled={!dirty} loading={save.isPending} onClick={submit}>Save resume</Button>
          </div>
        </CardContent>
      </Card>

      <div className="space-y-4">
        {resume.ats ? (
          <Card>
            <CardHeader>
              <CardTitle>Keyword check{resume.ats.coverage !== null && <span className="ml-2 text-base tabular-nums">{Math.round(resume.ats.coverage)}%</span>}</CardTitle>
              <CardDescription>{resume.company_name ? `Against ${resume.job_title} at ${resume.company_name}. ` : ""}{resume.ats.note}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <ul className="divide-y text-sm">
                {resume.ats.keywords.map((k) => (
                  <li key={`${k.name}-${k.requirement}`} className="flex items-center justify-between gap-2 py-1.5">
                    <span>{k.name} <span className="text-xs text-muted-foreground">{k.requirement === "mandatory" ? "required" : "preferred"}</span></span>
                    <Badge variant={ATS_VARIANT[k.status]}>{ATS_LABEL[k.status]}</Badge>
                  </li>
                ))}
              </ul>
              {resume.ats.advice.length > 0 && <ul className="space-y-1 text-xs text-foreground/80">{resume.ats.advice.map((a) => <li key={a}>• {a}</li>)}</ul>}
            </CardContent>
          </Card>
        ) : (
          <Card><CardContent className="pt-6 text-sm text-muted-foreground">General resume (not tied to a job), so there's no keyword check.</CardContent></Card>
        )}
        {resume.job_id && <Button variant="outline" className="w-full" asChild><Link to={`/jobs/${resume.job_id}`}>Open the job</Link></Button>}
      </div>
      <ConfirmDialog open={confirm} onOpenChange={setConfirm} destructive confirmLabel="Delete resume" title="Delete this resume version?"
        description="Its exported files are deleted too. Applications that used it keep their history."
        onConfirm={async () => {
          try {
            await remove.mutateAsync(undefined);
            onDeleted();
          } catch (e) {
            toast.error(errorMessage(e));
          }
        }} />
    </div>
  );
}

export function ResumeStudioPage() {
  const [params, setParams] = useSearchParams();
  const selected = params.get("resume");
  const list = useResumes();
  const resume = useResume(selected);
  const create = useJobpilotMutation(() => jobpilotApi.createResume(null));
  const select = (id: string | null) => {
    const next = new URLSearchParams(params);
    if (id) next.set("resume", id);
    else next.delete("resume");
    setParams(next, { replace: true });
  };

  return (
    <>
      <PageHeader title="Resume Studio" description="Resumes built only from your profile. Tailoring reorders and highlights what's true; it never invents experience."
        actions={<Button variant="outline" loading={create.isPending}
          onClick={() => create.mutate(undefined, { onSuccess: (r) => select(r.id), onError: (e) => toast.error(errorMessage(e)) })}>
          <FilePlus2 /> New general resume</Button>} />
      <JobPilotNav />
      {list.isPending && <CardSkeleton rows={4} />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data && list.data.length === 0 && (
        <EmptyState icon={FileText} title="No resumes yet"
          description="Open a job and choose “Generate tailored resume”, or create a general one from your profile."
          action={<Button asChild variant="outline"><Link to="/jobs">Browse jobs</Link></Button>} />
      )}
      {list.data && list.data.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-[16rem_1fr]">
          <nav aria-label="Resumes" className="space-y-1">
            {list.data.map((r) => (
              <button key={r.id} type="button" onClick={() => select(r.id)}
                className={cn("w-full rounded-md border px-3 py-2 text-left text-sm transition-colors hover:bg-accent", selected === r.id && "border-primary bg-primary/5")}>
                <span className="block truncate font-medium">{r.title}</span>
                <span className="text-xs text-muted-foreground">v{r.version} · {timeAgo(r.updated_at)}{r.ats_coverage !== null ? ` · ${Math.round(r.ats_coverage)}% keywords` : ""}</span>
              </button>
            ))}
          </nav>
          <div>
            {!selected && <EmptyState compact icon={FileText} title="Pick a resume" description="Choose a version on the left to review, edit and download it." />}
            {selected && resume.isPending && <CardSkeleton rows={6} />}
            {selected && resume.isError && <ErrorState error={resume.error} onRetry={() => resume.refetch()} />}
            {resume.data && <Editor key={resume.data.id} resume={resume.data} onDeleted={() => select(null)} />}
          </div>
        </div>
      )}
    </>
  );
}
