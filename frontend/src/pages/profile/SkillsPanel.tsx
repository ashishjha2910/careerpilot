import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, BookOpen, FlaskConical, Pencil, Plus, Sparkles, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { ConfirmDialog, EmptyState, Field } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";
import { Tooltip } from "@/components/ui/misc";
import { useDebounced, useSkillMutations } from "@/hooks/queries";
import { toNumber } from "@/lib/format";
import { errorMessage } from "@/services/api";
import { profileApi } from "@/services/endpoints";
import type { Proficiency, ProfileSkill } from "@/services/types";

export const PROFICIENCY: Record<Proficiency, { label: string; description: string; icon: typeof BadgeCheck; tone: string }> = {
  verified: {
    label: "Verified experience",
    description: "Used professionally or in substantial work you can evidence. Safe to claim on a resume.",
    icon: BadgeCheck,
    tone: "text-success",
  },
  practical_exposure: {
    label: "Practical exposure",
    description: "Hands-on use in projects, coursework or an internship, but not deep expertise.",
    icon: FlaskConical,
    tone: "text-primary",
  },
  learning: {
    label: "Currently learning",
    description: "Actively studying. Shown as 'learning', never claimed as experience.",
    icon: BookOpen,
    tone: "text-[color-mix(in_oklch,var(--warning),black_25%)] dark:text-warning",
  },
};

const ORDER: Proficiency[] = ["verified", "practical_exposure", "learning"];

function SkillForm({ skill, open, onOpenChange }: { skill?: ProfileSkill; open: boolean; onOpenChange: (o: boolean) => void }) {
  const [name, setName] = useState(skill?.skill_name ?? "");
  const [category, setCategory] = useState(skill?.category ?? "");
  const [proficiency, setProficiency] = useState<Proficiency>(skill?.proficiency ?? "practical_exposure");
  const [years, setYears] = useState(skill?.years_experience ?? "");
  const [evidence, setEvidence] = useState(skill?.evidence ?? "");
  const [error, setError] = useState<string | null>(null);
  const { save } = useSkillMutations();

  const q = useDebounced(name.trim(), 200);
  const suggestions = useQuery({ queryKey: ["skills", q], queryFn: () => profileApi.searchSkills(q), enabled: open && q.length > 0, staleTime: 60_000 });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!name.trim()) return setError("Skill name is required.");
    const yrs = years === "" ? null : toNumber(years);
    if (yrs !== null && (yrs < 0 || yrs > 60)) return setError("Years must be between 0 and 60.");
    try {
      await save.mutateAsync({
        id: skill?.id,
        body: { skill_name: name.trim(), category: category.trim() || null, proficiency, years_experience: yrs, evidence: evidence.trim() || null },
      });
      toast.success(skill ? "Skill updated" : `${name.trim()} added`);
      onOpenChange(false);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{skill ? "Edit skill" : "Add a skill"}</DialogTitle>
          <DialogDescription>Pick the level honestly. Matching and resume generation depend on it.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
          <Field label="Skill" htmlFor="skill-name" required>
            <Input id="skill-name" value={name} onChange={(e) => setName(e.target.value)} list="skill-suggestions" autoComplete="off" placeholder="e.g. Python" maxLength={120} />
            <datalist id="skill-suggestions">{suggestions.data?.map((s) => <option key={s.id} value={s.name} />)}</datalist>
          </Field>
          <Field label="Category" htmlFor="skill-category" hint="Optional, e.g. Cloud, Language, Security">
            <Input id="skill-category" value={category} onChange={(e) => setCategory(e.target.value)} maxLength={60} />
          </Field>
          <fieldset className="sm:col-span-2">
            <legend className="mb-2 text-[0.8rem] font-medium">Proficiency <span className="text-destructive">*</span></legend>
            <div className="grid gap-2 sm:grid-cols-3">
              {ORDER.map((p) => {
                const meta = PROFICIENCY[p];
                return (
                  <label key={p} className={`flex cursor-pointer flex-col gap-1 rounded-lg border p-3 transition-colors ${proficiency === p ? "border-primary bg-accent/60" : "hover:bg-muted/60"}`}>
                    <span className="flex items-center gap-2 text-sm font-medium">
                      <input type="radio" name="proficiency" value={p} checked={proficiency === p} onChange={() => setProficiency(p)} className="accent-[var(--primary)]" />
                      {meta.label}
                    </span>
                    <span className="text-xs leading-snug text-muted-foreground">{meta.description}</span>
                  </label>
                );
              })}
            </div>
          </fieldset>
          <Field label="Years of use" htmlFor="skill-years" hint="Optional">
            <Input id="skill-years" type="number" min={0} max={60} step={0.5} value={years} onChange={(e) => setYears(e.target.value)} />
          </Field>
          <Field label="Evidence" htmlFor="skill-evidence" hint="Where you used it. Helps the AI cite real experience." className="sm:col-span-2">
            <Textarea id="skill-evidence" value={evidence} onChange={(e) => setEvidence(e.target.value)} className="min-h-16" placeholder="e.g. Wrote Python scripts to automate WAF rule audits during internship" />
          </Field>
          {error && <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive sm:col-span-2" role="alert">{error}</p>}
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={save.isPending}>{skill ? "Save changes" : "Add skill"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function SkillsPanel({ skills }: { skills: ProfileSkill[] }) {
  const [editing, setEditing] = useState<ProfileSkill | "new" | null>(null);
  const [deleting, setDeleting] = useState<ProfileSkill | null>(null);
  const { remove } = useSkillMutations();

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="max-w-2xl text-sm text-muted-foreground">
          Skills you don't have are simply left out. The matching engine treats each level differently, and generated resumes never present "learning" skills as experience.
        </p>
        <Button size="sm" onClick={() => setEditing("new")}><Plus /> Add skill</Button>
      </div>

      {skills.length === 0 ? (
        <Card><EmptyState icon={Sparkles} title="No skills yet" description="Start with the tools and technologies you've actually used, e.g. Python, Linux, Akamai, Spring Boot."
          action={<Button variant="outline" size="sm" onClick={() => setEditing("new")}><Plus /> Add your first skill</Button>} /></Card>
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          {ORDER.map((level) => {
            const meta = PROFICIENCY[level];
            const list = skills.filter((s) => s.proficiency === level);
            return (
              <Card key={level}>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2"><meta.icon className={`size-4 ${meta.tone}`} aria-hidden />{meta.label}<span className="ml-auto text-xs font-normal text-muted-foreground">{list.length}</span></CardTitle>
                  <CardDescription>{meta.description}</CardDescription>
                </CardHeader>
                <CardContent>
                  {list.length === 0 ? (
                    <p className="rounded-md border border-dashed px-3 py-4 text-center text-xs text-muted-foreground">None yet</p>
                  ) : (
                    <ul className="flex flex-wrap gap-1.5">
                      {list.map((s) => (
                        <li key={s.id} className="group inline-flex items-center gap-1 rounded-md border bg-card py-1 pl-2 pr-1 text-sm">
                          <Tooltip content={[s.category, s.years_experience ? `${toNumber(s.years_experience)} yrs` : null, s.evidence].filter(Boolean).join(" · ") || "No details added"}>
                            <span className="cursor-default">{s.skill_name}</span>
                          </Tooltip>
                          <button onClick={() => setEditing(s)} className="rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground" aria-label={`Edit ${s.skill_name}`}><Pencil className="size-3" /></button>
                          <button onClick={() => setDeleting(s)} className="rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-destructive" aria-label={`Remove ${s.skill_name}`}><Trash2 className="size-3" /></button>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {editing && <SkillForm key={editing === "new" ? "new" : editing.id} skill={editing === "new" ? undefined : editing} open onOpenChange={(o) => !o && setEditing(null)} />}
      <ConfirmDialog open={!!deleting} onOpenChange={(o) => !o && setDeleting(null)} destructive confirmLabel="Remove"
        title={`Remove ${deleting?.skill_name ?? "skill"}?`} description="It will no longer count towards job matches."
        onConfirm={async () => {
          if (!deleting) return;
          try {
            await remove.mutateAsync(deleting.id);
            toast.success("Skill removed");
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }} />
    </div>
  );
}
