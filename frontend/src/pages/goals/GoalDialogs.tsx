import { Check, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { Field } from "@/components/common";
import { TagInput } from "@/components/common/TagInput";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Skeleton, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/misc";
import { useGoalTemplates, useLearningMutation } from "@/hooks/learning";
import { toNumber } from "@/lib/format";
import { LEVEL_LABEL } from "@/lib/learning";
import { errorMessage } from "@/services/api";
import { goalsApi } from "@/services/learningApi";
import type { Goal, GoalInput, GoalSkillInput, GoalStatus, Importance, Level } from "@/services/learningTypes";

const STATUSES: GoalStatus[] = ["exploring", "active", "paused", "achieved", "archived"];
const LEVELS: Level[] = ["learning", "practical_exposure", "verified"];

export function goalToInput(g?: Goal): GoalInput {
  return {
    title: g?.title ?? "", description: g?.description ?? null, priority: g?.priority ?? 3, status: g?.status ?? "active",
    target_date: g?.target_date ?? null, preferred_locations: g?.preferred_locations ?? [],
    min_experience_years: toNumber(g?.min_experience_years), experience_notes: g?.experience_notes ?? null,
    certification_recommendations: g?.certification_recommendations ?? [],
  };
}

function GoalFields({ form, set }: { form: GoalInput; set: <K extends keyof GoalInput>(k: K, v: GoalInput[K]) => void }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <Field label="Job title" htmlFor="g-title" required className="sm:col-span-2">
        <Input id="g-title" value={form.title} onChange={(e) => set("title", e.target.value)} maxLength={200} placeholder="e.g. Cloud Engineer" />
      </Field>
      <Field label="Description" htmlFor="g-desc" className="sm:col-span-2">
        <Textarea id="g-desc" value={form.description ?? ""} onChange={(e) => set("description", e.target.value || null)} className="min-h-16" />
      </Field>
      <Field label="Priority" htmlFor="g-priority" hint="1 is highest">
        <NativeSelect id="g-priority" value={form.priority} onChange={(e) => set("priority", Number(e.target.value))}>
          {[1, 2, 3, 4, 5].map((p) => <option key={p} value={p}>{p}</option>)}
        </NativeSelect>
      </Field>
      <Field label="Status" htmlFor="g-status">
        <NativeSelect id="g-status" value={form.status} onChange={(e) => set("status", e.target.value as GoalStatus)}>
          {STATUSES.map((s) => <option key={s} value={s}>{s[0].toUpperCase() + s.slice(1)}</option>)}
        </NativeSelect>
      </Field>
      <Field label="Target date" htmlFor="g-target">
        <Input id="g-target" type="date" value={form.target_date ?? ""} onChange={(e) => set("target_date", e.target.value || null)} />
      </Field>
      <Field label="Experience expected (years)" htmlFor="g-exp">
        <Input id="g-exp" type="number" min={0} max={50} step={0.5} value={form.min_experience_years ?? ""}
          onChange={(e) => set("min_experience_years", e.target.value === "" ? null : Number(e.target.value))} />
      </Field>
      <Field label="Preferred locations" htmlFor="g-loc" className="sm:col-span-2">
        <TagInput id="g-loc" value={form.preferred_locations} onChange={(v) => set("preferred_locations", v)} placeholder="Noida, Bengaluru, Remote…" />
      </Field>
      <Field label="Certifications to consider" htmlFor="g-certs" className="sm:col-span-2" hint="Names only; cost and exam details are tracked per certification later.">
        <TagInput id="g-certs" value={form.certification_recommendations} onChange={(v) => set("certification_recommendations", v)} />
      </Field>
      <Field label="Experience notes" htmlFor="g-expnotes" className="sm:col-span-2">
        <Textarea id="g-expnotes" value={form.experience_notes ?? ""} onChange={(e) => set("experience_notes", e.target.value || null)} className="min-h-16" />
      </Field>
    </div>
  );
}

export function GoalFormDialog({ open, onOpenChange, goal }: { open: boolean; onOpenChange: (o: boolean) => void; goal?: Goal }) {
  const [form, setForm] = useState<GoalInput>(() => goalToInput(goal));
  const [error, setError] = useState<string | null>(null);
  const save = useLearningMutation((body: GoalInput) => (goal ? goalsApi.update(goal.id, body) : goalsApi.create(body)));
  const set = <K extends keyof GoalInput>(k: K, v: GoalInput[K]) => setForm((f) => ({ ...f, [k]: v }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!form.title.trim()) return setError("Job title is required.");
    try {
      await save.mutateAsync({ ...form, title: form.title.trim() });
      toast.success(goal ? "Goal updated" : "Goal created");
      onOpenChange(false);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader><DialogTitle>{goal ? "Edit goal" : "New career goal"}</DialogTitle></DialogHeader>
        <form onSubmit={submit} className="space-y-4" noValidate>
          <GoalFields form={form} set={set} />
          {error && <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive" role="alert">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={save.isPending}>{goal ? "Save" : "Create goal"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function AddGoalDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const templates = useGoalTemplates(open);
  const add = useLearningMutation((key: string) => goalsApi.fromTemplate(key));
  const [custom, setCustom] = useState(false);
  if (custom) return <GoalFormDialog open={open} onOpenChange={(o) => { if (!o) setCustom(false); onOpenChange(o); }} />;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <DialogTitle>Add a career goal</DialogTitle>
          <DialogDescription>Templates are generic starting points. Review the skills and levels afterwards; they're yours to edit.</DialogDescription>
        </DialogHeader>
        <Tabs defaultValue="templates">
          <TabsList><TabsTrigger value="templates">From a template</TabsTrigger><TabsTrigger value="custom">Custom</TabsTrigger></TabsList>
          <TabsContent value="templates">
            {templates.isPending && <div className="grid gap-3 sm:grid-cols-2">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-28" />)}</div>}
            {templates.isError && <p className="text-sm text-destructive">{errorMessage(templates.error)}</p>}
            <div className="grid max-h-[55vh] gap-3 overflow-y-auto sm:grid-cols-2">
              {templates.data?.map((t) => (
                <Card key={t.key} className="flex flex-col gap-2 p-4">
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-medium">{t.title}</p>
                    {t.already_added && <Badge variant="success"><Check /> Added</Badge>}
                  </div>
                  <p className="text-xs text-muted-foreground">{t.description}</p>
                  <p className="text-xs"><span className="text-muted-foreground">Required:</span> {t.required.map((s) => s.skill).join(", ")}</p>
                  <Button size="sm" variant={t.already_added ? "outline" : "default"} className="mt-auto self-start" disabled={t.already_added}
                    loading={add.isPending && add.variables === t.key}
                    onClick={async () => {
                      try {
                        await add.mutateAsync(t.key);
                        toast.success(`${t.title} added`, { description: "Check the skill levels match what you need." });
                        onOpenChange(false);
                      } catch (err) {
                        toast.error(errorMessage(err));
                      }
                    }}>
                    <Plus /> Use template
                  </Button>
                </Card>
              ))}
            </div>
          </TabsContent>
          <TabsContent value="custom">
            <p className="mb-3 text-sm text-muted-foreground">Define a goal from scratch, then add its skills.</p>
            <Button onClick={() => setCustom(true)}><Plus /> Create custom goal</Button>
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}

interface Row extends GoalSkillInput { key: string }

export function SkillRequirementsDialog({ open, onOpenChange, goal }: { open: boolean; onOpenChange: (o: boolean) => void; goal: Goal }) {
  const [rows, setRows] = useState<Row[]>(() => goal.skills.map((s) => ({
    key: s.id, skill_name: s.skill_name, importance: s.importance, required_level: s.required_level, notes: s.notes,
  })));
  const [error, setError] = useState<string | null>(null);
  const save = useLearningMutation((skills: GoalSkillInput[]) => goalsApi.replaceSkills(goal.id, skills));
  const update = (key: string, patch: Partial<Row>) => setRows((rs) => rs.map((r) => (r.key === key ? { ...r, ...patch } : r)));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const cleaned = rows.filter((r) => r.skill_name.trim());
    const names = cleaned.map((r) => r.skill_name.trim().toLowerCase());
    if (new Set(names).size !== names.length) return setError("Each skill can only be listed once.");
    try {
      await save.mutateAsync(cleaned.map(({ key: _key, ...r }) => ({ ...r, skill_name: r.skill_name.trim() })));
      toast.success("Skill requirements saved");
      onOpenChange(false);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <DialogTitle>Required skills: {goal.title}</DialogTitle>
          <DialogDescription>
            Target levels use your profile's scale: {LEVELS.map((l) => LEVEL_LABEL[l]).join(" → ")}. Gaps are measured against your profile, never guessed.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-3" noValidate>
          <div className="max-h-[50vh] space-y-2 overflow-y-auto pr-1">
            <div className="hidden grid-cols-[1fr_8rem_10rem_2rem] gap-2 px-1 text-xs text-muted-foreground sm:grid">
              <span>Skill</span><span>Importance</span><span>Target level</span><span />
            </div>
            {rows.map((r) => (
              <div key={r.key} className="grid grid-cols-[1fr_auto] gap-2 sm:grid-cols-[1fr_8rem_10rem_2rem]">
                <Input aria-label="Skill" value={r.skill_name} onChange={(e) => update(r.key, { skill_name: e.target.value })} placeholder="e.g. Terraform" maxLength={120}
                  className="col-span-2 sm:col-span-1" />
                <NativeSelect aria-label="Importance" value={r.importance} onChange={(e) => update(r.key, { importance: e.target.value as Importance })}>
                  <option value="required">Required</option><option value="optional">Optional</option>
                </NativeSelect>
                <NativeSelect aria-label="Target level" value={r.required_level} onChange={(e) => update(r.key, { required_level: e.target.value as Level })}>
                  {LEVELS.map((l) => <option key={l} value={l}>{LEVEL_LABEL[l]}</option>)}
                </NativeSelect>
                <Button type="button" size="icon-sm" variant="ghost" onClick={() => setRows((rs) => rs.filter((x) => x.key !== r.key))} aria-label={`Remove ${r.skill_name || "row"}`}><Trash2 /></Button>
              </div>
            ))}
          </div>
          <Button type="button" variant="outline" size="sm"
            onClick={() => setRows((rs) => [...rs, { key: crypto.randomUUID(), skill_name: "", importance: "required", required_level: "practical_exposure" }])}>
            <Plus /> Add skill
          </Button>
          {error && <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive" role="alert">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={save.isPending}>Save skills</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
