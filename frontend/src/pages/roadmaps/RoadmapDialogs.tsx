import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { Field } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { useGoals, useResources } from "@/hooks/learning";
import { toNumber } from "@/lib/format";
import { TASK_TYPE_LABEL, WEEKDAYS } from "@/lib/learning";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/services/api";
import type { Roadmap, RoadmapSettingsInput, RoadmapTask, TaskInput, TaskType } from "@/services/learningTypes";

function ErrorLine({ error }: { error: string | null }) {
  return error ? <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive sm:col-span-2" role="alert">{error}</p> : null;
}

/** Wraps a submit handler so every dialog reports errors the same way. */
function useSubmit<T>(fn: (v: T) => Promise<unknown>, onDone: () => void, success: string) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async (v: T) => {
    setError(null);
    setBusy(true);
    try {
      await fn(v);
      toast.success(success);
      onDone();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };
  return { error, setError, busy, run };
}

export function SettingsDialog({ roadmap, open, onOpenChange, onSave }: {
  roadmap: Roadmap; open: boolean; onOpenChange: (o: boolean) => void; onSave: (v: RoadmapSettingsInput) => Promise<unknown>;
}) {
  const goals = useGoals();
  const [form, setForm] = useState<RoadmapSettingsInput>({
    title: roadmap.title, description: roadmap.description, hours_per_week: toNumber(roadmap.hours_per_week) ?? 7,
    study_days: roadmap.study_days, start_date: roadmap.start_date, target_end_date: roadmap.target_end_date, goal_id: roadmap.goal_id,
  });
  const s = useSubmit(onSave, () => onOpenChange(false), "Roadmap settings saved");
  const set = <K extends keyof RoadmapSettingsInput>(k: K, v: RoadmapSettingsInput[K]) => setForm((f) => ({ ...f, [k]: v }));
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!form.title.trim()) return s.setError("Title is required.");
    if (!form.study_days.length) return s.setError("Pick at least one study day.");
    void s.run({ ...form, title: form.title.trim() });
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>Roadmap settings</DialogTitle>
          <DialogDescription>The schedule is recalculated from these whenever you change them.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
          <Field label="Title" htmlFor="rs-title" required className="sm:col-span-2">
            <Input id="rs-title" value={form.title} onChange={(e) => set("title", e.target.value)} maxLength={200} />
          </Field>
          <Field label="Description" htmlFor="rs-desc" className="sm:col-span-2">
            <Textarea id="rs-desc" value={form.description ?? ""} onChange={(e) => set("description", e.target.value || null)} className="min-h-16" />
          </Field>
          <Field label="Hours per week" htmlFor="rs-hours">
            <Input id="rs-hours" type="number" min={0.5} max={80} step={0.5} value={form.hours_per_week} onChange={(e) => set("hours_per_week", Number(e.target.value))} />
          </Field>
          <Field label="Career goal" htmlFor="rs-goal">
            <NativeSelect id="rs-goal" value={form.goal_id ?? ""} onChange={(e) => set("goal_id", e.target.value || null)}>
              <option value="">No goal</option>
              {goals.data?.map((g) => <option key={g.id} value={g.id}>{g.title}</option>)}
            </NativeSelect>
          </Field>
          <fieldset className="sm:col-span-2">
            <legend className="mb-2 text-[0.8rem] font-medium">Study days</legend>
            <div className="flex flex-wrap gap-1.5">
              {WEEKDAYS.map((d) => {
                const on = form.study_days.includes(d.n);
                return (
                  <label key={d.n} className={cn("cursor-pointer rounded-md border px-2.5 py-1 text-xs transition-colors", on ? "border-primary bg-accent text-accent-foreground" : "hover:bg-muted")}>
                    <input type="checkbox" className="sr-only" checked={on}
                      onChange={() => set("study_days", on ? form.study_days.filter((x) => x !== d.n) : [...form.study_days, d.n].sort())} />
                    {d.short}
                  </label>
                );
              })}
            </div>
          </fieldset>
          <Field label="Start date" htmlFor="rs-start" hint="Defaults to the day you activate">
            <Input id="rs-start" type="date" value={form.start_date ?? ""} onChange={(e) => set("start_date", e.target.value || null)} />
          </Field>
          <Field label="Target end date" htmlFor="rs-end" hint="Used to show whether you're on track">
            <Input id="rs-end" type="date" value={form.target_end_date ?? ""} onChange={(e) => set("target_end_date", e.target.value || null)} />
          </Field>
          <ErrorLine error={s.error} />
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={s.busy}>Save</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Phase or module name editor. */
export function NameDialog({ title, initial, withSkill, open, onOpenChange, onSave }: {
  title: string; initial?: { title: string; topic?: string | null; skill_name?: string | null; description?: string | null }; withSkill?: boolean;
  open: boolean; onOpenChange: (o: boolean) => void; onSave: (v: { title: string; topic: string | null; skill_name: string | null; description: string | null }) => Promise<unknown>;
}) {
  const [name, setName] = useState(initial?.title ?? "");
  const [topic, setTopic] = useState(initial?.topic ?? "");
  const [skill, setSkill] = useState(initial?.skill_name ?? "");
  const [desc, setDesc] = useState(initial?.description ?? "");
  const s = useSubmit(onSave, () => onOpenChange(false), "Saved");
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader><DialogTitle>{title}</DialogTitle></DialogHeader>
        <form className="grid gap-4" noValidate onSubmit={(e) => {
          e.preventDefault();
          if (!name.trim()) return s.setError("Title is required.");
          void s.run({ title: name.trim(), topic: topic.trim() || null, skill_name: skill.trim() || null, description: desc.trim() || null });
        }}>
          <Field label="Title" htmlFor="nd-title" required><Input id="nd-title" value={name} onChange={(e) => setName(e.target.value)} maxLength={200} autoFocus /></Field>
          {withSkill && (
            <div className="grid grid-cols-2 gap-3">
              <Field label="Skill" htmlFor="nd-skill" hint="Links progress to gap analysis"><Input id="nd-skill" value={skill} onChange={(e) => setSkill(e.target.value)} maxLength={120} /></Field>
              <Field label="Topic" htmlFor="nd-topic"><Input id="nd-topic" value={topic} onChange={(e) => setTopic(e.target.value)} maxLength={120} /></Field>
            </div>
          )}
          <Field label="Description" htmlFor="nd-desc"><Textarea id="nd-desc" value={desc} onChange={(e) => setDesc(e.target.value)} className="min-h-16" /></Field>
          <ErrorLine error={s.error} />
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={s.busy}>Save</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

const TYPES = Object.keys(TASK_TYPE_LABEL) as TaskType[];

export function taskToInput(t?: RoadmapTask, defaults?: { skill_name?: string | null; topic?: string | null }): TaskInput {
  return {
    title: t?.title ?? "", description: t?.description ?? null, topic: t?.topic ?? defaults?.topic ?? null, task_type: t?.task_type ?? "learn",
    skill_name: t?.skill_name ?? defaults?.skill_name ?? null, estimated_minutes: t?.estimated_minutes ?? 60, is_milestone: t?.is_milestone ?? false,
    notes: t?.notes ?? null, resource_ids: t?.resources.map((r) => r.id) ?? [],
  };
}

export function TaskDialog({ task, defaults, open, onOpenChange, onSave }: {
  task?: RoadmapTask; defaults?: { skill_name?: string | null; topic?: string | null }; open: boolean;
  onOpenChange: (o: boolean) => void; onSave: (v: TaskInput) => Promise<unknown>;
}) {
  const [form, setForm] = useState<TaskInput>(() => taskToInput(task, defaults));
  const [resQuery, setResQuery] = useState("");
  const resources = useResources({ q: resQuery || undefined, limit: 30, sort: "title" });
  const s = useSubmit(onSave, () => onOpenChange(false), task ? "Task updated" : "Task added");
  const set = <K extends keyof TaskInput>(k: K, v: TaskInput[K]) => setForm((f) => ({ ...f, [k]: v }));
  const selected = new Set(form.resource_ids);
  const known = new Map((task?.resources ?? []).map((r) => [r.id, r.title]));
  resources.data?.items.forEach((r) => known.set(r.id, r.title));
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader><DialogTitle>{task ? "Edit task" : "Add a custom task"}</DialogTitle></DialogHeader>
        <form className="grid gap-4 sm:grid-cols-2" noValidate onSubmit={(e) => {
          e.preventDefault();
          if (!form.title.trim()) return s.setError("Title is required.");
          if (!Number.isInteger(form.estimated_minutes) || form.estimated_minutes < 1 || form.estimated_minutes > 6000) return s.setError("Estimate must be 1–6000 minutes.");
          void s.run({ ...form, title: form.title.trim(), is_milestone: form.is_milestone || form.task_type === "milestone" });
        }}>
          <Field label="Task" htmlFor="td-title" required className="sm:col-span-2">
            <Input id="td-title" value={form.title} onChange={(e) => set("title", e.target.value)} maxLength={300} autoFocus />
          </Field>
          <Field label="Type" htmlFor="td-type">
            <NativeSelect id="td-type" value={form.task_type} onChange={(e) => set("task_type", e.target.value as TaskType)}>
              {TYPES.map((t) => <option key={t} value={t}>{TASK_TYPE_LABEL[t]}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Estimated minutes" htmlFor="td-min">
            <Input id="td-min" type="number" min={1} max={6000} value={form.estimated_minutes} onChange={(e) => set("estimated_minutes", Number(e.target.value))} />
          </Field>
          <Field label="Skill" htmlFor="td-skill"><Input id="td-skill" value={form.skill_name ?? ""} onChange={(e) => set("skill_name", e.target.value || null)} maxLength={120} /></Field>
          <Field label="Topic" htmlFor="td-topic"><Input id="td-topic" value={form.topic ?? ""} onChange={(e) => set("topic", e.target.value || null)} maxLength={120} /></Field>
          <Field label="Description" htmlFor="td-desc" className="sm:col-span-2">
            <Textarea id="td-desc" value={form.description ?? ""} onChange={(e) => set("description", e.target.value || null)} className="min-h-16" />
          </Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input type="checkbox" checked={form.is_milestone} onChange={(e) => set("is_milestone", e.target.checked)} className="size-4 accent-[var(--primary)]" />
            Milestone (shown in monthly milestones)
          </label>
          <fieldset className="sm:col-span-2">
            <legend className="mb-2 text-[0.8rem] font-medium">Resources from your Learning Hub</legend>
            <Input value={resQuery} onChange={(e) => setResQuery(e.target.value)} placeholder="Search your library…" aria-label="Search resources" className="mb-2" />
            <div className="max-h-40 space-y-1 overflow-y-auto rounded-md border p-2">
              {[...known.entries()].length === 0 && <p className="px-1 py-2 text-xs text-muted-foreground">No resources yet. Add some in the Learning Hub.</p>}
              {[...known.entries()].map(([id, title]) => (
                <label key={id} className="flex items-center gap-2 rounded px-1 py-1 text-sm hover:bg-muted">
                  <input type="checkbox" checked={selected.has(id)} className="accent-[var(--primary)]"
                    onChange={() => set("resource_ids", selected.has(id) ? form.resource_ids.filter((x) => x !== id) : [...form.resource_ids, id])} />
                  <span className="truncate">{title}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <ErrorLine error={s.error} />
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={s.busy}>{task ? "Save" : "Add task"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function DeferDialog({ open, onOpenChange, onSave }: { open: boolean; onOpenChange: (o: boolean) => void; onSave: (date: string | null) => Promise<unknown> }) {
  const [date, setDate] = useState("");
  const s = useSubmit(onSave, () => onOpenChange(false), "Task deferred");
  const min = new Date().toLocaleDateString("en-CA");
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-sm">
        <DialogHeader>
          <DialogTitle>Defer task</DialogTitle>
          <DialogDescription>Pick a date to resume it, or leave empty to move it to the end of the plan.</DialogDescription>
        </DialogHeader>
        <form className="grid gap-4" onSubmit={(e) => { e.preventDefault(); void s.run(date || null); }}>
          <Field label="Resume on" htmlFor="defer-date"><Input id="defer-date" type="date" min={min} value={date} onChange={(e) => setDate(e.target.value)} /></Field>
          <ErrorLine error={s.error} />
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={s.busy}>Defer</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function NotesDialog({ task, open, onOpenChange, onSave }: { task: RoadmapTask; open: boolean; onOpenChange: (o: boolean) => void; onSave: (n: string | null) => Promise<unknown> }) {
  const [notes, setNotes] = useState(task.notes ?? "");
  const s = useSubmit(onSave, () => onOpenChange(false), "Notes saved");
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>Learning notes</DialogTitle><DialogDescription className="line-clamp-2">{task.title}</DialogDescription></DialogHeader>
        <form className="grid gap-4" onSubmit={(e) => { e.preventDefault(); void s.run(notes.trim() || null); }}>
          <Textarea value={notes} onChange={(e) => setNotes(e.target.value)} className="min-h-40" aria-label="Notes" autoFocus />
          <ErrorLine error={s.error} />
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={s.busy}>Save notes</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function PrerequisitesDialog({ task, roadmap, open, onOpenChange, onSave }: {
  task: RoadmapTask; roadmap: Roadmap; open: boolean; onOpenChange: (o: boolean) => void; onSave: (ids: string[]) => Promise<unknown>;
}) {
  const [ids, setIds] = useState<string[]>(task.prerequisite_ids);
  const s = useSubmit(onSave, () => onOpenChange(false), "Prerequisites saved");
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Prerequisites</DialogTitle>
          <DialogDescription>Tasks that must be finished before “{task.title}”. The schedule respects these, and circular dependencies are refused.</DialogDescription>
        </DialogHeader>
        <div className="max-h-[50vh] space-y-3 overflow-y-auto">
          {roadmap.phases.map((ph) => (
            <div key={ph.id}>
              <p className="mb-1 text-xs font-medium text-muted-foreground">{ph.title}</p>
              {ph.modules.flatMap((m) => m.tasks).filter((t) => t.id !== task.id).map((t) => (
                <label key={t.id} className="flex items-center gap-2 rounded px-1 py-1 text-sm hover:bg-muted">
                  <input type="checkbox" className="accent-[var(--primary)]" checked={ids.includes(t.id)}
                    onChange={() => setIds((x) => (x.includes(t.id) ? x.filter((i) => i !== t.id) : [...x, t.id]))} />
                  <span className="truncate">{t.title}</span>
                </label>
              ))}
            </div>
          ))}
        </div>
        <ErrorLine error={s.error} />
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button onClick={() => void s.run(ids)} loading={s.busy}>Save</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
