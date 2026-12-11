import { Award, BriefcaseBusiness, ExternalLink, FolderGit2, GraduationCap, Pencil, Plus, Trash2, Trophy, type LucideIcon } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";
import { toast } from "sonner";
import { ConfirmDialog, EmptyState, Field } from "@/components/common";
import { TagInput } from "@/components/common/TagInput";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { useSectionMutations } from "@/hooks/queries";
import { dateRange, formatDate, humanize } from "@/lib/format";
import { cn } from "@/lib/utils";
import { ApiError, errorMessage } from "@/services/api";
import type { Achievement, Certification, Education, Experience, Project, SectionKey } from "@/services/types";

type FieldType = "text" | "textarea" | "date" | "select" | "tags" | "checkbox" | "url";

export interface FieldDef {
  name: string;
  label: string;
  type: FieldType;
  required?: boolean;
  options?: { value: string; label: string }[];
  placeholder?: string;
  hint?: string;
  wide?: boolean;
}

export interface SectionConfig<T> {
  key: SectionKey;
  singular: string;
  icon: LucideIcon;
  emptyText: string;
  fields: FieldDef[];
  render: (item: T) => { title: ReactNode; subtitle?: ReactNode; meta?: ReactNode; body?: ReactNode };
}

type FormState = Record<string, string | boolean | string[]>;

function initialState(fields: FieldDef[], item?: Record<string, unknown>): FormState {
  const state: FormState = {};
  for (const f of fields) {
    const v = item?.[f.name];
    if (f.type === "tags") state[f.name] = Array.isArray(v) ? (v as string[]) : [];
    else if (f.type === "checkbox") state[f.name] = Boolean(v);
    else if (f.type === "select") state[f.name] = (v as string) ?? f.options?.[0]?.value ?? "";
    else state[f.name] = v == null ? "" : String(v);
  }
  return state;
}

/** Empty optional strings become null so the API stores "not provided" rather than "". */
export function toPayload(fields: FieldDef[], state: FormState): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const f of fields) {
    const v = state[f.name];
    if (f.type === "tags" || f.type === "checkbox") out[f.name] = v;
    else out[f.name] = typeof v === "string" && v.trim() === "" ? null : typeof v === "string" ? v.trim() : v;
  }
  return out;
}

function ItemForm<T extends { id: string }>({ config, item, open, onOpenChange }: {
  config: SectionConfig<T>; item?: T; open: boolean; onOpenChange: (o: boolean) => void;
}) {
  const [state, setState] = useState<FormState>(() => initialState(config.fields, item as unknown as Record<string, unknown> | undefined));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const { save } = useSectionMutations(config.key);

  const set = (name: string, value: string | boolean | string[]) => setState((s) => ({ ...s, [name]: value }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErrors({});
    setFormError(null);
    const missing = config.fields.filter((f) => f.required && !String(state[f.name] ?? "").trim());
    if (missing.length) {
      setErrors(Object.fromEntries(missing.map((f) => [f.name, `${f.label} is required.`])));
      return;
    }
    const payload = toPayload(config.fields, state);
    if (payload.is_current === true) payload.end_date = null;
    try {
      await save.mutateAsync({ id: item?.id, body: payload });
      toast.success(item ? `${config.singular} updated` : `${config.singular} added`);
      onOpenChange(false);
    } catch (err) {
      if (err instanceof ApiError && err.fieldErrors.length) {
        const byField = Object.fromEntries(err.fieldErrors.filter((f) => f.field).map((f) => [f.field, f.message.replace(/^Value error, /, "")]));
        setErrors(byField);
        const general = err.fieldErrors.filter((f) => !f.field).map((f) => f.message.replace(/^Value error, /, ""));
        setFormError(general.join(" ") || null);
      } else {
        setFormError(errorMessage(err));
      }
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{item ? `Edit ${config.singular.toLowerCase()}` : `Add ${config.singular.toLowerCase()}`}</DialogTitle>
          <DialogDescription>Only include what's true and verifiable. Resumes are generated from this.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
          {config.fields.map((f) => {
            const id = `${config.key}-${f.name}`;
            const v = state[f.name];
            if (f.type === "checkbox") {
              return (
                <label key={f.name} className="flex items-center gap-2 text-sm sm:col-span-2">
                  <input id={id} type="checkbox" checked={Boolean(v)} onChange={(e) => set(f.name, e.target.checked)} className="size-4 accent-[var(--primary)]" />
                  {f.label}
                </label>
              );
            }
            const disabled = f.name === "end_date" && state.is_current === true;
            return (
              <Field key={f.name} label={f.label} htmlFor={id} required={f.required} hint={f.hint} error={errors[f.name]} className={cn((f.wide || f.type === "textarea" || f.type === "tags") && "sm:col-span-2")}>
                {f.type === "textarea" ? (
                  <Textarea id={id} value={v as string} onChange={(e) => set(f.name, e.target.value)} placeholder={f.placeholder} aria-invalid={!!errors[f.name]} />
                ) : f.type === "select" ? (
                  <NativeSelect id={id} value={v as string} onChange={(e) => set(f.name, e.target.value)}>
                    {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </NativeSelect>
                ) : f.type === "tags" ? (
                  <TagInput id={id} value={v as string[]} onChange={(t) => set(f.name, t)} placeholder={f.placeholder} />
                ) : (
                  <Input id={id} type={f.type === "date" ? "date" : f.type === "url" ? "url" : "text"} value={v as string} disabled={disabled}
                    onChange={(e) => set(f.name, e.target.value)} placeholder={f.placeholder} aria-invalid={!!errors[f.name]} />
                )}
              </Field>
            );
          })}
          {formError && <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive sm:col-span-2" role="alert">{formError}</p>}
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={save.isPending}>{item ? "Save changes" : `Add ${config.singular.toLowerCase()}`}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function SectionEditor<T extends { id: string }>({ config, items }: { config: SectionConfig<T>; items: T[] }) {
  const [editing, setEditing] = useState<T | "new" | null>(null);
  const [deleting, setDeleting] = useState<T | null>(null);
  const { remove } = useSectionMutations(config.key);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">{items.length} {items.length === 1 ? config.singular.toLowerCase() : `${config.singular.toLowerCase()} entries`}</p>
        <Button size="sm" onClick={() => setEditing("new")}><Plus /> Add {config.singular.toLowerCase()}</Button>
      </div>
      {(config.key === "projects" || config.key === "certifications") && (
        <p className="text-xs text-muted-foreground">
          Quick edits here. For status, outcomes, linked skills{config.key === "certifications" ? " and verification" : " and demo links"}, use{" "}
          <Link className="text-primary hover:underline" to={config.key === "projects" ? "/projects" : "/projects?tab=certifications"}>Projects &amp; Certs</Link>.
        </p>
      )}
      {items.length === 0 ? (
        <Card><EmptyState icon={config.icon} title={`No ${config.singular.toLowerCase()} added`} description={config.emptyText}
          action={<Button variant="outline" size="sm" onClick={() => setEditing("new")}><Plus /> Add {config.singular.toLowerCase()}</Button>} /></Card>
      ) : (
        items.map((item) => {
          const r = config.render(item);
          return (
            <Card key={item.id} className="group p-4 sm:p-5">
              <div className="flex items-start gap-3">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="font-medium">{r.title}</div>
                  {r.subtitle && <div className="text-sm text-muted-foreground">{r.subtitle}</div>}
                  {r.meta && <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">{r.meta}</div>}
                  {r.body && <div className="pt-1 text-sm leading-relaxed text-foreground/85">{r.body}</div>}
                </div>
                <div className="flex shrink-0 gap-1 opacity-100 transition-opacity sm:opacity-60 sm:group-hover:opacity-100">
                  <Button variant="ghost" size="icon-sm" onClick={() => setEditing(item)} aria-label="Edit"><Pencil /></Button>
                  <Button variant="ghost" size="icon-sm" onClick={() => setDeleting(item)} aria-label="Delete"><Trash2 /></Button>
                </div>
              </div>
            </Card>
          );
        })
      )}
      {editing && (
        <ItemForm key={editing === "new" ? "new" : editing.id} config={config} item={editing === "new" ? undefined : editing}
          open onOpenChange={(o) => !o && setEditing(null)} />
      )}
      <ConfirmDialog open={!!deleting} onOpenChange={(o) => !o && setDeleting(null)} destructive confirmLabel="Delete"
        title={`Delete this ${config.singular.toLowerCase()}?`} description="This removes it from your master profile. Existing generated resumes keep their own copy."
        onConfirm={async () => {
          if (!deleting) return;
          try {
            await remove.mutateAsync(deleting.id);
            toast.success(`${config.singular} deleted`);
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }} />
    </div>
  );
}

/* ------------------------------------------------------------------ configs */
const EMPLOYMENT_OPTIONS = ["full_time", "internship", "part_time", "contract", "freelance"].map((v) => ({ value: v, label: humanize(v) }));

function Bullets({ items }: { items: string[] }) {
  if (!items.length) return null;
  return <ul className="list-disc space-y-0.5 pl-5">{items.map((h, i) => <li key={i}>{h}</li>)}</ul>;
}

function Tags({ items }: { items: string[] }) {
  return <>{items.map((t) => <Badge key={t} variant="secondary">{t}</Badge>)}</>;
}

export const experienceConfig: SectionConfig<Experience> = {
  key: "experience",
  singular: "Experience",
  icon: BriefcaseBusiness,
  emptyText: "Add jobs and internships. Use the employment type to mark internships.",
  fields: [
    { name: "title", label: "Job title", type: "text", required: true, placeholder: "Information Security Intern" },
    { name: "company", label: "Company", type: "text", required: true },
    { name: "employment_type", label: "Employment type", type: "select", options: EMPLOYMENT_OPTIONS },
    { name: "location", label: "Location", type: "text" },
    { name: "start_date", label: "Start date", type: "date", required: true },
    { name: "end_date", label: "End date", type: "date" },
    { name: "is_current", label: "I currently work here", type: "checkbox" },
    { name: "description", label: "Description", type: "textarea" },
    { name: "highlights", label: "Highlights", type: "tags", placeholder: "Type an accomplishment and press Enter", hint: "Concrete, verifiable things you did. These become resume bullets." },
  ],
  render: (e) => ({
    title: e.title,
    subtitle: e.company + (e.location ? ` · ${e.location}` : ""),
    meta: <><Badge variant={e.employment_type === "internship" ? "default" : "outline"}>{humanize(e.employment_type)}</Badge><span>{dateRange(e.start_date, e.end_date, e.is_current)}</span></>,
    body: <>{e.description && <p className="mb-1.5 whitespace-pre-line">{e.description}</p>}<Bullets items={e.highlights} /></>,
  }),
};

export const educationConfig: SectionConfig<Education> = {
  key: "education",
  singular: "Education",
  icon: GraduationCap,
  emptyText: "Add your degrees. Dates and grades are preserved exactly in generated resumes.",
  fields: [
    { name: "degree", label: "Degree", type: "text", required: true, placeholder: "B.Tech" },
    { name: "field_of_study", label: "Field of study", type: "text", placeholder: "Computer Science and Engineering" },
    { name: "institution", label: "Institution", type: "text", required: true, wide: true },
    { name: "start_date", label: "Start date", type: "date" },
    { name: "end_date", label: "End date", type: "date" },
    { name: "grade", label: "Grade", type: "text", placeholder: "8.2 CGPA" },
    { name: "description", label: "Notes", type: "textarea" },
  ],
  render: (e) => ({
    title: `${e.degree}${e.field_of_study ? `, ${e.field_of_study}` : ""}`,
    subtitle: e.institution,
    meta: <><span>{dateRange(e.start_date, e.end_date)}</span>{e.grade && <span>· {e.grade}</span>}</>,
    body: e.description ? <p className="whitespace-pre-line">{e.description}</p> : undefined,
  }),
};

export const projectsConfig: SectionConfig<Project> = {
  key: "projects",
  singular: "Project",
  icon: FolderGit2,
  emptyText: "Projects are often the strongest evidence for early-career roles.",
  fields: [
    { name: "name", label: "Project name", type: "text", required: true },
    { name: "role", label: "Your role", type: "text" },
    { name: "url", label: "Link", type: "url", placeholder: "https://github.com/…", wide: true },
    { name: "technologies", label: "Technologies", type: "tags", placeholder: "Python, FastAPI, Docker…" },
    { name: "start_date", label: "Start date", type: "date" },
    { name: "end_date", label: "End date", type: "date" },
    { name: "description", label: "Description", type: "textarea" },
    { name: "highlights", label: "Highlights", type: "tags", placeholder: "Type an outcome and press Enter" },
  ],
  render: (p) => ({
    title: <span className="inline-flex items-center gap-1.5">{p.name}{p.url && <a href={p.url} target="_blank" rel="noopener noreferrer" className="text-muted-foreground hover:text-primary" aria-label="Open project link"><ExternalLink className="size-3.5" /></a>}</span>,
    subtitle: [p.role, dateRange(p.start_date, p.end_date)].filter(Boolean).join(" · ") || undefined,
    meta: p.technologies.length ? <Tags items={p.technologies} /> : undefined,
    body: <>{p.description && <p className="mb-1.5 whitespace-pre-line">{p.description}</p>}<Bullets items={p.highlights} /></>,
  }),
};

export const certificationsConfig: SectionConfig<Certification> = {
  key: "certifications",
  singular: "Certification",
  icon: Award,
  emptyText: "Only certifications you actually hold. CareerPilot never invents credentials.",
  fields: [
    { name: "name", label: "Certification", type: "text", required: true, wide: true },
    { name: "issuer", label: "Issuer", type: "text" },
    { name: "credential_id", label: "Credential ID", type: "text" },
    { name: "issue_date", label: "Issue date", type: "date" },
    { name: "expiry_date", label: "Expiry date", type: "date" },
    { name: "credential_url", label: "Verification link", type: "url", wide: true },
  ],
  render: (c) => ({
    title: c.name,
    subtitle: c.issuer ?? undefined,
    meta: <>{c.issue_date && <span>Issued {formatDate(c.issue_date)}</span>}{c.expiry_date && <span>· Expires {formatDate(c.expiry_date)}</span>}{c.credential_id && <span>· ID {c.credential_id}</span>}</>,
  }),
};

export const achievementsConfig: SectionConfig<Achievement> = {
  key: "achievements",
  singular: "Achievement",
  icon: Trophy,
  emptyText: "Awards, competitions, publications, notable recognition.",
  fields: [
    { name: "title", label: "Title", type: "text", required: true, wide: true },
    { name: "achieved_on", label: "Date", type: "date" },
    { name: "description", label: "Description", type: "textarea" },
  ],
  render: (a) => ({
    title: a.title,
    meta: a.achieved_on ? <span>{formatDate(a.achieved_on)}</span> : undefined,
    body: a.description ? <p className="whitespace-pre-line">{a.description}</p> : undefined,
  }),
};
