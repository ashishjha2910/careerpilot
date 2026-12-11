import { useQueryClient } from "@tanstack/react-query";
import { Columns3, MoreHorizontal, Pencil, Plus, Route, Star, Target, Trash2, Wrench } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, ConfirmDialog, EmptyState, ErrorState, InfoTip, PageHeader } from "@/components/common";
import { SeverityBadge } from "@/components/learning/shared";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
  Progress, Tabs, TabsContent, TabsList, TabsTrigger, Tooltip,
} from "@/components/ui/misc";
import { lkeys, useGoalComparison, useGoals, useLearningMutation } from "@/hooks/learning";
import { formatDate, humanize } from "@/lib/format";
import { minutesLabel } from "@/lib/learning";
import { errorMessage } from "@/services/api";
import { goalsApi, roadmapsApi } from "@/services/learningApi";
import type { Goal } from "@/services/learningTypes";
import { AddGoalDialog, GoalFormDialog, SkillRequirementsDialog } from "./GoalDialogs";

export function GoalsPage() {
  const goals = useGoals();
  const [adding, setAdding] = useState(false);
  const [tab, setTab] = useState("goals");
  const count = goals.data?.length ?? 0;
  return (
    <>
      <PageHeader title="Career goals"
        description="The roles you're working towards. Required skills are compared with your profile. Nothing is assumed about your level."
        actions={<Button onClick={() => setAdding(true)}><Plus /> Add goal</Button>} />
      {goals.isPending && <div className="grid gap-4 lg:grid-cols-2"><CardSkeleton rows={5} /><CardSkeleton rows={5} /></div>}
      {goals.isError && <ErrorState error={goals.error} onRetry={() => goals.refetch()} />}
      {goals.data && count === 0 && (
        <Card><EmptyState icon={Target} title="No career goals yet"
          description="Start from a template like Cloud Engineer or CDN / WAF Engineer, or define your own. You can edit every skill requirement."
          action={<Button onClick={() => setAdding(true)}><Plus /> Add your first goal</Button>} /></Card>
      )}
      {goals.data && count > 0 && (
        <Tabs value={tab} onValueChange={setTab}>
          <TabsList>
            <TabsTrigger value="goals">Goals <span className="text-xs text-muted-foreground">{count}</span></TabsTrigger>
            <TabsTrigger value="compare" disabled={count < 2}><Columns3 className="size-3.5" /> Compare paths</TabsTrigger>
          </TabsList>
          <TabsContent value="goals">
            <div className="grid gap-4 xl:grid-cols-2">{goals.data.map((g) => <GoalCard key={g.id} goal={g} />)}</div>
          </TabsContent>
          <TabsContent value="compare"><CompareView enabled={tab === "compare"} /></TabsContent>
        </Tabs>
      )}
      <AddGoalDialog open={adding} onOpenChange={setAdding} />
    </>
  );
}

function GoalCard({ goal }: { goal: Goal }) {
  const [editing, setEditing] = useState(false);
  const [editingSkills, setEditingSkills] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const makePrimary = useLearningMutation(goalsApi.makePrimary);
  const remove = useLearningMutation(goalsApi.remove);
  const createRoadmap = useLearningMutation(roadmapsApi.create);
  const required = goal.skills.filter((s) => s.importance === "required");
  const optional = goal.skills.filter((s) => s.importance === "optional");

  const planFromGaps = async () => {
    try {
      const rm = await createRoadmap.mutateAsync({ mode: "from_goal", goal_id: goal.id });
      qc.setQueryData(lkeys.roadmap(rm.id), rm);
      toast.success("Draft roadmap created from your gaps", { description: "Review it, then activate it." });
      navigate(`/roadmaps/${rm.id}`);
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <Card className="flex flex-col">
      <CardHeader className="flex-row items-start gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle className="text-base">{goal.title}</CardTitle>
            {goal.is_primary && <Badge><Star className="fill-current" /> Primary</Badge>}
            {goal.status !== "active" && <Badge variant="outline">{humanize(goal.status)}</Badge>}
          </div>
          <CardDescription className="mt-1">
            Priority {goal.priority}{goal.target_date ? ` · target ${formatDate(goal.target_date)}` : ""}
            {goal.min_experience_years != null && Number(goal.min_experience_years) > 0 ? ` · ${Number(goal.min_experience_years)}+ yrs experience` : ""}
          </CardDescription>
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger asChild><Button size="icon-sm" variant="ghost" aria-label="Goal actions"><MoreHorizontal /></Button></DropdownMenuTrigger>
          <DropdownMenuContent>
            {!goal.is_primary && <DropdownMenuItem onSelect={() => makePrimary.mutate(goal.id, { onSuccess: () => toast.success(`${goal.title} is now your primary goal`) })}><Star /> Make primary</DropdownMenuItem>}
            <DropdownMenuItem onSelect={() => setEditing(true)}><Pencil /> Edit details</DropdownMenuItem>
            <DropdownMenuItem onSelect={() => setEditingSkills(true)}><Wrench /> Edit required skills</DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={() => setDeleting(true)} className="text-destructive focus:text-destructive"><Trash2 /> Delete</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </CardHeader>
      <CardContent className="flex-1 space-y-4">
        {goal.description && <p className="text-sm text-foreground/80">{goal.description}</p>}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <span className="flex items-center gap-1.5 font-medium">Required skills at target
              <InfoTip>Share of required skills where your profile level already meets the target. A skills figure, not a hiring prediction.</InfoTip>
            </span>
            <span className="tabular-nums text-muted-foreground">{goal.coverage.required_met}/{goal.coverage.required_total} · {goal.coverage.percent}%</span>
          </div>
          <Progress value={goal.coverage.percent} label="Required skill coverage" />
        </div>
        {goal.skills.length === 0 ? (
          <button onClick={() => setEditingSkills(true)} className="w-full rounded-md border border-dashed px-3 py-4 text-sm text-muted-foreground hover:bg-muted/50">
            Add the skills this role needs
          </button>
        ) : (
          <div className="space-y-2">
            <SkillChips label="Required" skills={required} />
            {optional.length > 0 && <SkillChips label="Optional" skills={optional} />}
          </div>
        )}
        {goal.certification_recommendations.length > 0 && (
          <p className="text-xs text-muted-foreground"><span className="font-medium text-foreground/80">Certifications to consider:</span> {goal.certification_recommendations.join(" · ")}</p>
        )}
      </CardContent>
      <CardFooter className="flex-wrap gap-2">
        <span className="mr-auto text-xs text-muted-foreground">{goal.roadmap_count} roadmap{goal.roadmap_count === 1 ? "" : "s"}</span>
        <Button size="sm" variant="outline" asChild><Link to={`/skills?goal=${goal.id}`}>View gaps</Link></Button>
        <Button size="sm" variant="outline" onClick={planFromGaps} loading={createRoadmap.isPending} disabled={goal.skills.length === 0}>
          <Route /> Plan from gaps
        </Button>
      </CardFooter>
      {editing && <GoalFormDialog open onOpenChange={(o) => !o && setEditing(false)} goal={goal} />}
      {editingSkills && <SkillRequirementsDialog open onOpenChange={(o) => !o && setEditingSkills(false)} goal={goal} />}
      <ConfirmDialog open={deleting} onOpenChange={setDeleting} destructive confirmLabel="Delete goal" title={`Delete “${goal.title}”?`}
        description="Its skill requirements are removed. Roadmaps linked to it are kept but unlinked."
        onConfirm={async () => {
          try { await remove.mutateAsync(goal.id); toast.success("Goal deleted"); } catch (err) { toast.error(errorMessage(err)); }
        }} />
    </Card>
  );
}

function SkillChips({ label, skills }: { label: string; skills: Goal["skills"] }) {
  return (
    <div>
      <p className="mb-1 text-[0.7rem] font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
      <ul className="flex flex-wrap gap-1.5">
        {skills.map((s) => (
          <li key={s.id}>
            <Tooltip content={<>Your profile: <b>{s.current_level === "none" ? "not listed" : humanize(s.current_level)}</b> · target: <b>{humanize(s.required_level)}</b></>}>
              <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs ${s.gap === 0 ? "border-success/40 bg-success/8" : s.gap >= 2 ? "border-destructive/30 bg-destructive/5" : "bg-card"}`}>
                <span className={`size-1.5 rounded-full ${s.gap === 0 ? "bg-success" : s.gap >= 2 ? "bg-destructive" : "bg-warning"}`} aria-hidden />
                {s.skill_name}
                <span className="sr-only">{s.gap === 0 ? "(met)" : `(gap ${s.gap})`}</span>
              </span>
            </Tooltip>
          </li>
        ))}
      </ul>
    </div>
  );
}

function CompareView({ enabled }: { enabled: boolean }) {
  const cmp = useGoalComparison(enabled);
  if (cmp.isPending) return <CardSkeleton rows={6} />;
  if (cmp.isError) return <ErrorState error={cmp.error} onRetry={() => cmp.refetch()} />;
  const goals = cmp.data;
  const skills = Array.from(new Set(goals.flatMap((g) => Object.keys(g.skills)))).sort((a, b) => a.localeCompare(b));
  return (
    <Card className="overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-sm">
          <thead className="bg-muted/50 text-left text-xs text-muted-foreground">
            <tr>
              <th className="sticky left-0 bg-muted/50 px-4 py-3 font-medium">Skill</th>
              {goals.map((g) => <th key={g.goal_id} className="px-4 py-3 font-medium text-foreground">{g.title}{g.is_primary && <Star className="ml-1 inline size-3 fill-current text-primary" aria-label="primary" />}</th>)}
            </tr>
          </thead>
          <tbody className="divide-y">
            <Row label="Required skills at target">{goals.map((g) => <td key={g.goal_id} className="px-4 py-2.5 font-medium tabular-nums">{g.coverage.percent}% <span className="text-xs font-normal text-muted-foreground">({g.coverage.required_met}/{g.coverage.required_total})</span></td>)}</Row>
            <Row label="High gaps">{goals.map((g) => <td key={g.goal_id} className="px-4 py-2.5 tabular-nums">{g.gaps_by_severity.high ?? 0}</td>)}</Row>
            <Row label={<span className="inline-flex items-center gap-1">Roadmap time left <InfoTip>Estimated from task estimates in linked roadmaps.</InfoTip></span>}>
              {goals.map((g) => <td key={g.goal_id} className="px-4 py-2.5 tabular-nums">{g.remaining_roadmap_hours != null ? minutesLabel(g.remaining_roadmap_hours * 60) : <span className="text-muted-foreground">No roadmap</span>}</td>)}
            </Row>
            <Row label="Estimated finish">{goals.map((g) => <td key={g.goal_id} className="px-4 py-2.5">{g.estimated_completion ? formatDate(g.estimated_completion) : "—"}</td>)}</Row>
            {skills.map((s) => (
              <Row key={s} label={s}>{goals.map((g) => <td key={g.goal_id} className="px-4 py-2">{g.skills[s] ? <SeverityBadge severity={g.skills[s]} /> : <span className="text-xs text-muted-foreground">Not needed</span>}</td>)}</Row>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function Row({ label, children }: { label: ReactNode; children: ReactNode }) {
  return <tr><th scope="row" className="sticky left-0 bg-card px-4 py-2.5 text-left font-normal text-muted-foreground">{label}</th>{children}</tr>;
}

