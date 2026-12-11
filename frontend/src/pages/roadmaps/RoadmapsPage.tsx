import { useQueryClient } from "@tanstack/react-query";
import { Plus, Route, Sparkles } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, EmptyState, ErrorState, Field, PageHeader } from "@/components/common";
import { TodayPanel } from "@/components/learning/shared";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, NativeSelect } from "@/components/ui/input";
import { Progress, Skeleton, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/misc";
import { lkeys, useGoals, useLearningMutation, useRoadmapTemplates, useRoadmaps } from "@/hooks/learning";
import { formatDate, humanize } from "@/lib/format";
import { minutesLabel } from "@/lib/learning";
import { errorMessage } from "@/services/api";
import { roadmapsApi } from "@/services/learningApi";
import type { PathStatus, RoadmapCreateInput } from "@/services/learningTypes";

export const STATUS_VARIANT: Record<PathStatus, "default" | "secondary" | "outline" | "success" | "warning"> = {
  draft: "warning", active: "default", paused: "secondary", completed: "success", archived: "outline",
};

export function RoadmapsPage() {
  const roadmaps = useRoadmaps();
  const [creating, setCreating] = useState(false);
  const list = roadmaps.data ?? [];
  const visible = list.filter((r) => r.status !== "archived");
  const archived = list.filter((r) => r.status === "archived");
  return (
    <>
      <PageHeader title="Learning roadmap" description="Phases, modules and tasks with an estimated daily and weekly plan. Templates start as drafts for you to review."
        actions={<Button onClick={() => setCreating(true)}><Plus /> New roadmap</Button>} />
      <div className="grid gap-4 lg:grid-cols-[1fr_1.1fr]">
        <div className="space-y-3">
          {roadmaps.isPending && <><CardSkeleton rows={2} /><CardSkeleton rows={2} /></>}
          {roadmaps.isError && <ErrorState error={roadmaps.error} onRetry={() => roadmaps.refetch()} />}
          {roadmaps.data && visible.length === 0 && (
            <Card><EmptyState icon={Route} title="No roadmaps yet" description="Start from the Cloud / Infrastructure, Backend or Security Operations template, or build one from a goal's skill gaps."
              action={<Button onClick={() => setCreating(true)}><Plus /> Create a roadmap</Button>} /></Card>
          )}
          {visible.map((r) => (
            <Link key={r.id} to={`/roadmaps/${r.id}`} className="block rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              <Card className="space-y-3 p-4 transition-colors hover:border-ring/40">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate font-medium">{r.title}</p>
                    <p className="truncate text-xs text-muted-foreground">{r.goal_title ? `For ${r.goal_title} · ` : ""}{Number(r.hours_per_week)} h/week</p>
                  </div>
                  <Badge variant={STATUS_VARIANT[r.status]}>{r.status === "draft" ? "Draft: needs review" : humanize(r.status)}</Badge>
                </div>
                <Progress value={r.progress.percent} label={`${r.title} progress`} />
                <div className="flex flex-wrap justify-between gap-2 text-xs text-muted-foreground">
                  <span className="tabular-nums">{r.progress.percent}% · {r.progress.tasks_completed}/{r.progress.tasks_total - r.progress.tasks_skipped} tasks</span>
                  <span className="tabular-nums">{minutesLabel(r.spent_minutes)} recorded{r.estimated_completion && r.status !== "completed" ? ` · est. finish ${formatDate(r.estimated_completion)}` : ""}</span>
                </div>
              </Card>
            </Link>
          ))}
          {archived.length > 0 && <p className="text-xs text-muted-foreground">{archived.length} archived roadmap{archived.length === 1 ? "" : "s"} hidden. Open one by searching for it.</p>}
        </div>
        <TodayPanel />
      </div>
      {creating && <NewRoadmapDialog open onOpenChange={(o) => !o && setCreating(false)} />}
    </>
  );
}

export function NewRoadmapDialog({ open, onOpenChange, goalId }: { open: boolean; onOpenChange: (o: boolean) => void; goalId?: string }) {
  const templates = useRoadmapTemplates(open);
  const goals = useGoals();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const create = useLearningMutation(roadmapsApi.create);
  const [goal, setGoal] = useState(goalId ?? "");
  const [hours, setHours] = useState("");
  const [title, setTitle] = useState("");

  const go = async (body: RoadmapCreateInput) => {
    try {
      const rm = await create.mutateAsync({ ...body, goal_id: body.goal_id ?? (goal || undefined), hours_per_week: hours ? Number(hours) : undefined });
      qc.setQueryData(lkeys.roadmap(rm.id), rm);
      toast.success("Draft roadmap created", { description: "Review the plan, adjust it, then activate it." });
      onOpenChange(false);
      navigate(`/roadmaps/${rm.id}`);
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const blank = (e: FormEvent) => {
    e.preventDefault();
    if (title.trim()) void go({ mode: "blank", title: title.trim() });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <DialogTitle>New roadmap</DialogTitle>
          <DialogDescription>Every option creates a draft. Nothing becomes your active plan until you approve it.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Link to a career goal" htmlFor="nr-goal">
            <NativeSelect id="nr-goal" value={goal} onChange={(e) => setGoal(e.target.value)}>
              <option value="">No goal</option>
              {goals.data?.map((g) => <option key={g.id} value={g.id}>{g.title}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Hours per week" htmlFor="nr-hours" hint="Leave empty to use the template's suggestion">
            <Input id="nr-hours" type="number" min={1} max={80} value={hours} onChange={(e) => setHours(e.target.value)} />
          </Field>
        </div>
        <Tabs defaultValue="template">
          <TabsList>
            <TabsTrigger value="template">Template</TabsTrigger>
            <TabsTrigger value="gaps">From goal gaps</TabsTrigger>
            <TabsTrigger value="blank">Blank</TabsTrigger>
          </TabsList>
          <TabsContent value="template" className="space-y-3">
            {templates.isPending && <Skeleton className="h-24" />}
            {templates.data?.map((t) => (
              <Card key={t.key} className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center">
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{t.title}</p>
                  <p className="text-xs text-muted-foreground">{t.phases.length} phases · {t.task_count} tasks · about {t.estimated_hours} h of estimated work</p>
                  <p className="mt-1 text-xs text-muted-foreground">{t.phases.join(" → ")}</p>
                </div>
                <Button size="sm" onClick={() => go({ mode: "template", template_key: t.key })} loading={create.isPending && create.variables?.template_key === t.key}>
                  Use template
                </Button>
              </Card>
            ))}
          </TabsContent>
          <TabsContent value="gaps" className="space-y-3">
            <p className="text-sm text-muted-foreground">
              Builds a module for each skill where your profile is below the goal's target, highest priority first. Curated official docs are attached where they exist.
            </p>
            <Button disabled={!goal} onClick={() => go({ mode: "from_goal", goal_id: goal })} loading={create.isPending && create.variables?.mode === "from_goal"}>
              <Sparkles /> Build from gaps
            </Button>
            {!goal && <p className="text-xs text-muted-foreground">Choose a career goal above first.</p>}
          </TabsContent>
          <TabsContent value="blank">
            <form onSubmit={blank} className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <Field label="Roadmap title" htmlFor="nr-title" className="flex-1">
                <Input id="nr-title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} />
              </Field>
              <Button type="submit" disabled={!title.trim()} loading={create.isPending && create.variables?.mode === "blank"}>Create</Button>
            </form>
          </TabsContent>
        </Tabs>
        <DialogFooter><Button variant="outline" onClick={() => onOpenChange(false)}>Close</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
