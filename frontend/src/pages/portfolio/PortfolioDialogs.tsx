import { ShieldCheck } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { toast } from "sonner";
import { Field } from "@/components/common";
import { TagInput } from "@/components/common/TagInput";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/misc";
import { usePortfolioMutation } from "@/hooks/portfolio";
import {
  apiFieldErrors, CATEGORY_LABEL, certificationToInput, emptyCertification, emptyProject, PROJECT_CATEGORIES, PROJECT_STATUS_LABEL,
  PROJECT_STATUSES, projectToInput, validateCertification, validateProject, type FieldErrors,
} from "@/lib/portfolio";
import { ApiError, errorMessage } from "@/services/api";
import { portfolioApi } from "@/services/portfolioApi";
import type { Certification, CertificationInput, Project, ProjectCategory, ProjectInput, ProjectStatus } from "@/services/portfolioTypes";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="grid gap-4 sm:col-span-2 sm:grid-cols-2">
      <legend className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</legend>
      {children}
    </fieldset>
  );
}

function FormError({ message }: { message: string | null }) {
  return message ? <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive sm:col-span-2" role="alert">{message}</p> : null;
}

/** Shared submit flow: client validation, then API validation errors mapped onto fields. */
function useFormSubmit<T>(validate: (v: T) => FieldErrors, save: (v: T) => Promise<unknown>, onDone: () => void, success: string) {
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const submit = async (values: T) => {
    if (pending) return; // no duplicate submissions
    setFormError(null);
    const local = validate(values);
    setErrors(local);
    if (Object.keys(local).length) return;
    setPending(true);
    try {
      await save(values);
      toast.success(success);
      onDone();
    } catch (err) {
      if (err instanceof ApiError && err.fieldErrors.length) {
        const { fields, general } = apiFieldErrors(err.fieldErrors);
        setErrors(fields);
        setFormError(general.join(" ") || (Object.keys(fields).length ? null : err.message));
      } else {
        setFormError(errorMessage(err));
      }
    } finally {
      setPending(false);
    }
  };
  return { errors, formError, pending, submit };
}

const optional = (v: string) => (v.trim() === "" ? null : v);

export function ProjectDialog({ project, open, onOpenChange }: { project?: Project; open: boolean; onOpenChange: (o: boolean) => void }) {
  const [form, setForm] = useState<ProjectInput>(() => (project ? projectToInput(project) : emptyProject()));
  const save = usePortfolioMutation((v: ProjectInput) => (project ? portfolioApi.updateProject(project.id, v) : portfolioApi.createProject(v)));
  const { errors, formError, pending, submit } = useFormSubmit(validateProject, (v: ProjectInput) => save.mutateAsync(v),
    () => onOpenChange(false), project ? "Project updated" : "Project added");
  const set = <K extends keyof ProjectInput>(k: K, v: ProjectInput[K]) => setForm((f) => ({ ...f, [k]: v }));
  const text = (k: "role" | "description" | "problem_statement" | "solution" | "repository_url" | "demo_url" | "documentation_url") => ({
    value: form[k] ?? "", onChange: (e: { target: { value: string } }) => set(k, optional(e.target.value)), "aria-invalid": Boolean(errors[k]),
  });
  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submit({ ...form, name: form.name.trim() });
  };

  return (
    <Dialog open={open} onOpenChange={(o) => !pending && onOpenChange(o)}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <DialogTitle>{project ? "Edit project" : "Add a project"}</DialogTitle>
          <DialogDescription>Describe what you actually built. Linking skills here records evidence; it doesn't change your skill levels.</DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="grid gap-5 sm:grid-cols-2" noValidate aria-label="Project form">
          <Section title="Basics">
            <Field label="Project name" htmlFor="pj-name" required error={errors.name} className="sm:col-span-2">
              <Input id="pj-name" value={form.name} onChange={(e) => set("name", e.target.value)} maxLength={200} aria-invalid={Boolean(errors.name)} autoFocus />
            </Field>
            <Field label="Status" htmlFor="pj-status" error={errors.status}>
              <NativeSelect id="pj-status" value={form.status} onChange={(e) => set("status", e.target.value as ProjectStatus)}>
                {PROJECT_STATUSES.map((s) => <option key={s} value={s}>{PROJECT_STATUS_LABEL[s]}</option>)}
              </NativeSelect>
            </Field>
            <Field label="Category" htmlFor="pj-category" error={errors.category}>
              <NativeSelect id="pj-category" value={form.category} onChange={(e) => set("category", e.target.value as ProjectCategory)}>
                {PROJECT_CATEGORIES.map((c) => <option key={c} value={c}>{CATEGORY_LABEL[c]}</option>)}
              </NativeSelect>
            </Field>
            <Field label="Your role" htmlFor="pj-role" error={errors.role}><Input id="pj-role" {...text("role")} maxLength={300} placeholder="e.g. Sole developer" /></Field>
            <label className="flex items-center justify-between gap-3 self-end rounded-md border px-3 py-2 text-sm" htmlFor="pj-featured">
              Featured project
              <Switch id="pj-featured" checked={form.is_featured} onCheckedChange={(c) => set("is_featured", c)} />
            </label>
          </Section>

          <Section title="Story">
            <Field label="Description" htmlFor="pj-desc" error={errors.description} className="sm:col-span-2">
              <Textarea id="pj-desc" {...text("description")} className="min-h-20" />
            </Field>
            <Field label="Problem statement" htmlFor="pj-problem" error={errors.problem_statement}>
              <Textarea id="pj-problem" {...text("problem_statement")} className="min-h-20" placeholder="What problem did it solve?" />
            </Field>
            <Field label="Solution" htmlFor="pj-solution" error={errors.solution}>
              <Textarea id="pj-solution" {...text("solution")} className="min-h-20" placeholder="How did you solve it?" />
            </Field>
          </Section>

          <Section title="Stack & skills">
            <Field label="Technology stack" htmlFor="pj-tech" error={errors.technologies} hint="Press Enter after each item.">
              <TagInput id="pj-tech" value={form.technologies} onChange={(v) => set("technologies", v)} placeholder="Python, FastAPI, Docker…" max={40} />
            </Field>
            <Field label="Skills demonstrated" htmlFor="pj-skills" error={errors.skills} hint="Linked to your skills catalogue (no duplicates created).">
              <TagInput id="pj-skills" value={form.skills} onChange={(v) => set("skills", v)} placeholder="DNS, Linux, Automation…" max={30} />
            </Field>
          </Section>

          <Section title="Dates">
            <Field label="Start date" htmlFor="pj-start" error={errors.start_date}>
              <Input id="pj-start" type="date" value={form.start_date ?? ""} onChange={(e) => set("start_date", e.target.value || null)} aria-invalid={Boolean(errors.start_date)} />
            </Field>
            <Field label="Completion date" htmlFor="pj-end" error={errors.completion_date} hint={form.status === "planning" ? "Not used while planning" : undefined}>
              <Input id="pj-end" type="date" value={form.completion_date ?? ""} disabled={form.status === "planning"}
                onChange={(e) => set("completion_date", e.target.value || null)} aria-invalid={Boolean(errors.completion_date)} />
            </Field>
          </Section>

          <Section title="Links">
            <Field label="Repository URL" htmlFor="pj-repo" error={errors.repository_url} className="sm:col-span-2">
              <Input id="pj-repo" type="url" {...text("repository_url")} placeholder="https://github.com/…" maxLength={500} />
            </Field>
            <Field label="Live demo URL" htmlFor="pj-demo" error={errors.demo_url}><Input id="pj-demo" type="url" {...text("demo_url")} placeholder="https://" maxLength={500} /></Field>
            <Field label="Documentation URL" htmlFor="pj-docs" error={errors.documentation_url}><Input id="pj-docs" type="url" {...text("documentation_url")} placeholder="https://" maxLength={500} /></Field>
          </Section>

          <Section title="Results">
            <Field label="Measurable outcomes" htmlFor="pj-outcomes" error={errors.outcomes} hint="Numbers you can stand behind, e.g. “Cut audit time from 2 h to 3 min”.">
              <TagInput id="pj-outcomes" value={form.outcomes} onChange={(v) => set("outcomes", v)} max={20} />
            </Field>
            <Field label="Key achievements" htmlFor="pj-achievements" error={errors.achievements}>
              <TagInput id="pj-achievements" value={form.achievements} onChange={(v) => set("achievements", v)} max={20} />
            </Field>
          </Section>

          <p className="text-xs text-muted-foreground sm:col-span-2">
            Images and attachments aren't supported yet: CareerPilot doesn't have a secure upload store. Link to screenshots in your repository instead.
          </p>
          <FormError message={formError} />
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)} disabled={pending}>Cancel</Button>
            <Button type="submit" loading={pending}>{project ? "Save changes" : "Add project"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function CertificationDialog({ certification, open, onOpenChange }: { certification?: Certification; open: boolean; onOpenChange: (o: boolean) => void }) {
  const [form, setForm] = useState<CertificationInput>(() => (certification ? certificationToInput(certification) : emptyCertification()));
  const save = usePortfolioMutation((v: CertificationInput) =>
    certification ? portfolioApi.updateCertification(certification.id, v) : portfolioApi.createCertification(v));
  const { errors, formError, pending, submit } = useFormSubmit(validateCertification, (v: CertificationInput) => save.mutateAsync(v),
    () => onOpenChange(false), certification ? "Certification updated" : "Certification added");
  const set = <K extends keyof CertificationInput>(k: K, v: CertificationInput[K]) => setForm((f) => ({ ...f, [k]: v }));
  const text = (k: "issuer" | "credential_id" | "credential_url" | "verification_note") => ({
    value: form[k] ?? "", onChange: (e: { target: { value: string } }) => set(k, optional(e.target.value)), "aria-invalid": Boolean(errors[k]),
  });

  return (
    <Dialog open={open} onOpenChange={(o) => !pending && onOpenChange(o)}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{certification ? "Edit certification" : "Add a certification"}</DialogTitle>
          <DialogDescription>Only certifications you actually hold. CareerPilot never invents or auto-verifies credentials.</DialogDescription>
        </DialogHeader>
        <form onSubmit={(e) => { e.preventDefault(); void submit({ ...form, name: form.name.trim() }); }} className="grid gap-4 sm:grid-cols-2" noValidate aria-label="Certification form">
          <Field label="Certification name" htmlFor="ct-name" required error={errors.name} className="sm:col-span-2">
            <Input id="ct-name" value={form.name} onChange={(e) => set("name", e.target.value)} maxLength={300} aria-invalid={Boolean(errors.name)} autoFocus />
          </Field>
          <Field label="Issuing organisation" htmlFor="ct-issuer" error={errors.issuer}><Input id="ct-issuer" {...text("issuer")} maxLength={300} /></Field>
          <Field label="Credential ID" htmlFor="ct-credid" error={errors.credential_id}><Input id="ct-credid" {...text("credential_id")} maxLength={300} /></Field>
          <Field label="Issue date" htmlFor="ct-issue" error={errors.issue_date}>
            <Input id="ct-issue" type="date" value={form.issue_date ?? ""} onChange={(e) => set("issue_date", e.target.value || null)} aria-invalid={Boolean(errors.issue_date)} />
          </Field>
          <Field label="Expiration date" htmlFor="ct-expiry" error={errors.expiry_date} hint="Leave empty if it doesn't expire">
            <Input id="ct-expiry" type="date" value={form.expiry_date ?? ""} onChange={(e) => set("expiry_date", e.target.value || null)} aria-invalid={Boolean(errors.expiry_date)} />
          </Field>
          <Field label="Verification URL" htmlFor="ct-url" error={errors.credential_url} className="sm:col-span-2" hint="Saving a link does not mark the credential as verified.">
            <Input id="ct-url" type="url" {...text("credential_url")} placeholder="https://" maxLength={500} />
          </Field>
          <Field label="Related skills" htmlFor="ct-skills" error={errors.skills} className="sm:col-span-2">
            <TagInput id="ct-skills" value={form.skills} onChange={(v) => set("skills", v)} placeholder="AWS, Networking…" max={30} />
          </Field>
          <fieldset className="space-y-3 rounded-lg border p-3 sm:col-span-2">
            <legend className="px-1 text-sm font-medium">Verification</legend>
            <label className="flex items-start gap-2 text-sm" htmlFor="ct-verified">
              <input id="ct-verified" type="checkbox" className="mt-0.5 size-4 accent-[var(--primary)]" checked={form.is_verified}
                onChange={(e) => set("is_verified", e.target.checked)} />
              <span>
                <span className="flex items-center gap-1 font-medium"><ShieldCheck className="size-4 text-success" aria-hidden /> I have verified this credential myself</span>
                <span className="text-xs text-muted-foreground">For example, you opened the issuer's verification page and it shows as valid. This is your own record, not an automatic check.</span>
              </span>
            </label>
            <Field label="Verification note" htmlFor="ct-vnote" error={errors.verification_note}>
              <Input id="ct-vnote" {...text("verification_note")} maxLength={300} placeholder="e.g. Checked on Credly, 29 Nov 2026" />
            </Field>
          </fieldset>
          <FormError message={formError} />
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)} disabled={pending}>Cancel</Button>
            <Button type="submit" loading={pending}>{certification ? "Save changes" : "Add certification"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
