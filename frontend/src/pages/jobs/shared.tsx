import { FileText, Inbox, ListChecks, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { NavLink, useNavigate } from "react-router";
import { toast } from "sonner";
import { Field } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/misc";
import { useJobpilotMutation } from "@/hooks/jobpilot";
import { importToRequest, validateImport } from "@/lib/jobpilot";
import type { FieldErrors } from "@/lib/portfolio";
import { cn } from "@/lib/utils";
import { ApiError, errorMessage } from "@/services/api";
import { jobpilotApi } from "@/services/jobpilotApi";
import type { ImportInput } from "@/services/jobpilotTypes";

const SECTIONS: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/jobs", label: "Jobs", icon: Inbox },
  { to: "/resume-studio", label: "Resume Studio", icon: FileText },
  { to: "/approvals", label: "Approval Center", icon: ListChecks },
];

/** Sub-navigation shared by the JobPilot pages. */
export function JobPilotNav() {
  return (
    <nav aria-label="JobPilot sections" className="mb-5 flex flex-wrap gap-1 border-b">
      {SECTIONS.map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} end={to !== "/jobs"}
          className={({ isActive }) => cn("-mb-px inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm transition-colors",
            isActive ? "border-primary font-medium text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}>
          <Icon className="size-4" aria-hidden /> {label}
        </NavLink>
      ))}
    </nav>
  );
}

const EMPTY: ImportInput = { mode: "text", url: "", title: "", company_name: "", location: "", description: "" };

export function ImportDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const [form, setForm] = useState<ImportInput>(EMPTY);
  const [errors, setErrors] = useState<FieldErrors>({});
  const navigate = useNavigate();
  const save = useJobpilotMutation(jobpilotApi.importJob);
  const set = (k: keyof ImportInput, v: string) => setForm((f) => ({ ...f, [k]: v }));

  const close = (o: boolean) => {
    if (save.isPending) return;
    onOpenChange(o);
    if (!o) {
      setForm(EMPTY);
      setErrors({});
    }
  };

  const submit = async () => {
    const e = validateImport(form);
    setErrors(e);
    if (Object.keys(e).length) return;
    try {
      const r = await save.mutateAsync(importToRequest(form));
      toast.success(r.message);
      close(false);
      navigate(`/jobs/${r.job_id}`);
    } catch (err) {
      if (err instanceof ApiError && err.fieldErrors.length) {
        const known = new Set(["url", "title", "company_name", "location", "description"]);
        const next: FieldErrors = {};
        for (const f of err.fieldErrors) {
          const key = f.field.split(".").pop() ?? "";
          next[known.has(key) ? key : "general"] = f.message;
        }
        setErrors(next);
      } else {
        setErrors({ general: errorMessage(err) });
      }
    }
  };

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Import a job</DialogTitle>
          <DialogDescription>
            Paste a description from anywhere, or give a public career-page URL. Portal pages that need a login (LinkedIn, Naukri, Indeed,
            Foundit) come in through Gmail job alerts instead.
          </DialogDescription>
        </DialogHeader>
        <Tabs value={form.mode} onValueChange={(v) => { setForm((f) => ({ ...f, mode: v as ImportInput["mode"] })); setErrors({}); }}>
          <TabsList>
            <TabsTrigger value="text">Paste description</TabsTrigger>
            <TabsTrigger value="url">Career page URL</TabsTrigger>
          </TabsList>
        </Tabs>
        {form.mode === "url" ? (
          <Field label="Job page URL" htmlFor="imp-url" required error={errors.url}
            hint="Public pages only. robots.txt is respected and nothing behind a login is fetched.">
            <Input id="imp-url" type="url" placeholder="https://careers.example.com/jobs/123" value={form.url ?? ""} onChange={(e) => set("url", e.target.value)} />
          </Field>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Job title" htmlFor="imp-title" required error={errors.title}>
              <Input id="imp-title" value={form.title ?? ""} onChange={(e) => set("title", e.target.value)} maxLength={300} />
            </Field>
            <Field label="Company" htmlFor="imp-company" required error={errors.company_name}>
              <Input id="imp-company" value={form.company_name ?? ""} onChange={(e) => set("company_name", e.target.value)} maxLength={300} />
            </Field>
            <Field label="Location" htmlFor="imp-loc">
              <Input id="imp-loc" value={form.location ?? ""} onChange={(e) => set("location", e.target.value)} maxLength={300} />
            </Field>
            <Field label="Link to the posting (optional)" htmlFor="imp-link" error={errors.url}>
              <Input id="imp-link" type="url" value={form.url ?? ""} onChange={(e) => set("url", e.target.value)} />
            </Field>
            <Field label="Job description" htmlFor="imp-desc" required error={errors.description} className="sm:col-span-2"
              hint="Requirements and nice-to-haves are read from the section headings.">
              <Textarea id="imp-desc" rows={10} value={form.description ?? ""} onChange={(e) => set("description", e.target.value)} maxLength={50000} />
            </Field>
          </div>
        )}
        {errors.general && <p role="alert" className="text-sm text-destructive">{errors.general}</p>}
        <DialogFooter>
          <Button variant="outline" onClick={() => close(false)} disabled={save.isPending}>Cancel</Button>
          <Button onClick={submit} loading={save.isPending}>Import and score</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
