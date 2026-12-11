import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { Field } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { useLearningMutation } from "@/hooks/learning";
import { humanize } from "@/lib/format";
import { ApiError, errorMessage } from "@/services/api";
import { resourcesApi } from "@/services/learningApi";
import type { Cost, Difficulty, Resource, ResourceInput, ResourceStatus, ResourceType } from "@/services/learningTypes";

export const RESOURCE_TYPES: ResourceType[] = ["documentation", "course", "video", "article", "repository", "lab", "exercise", "certification_prep", "book", "other"];
export const DIFFICULTIES: Difficulty[] = ["beginner", "intermediate", "advanced"];
const COSTS: { value: Cost; label: string }[] = [
  { value: "unknown", label: "Not checked" }, { value: "free", label: "Free" }, { value: "free_tier", label: "Free tier / free to audit" }, { value: "paid", label: "Paid" },
];
const STATUSES: ResourceStatus[] = ["not_started", "in_progress", "completed"];

export function resourceToInput(r?: Resource): ResourceInput {
  return {
    title: r?.title ?? "", url: r?.url ?? "", description: r?.description ?? null, provider: r?.provider ?? null,
    resource_type: r?.resource_type ?? "documentation", difficulty: r?.difficulty ?? null, cost: r?.cost ?? "unknown",
    cost_verified: Boolean(r?.cost_verified_at), cost_notes: r?.cost_notes ?? null, estimated_minutes: r?.estimated_minutes ?? null,
    topic: r?.topic ?? null, skill_name: r?.skill_name ?? null, status: r?.status ?? "not_started", bookmarked: r?.bookmarked ?? false,
    rating: r?.rating ?? null, notes: r?.notes ?? null, check_link: !r,
  };
}

export function ResourceDialog({ resource, open, onOpenChange }: { resource?: Resource; open: boolean; onOpenChange: (o: boolean) => void }) {
  const [form, setForm] = useState<ResourceInput>(() => resourceToInput(resource));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const save = useLearningMutation((body: ResourceInput) => (resource ? resourcesApi.update(resource.id, body) : resourcesApi.create(body)));
  const set = <K extends keyof ResourceInput>(k: K, v: ResourceInput[K]) => setForm((f) => ({ ...f, [k]: v }));
  const txt = (k: "provider" | "topic" | "skill_name" | "cost_notes" | "description" | "notes") => ({
    value: form[k] ?? "", onChange: (e: { target: { value: string } }) => set(k, e.target.value || null),
  });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErrors({});
    setFormError(null);
    const errs: Record<string, string> = {};
    if (!form.title.trim()) errs.title = "Title is required.";
    if (!/^https?:\/\/\S+$/i.test(form.url.trim())) errs.url = "Enter a full http(s) URL.";
    if (Object.keys(errs).length) return setErrors(errs);
    try {
      const saved = await save.mutateAsync({ ...form, title: form.title.trim(), url: form.url.trim() });
      if (form.check_link && (saved.link_status === "broken" || saved.link_status === "blocked")) {
        toast.warning("Saved, but the link check failed", { description: saved.link_status === "blocked" ? "The URL points somewhere unsafe to fetch." : `The site answered ${saved.link_http_status ?? "nothing"}.` });
      } else {
        toast.success(resource ? "Resource updated" : "Resource saved");
      }
      onOpenChange(false);
    } catch (err) {
      if (err instanceof ApiError && err.fieldErrors.length) setErrors(Object.fromEntries(err.fieldErrors.map((f) => [f.field, f.message.replace(/^Value error, /, "")])));
      else setFormError(errorMessage(err));
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{resource ? "Edit resource" : "Add a resource"}</DialogTitle>
          <DialogDescription>Only mark something free after checking the price yourself. Unchecked prices are shown as “not checked”.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
          <Field label="Title" htmlFor="r-title" required error={errors.title} className="sm:col-span-2">
            <Input id="r-title" value={form.title} onChange={(e) => set("title", e.target.value)} maxLength={300} />
          </Field>
          <Field label="URL" htmlFor="r-url" required error={errors.url} className="sm:col-span-2">
            <Input id="r-url" type="url" value={form.url} onChange={(e) => set("url", e.target.value)} placeholder="https://" maxLength={2000} />
          </Field>
          <Field label="Type" htmlFor="r-type">
            <NativeSelect id="r-type" value={form.resource_type} onChange={(e) => set("resource_type", e.target.value as ResourceType)}>
              {RESOURCE_TYPES.map((t) => <option key={t} value={t}>{humanize(t)}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Difficulty" htmlFor="r-diff">
            <NativeSelect id="r-diff" value={form.difficulty ?? ""} onChange={(e) => set("difficulty", (e.target.value || null) as Difficulty | null)}>
              <option value="">Not set</option>
              {DIFFICULTIES.map((d) => <option key={d} value={d}>{humanize(d)}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Provider" htmlFor="r-prov"><Input id="r-prov" {...txt("provider")} maxLength={120} /></Field>
          <Field label="Skill" htmlFor="r-skill" hint="Links it to goals and gap analysis"><Input id="r-skill" {...txt("skill_name")} maxLength={120} /></Field>
          <Field label="Topic" htmlFor="r-topic"><Input id="r-topic" {...txt("topic")} maxLength={120} /></Field>
          <Field label="Estimated minutes" htmlFor="r-min">
            <Input id="r-min" type="number" min={1} value={form.estimated_minutes ?? ""} onChange={(e) => set("estimated_minutes", e.target.value === "" ? null : Number(e.target.value))} />
          </Field>
          <Field label="Cost" htmlFor="r-cost">
            <NativeSelect id="r-cost" value={form.cost} onChange={(e) => set("cost", e.target.value as Cost)}>
              {COSTS.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Status" htmlFor="r-status">
            <NativeSelect id="r-status" value={form.status} onChange={(e) => set("status", e.target.value as ResourceStatus)}>
              {STATUSES.map((s) => <option key={s} value={s}>{humanize(s)}</option>)}
            </NativeSelect>
          </Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input type="checkbox" className="size-4 accent-[var(--primary)]" disabled={form.cost === "unknown"} checked={form.cost_verified && form.cost !== "unknown"}
              onChange={(e) => set("cost_verified", e.target.checked)} />
            I checked the price on the provider's site
          </label>
          <Field label="Cost notes" htmlFor="r-costnotes" className="sm:col-span-2"><Input id="r-costnotes" {...txt("cost_notes")} maxLength={300} placeholder="e.g. Free to audit; certificate costs extra" /></Field>
          <Field label="Description" htmlFor="r-desc" className="sm:col-span-2"><Textarea id="r-desc" {...txt("description")} className="min-h-16" /></Field>
          <Field label="Personal notes" htmlFor="r-notes" className="sm:col-span-2"><Textarea id="r-notes" {...txt("notes")} className="min-h-16" /></Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input type="checkbox" className="size-4 accent-[var(--primary)]" checked={form.check_link} onChange={(e) => set("check_link", e.target.checked)} />
            Check the link is reachable when saving
          </label>
          {formError && <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive sm:col-span-2" role="alert">{formError}</p>}
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={save.isPending}>{resource ? "Save" : "Add resource"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
