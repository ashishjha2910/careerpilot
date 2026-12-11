import {
  ArrowDown, ArrowUp, BookOpenText, CalendarClock, Check, CheckCircle2, Circle, CircleDashed, CircleSlash, Clock, ExternalLink, Flag, Link2,
  ListTree, Lock, MoreHorizontal, NotebookPen, Pause, Pencil, Play, Plus, Settings2, Timer, Trash2,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, ConfirmDialog, EmptyState, ErrorState, InfoTip } from "@/components/common";
import { WeeklyChart } from "@/components/common/charts";
import { EstimateNote, LogTimeDialog } from "@/components/learning/shared";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
  Progress, Tabs, TabsContent, TabsList, TabsTrigger, Tooltip,
} from "@/components/ui/misc";
import { useLearningMutation, useRoadmap, useRoadmapMutation, useRoadmapPlan } from "@/hooks/learning";
import { useLessons } from "@/pages/lessons/LessonsPage";
import { formatDate, humanize } from "@/lib/format";
import { minutesLabel, moveId, studyDaysLabel, TASK_STATUS_LABEL, TASK_TYPE_LABEL } from "@/lib/learning";
import { buildLessonIndex, findLessonSlug } from "@/lib/lessons";
import { cn } from "@/lib/utils";
import { ApiError, errorMessage } from "@/services/api";
import { roadmapsApi } from "@/services/learningApi";
import type { Roadmap, RoadmapAction, RoadmapModule, RoadmapPhase, RoadmapTask, TaskStatus } from "@/services/learningTypes";
import { DeferDialog, NameDialog, NotesDialog, PrerequisitesDialog, SettingsDialog, TaskDialog } from "./RoadmapDialogs";
import { STATUS_VARIANT } from "./RoadmapsPage";

type DialogState =
  | { kind: "settings" } | { kind: "addPhase" } | { kind: "editPhase"; phase: RoadmapPhase } | { kind: "addModule"; phase: RoadmapPhase }
  | { kind: "editModule"; module: RoadmapModule } | { kind: "addTask"; module: RoadmapModule } | { kind: "editTask"; task: RoadmapTask }
  | { kind: "defer"; task: RoadmapTask } | { kind: "notes"; task: RoadmapTask } | { kind: "prereqs"; task: RoadmapTask }
  | { kind: "log"; task: RoadmapTask } | { kind: "confirm"; title: string; description: string; label: string; run: () => Promise<unknown> }
  | null;

export function RoadmapDetailPage() {
  const { id = "" } = useParams();
  const roadmap = useRoadmap(id);
  if (roadmap.isPending) return <div className="space-y-4"><CardSkeleton rows={2} /><CardSkeleton rows={8} /></div>;
  if (roadmap.isError) {
    if (roadmap.error instanceof ApiError && roadmap.error.status === 404) {
      return <EmptyState icon={ListTree} title="Roadmap not found" action={<Button asChild variant="outline"><Link to="/roadmaps">Back to roadmaps</Link></Button>} />;
    }
    return <ErrorState error={roadmap.error} onRetry={() => roadmap.refetch()} />;
  }
  return <RoadmapView roadmap={roadmap.data} />;
}

function RoadmapView({ roadmap }: { roadmap: Roadmap }) {
  const id = roadmap.id;
  const navigate = useNavigate();
  const [dialog, setDialog] = useState<DialogState>(null);
  const [tab, setTab] = useState("plan");
  const close = () => setDialog(null);
  const mutate = useRoadmapMutation(id, (fn: () => Promise<Roadmap>) => fn());
  const remove = useLearningMutation(() => roadmapsApi.remove(id));
  const run = async (fn: () => Promise<Roadmap>, success?: string) => {
    try {
      await mutate.mutateAsync(fn);
      if (success) toast.success(success);
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };
  const draft = roadmap.status === "draft";
  const editable = roadmap.status !== "archived" && roadmap.status !== "completed";
  const action = (a: RoadmapAction, msg: string) => run(() => roadmapsApi.action(id, a), msg);
  const allTasks = roadmap.phases.flatMap((p) => p.modules.flatMap((m) => m.tasks));
  const titles = new Map(allTasks.map((t) => [t.id, t.title]));

  const setStatus = async (task: RoadmapTask, status: TaskStatus, opts: { deferred_until?: string | null; force?: boolean } = {}) => {
    try {
      await mutate.mutateAsync(() => roadmapsApi.setStatus(task.id, status, opts));
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && (err.details as { blocked_by?: string[] })?.blocked_by) {
        setDialog({
          kind: "confirm", label: "Mark done anyway", title: "Prerequisites aren't finished",
          description: `“${task.title}” builds on: ${(err.details as { blocked_by: string[] }).blocked_by.join(", ")}. Mark it completed anyway?`,
          run: () => mutate.mutateAsync(() => roadmapsApi.setStatus(task.id, status, { force: true })),
        });
      } else {
        toast.error(errorMessage(err));
      }
    }
  };

  const reorder = (level: "phases" | "modules" | "tasks", parentId: string, ids: string[], itemId: string, delta: -1 | 1) => {
    const next = moveId(ids, itemId, delta);
    if (next) void run(() => roadmapsApi.reorder(id, level, parentId, next));
  };

  const ctx: Ctx = { roadmap, editable, setDialog, setStatus, reorder, run, titles };

  return (
    <>
      <div className="mb-5 flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div className="min-w-0">
          <Link to="/roadmaps" className="text-xs text-muted-foreground hover:underline">← Roadmaps</Link>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold">{roadmap.title}</h1>
            <Badge variant={STATUS_VARIANT[roadmap.status]}>{humanize(roadmap.status)}</Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">
            {roadmap.goal_title ? <>For <Link to="/goals" className="underline-offset-2 hover:underline">{roadmap.goal_title}</Link> · </> : null}
            {Number(roadmap.hours_per_week)} h/week · {studyDaysLabel(roadmap.study_days)}
            {roadmap.start_date ? ` · started ${formatDate(roadmap.start_date)}` : ""}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {draft && <Button onClick={() => action("activate", "Roadmap approved and activated")} loading={mutate.isPending}><Check /> Approve &amp; activate</Button>}
          {roadmap.status === "active" && <Button variant="outline" onClick={() => action("pause", "Roadmap paused")}><Pause /> Pause</Button>}
          {roadmap.status === "paused" && <Button onClick={() => action("resume", "Roadmap resumed")}><Play /> Resume</Button>}
          {(roadmap.status === "completed" || roadmap.status === "archived") && <Button variant="outline" onClick={() => action("reopen", "Roadmap reopened")}>Reopen</Button>}
          <Button variant="outline" onClick={() => setDialog({ kind: "settings" })}><Settings2 /> Settings</Button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild><Button variant="ghost" size="icon" aria-label="More roadmap actions"><MoreHorizontal /></Button></DropdownMenuTrigger>
            <DropdownMenuContent>
              {(roadmap.status === "active" || roadmap.status === "paused") && <DropdownMenuItem onSelect={() => action("complete", "Roadmap marked completed")}><Flag /> Mark roadmap completed</DropdownMenuItem>}
              {!draft && roadmap.status !== "archived" && <DropdownMenuItem onSelect={() => action("archive", "Roadmap archived")}>Archive</DropdownMenuItem>}
              <DropdownMenuSeparator />
              <DropdownMenuItem className="text-destructive focus:text-destructive" onSelect={() => setDialog({
                kind: "confirm", label: "Delete roadmap", title: "Delete this roadmap?",
                description: "All phases, tasks and notes are deleted. Recorded study time is kept but unlinked.",
                run: async () => { await remove.mutateAsync(undefined); toast.success("Roadmap deleted"); navigate("/roadmaps"); },
              })}><Trash2 /> Delete</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>

      {draft && (
        <Card className="mb-5 border-warning/50 bg-warning/8 p-4 text-sm">
          <p className="font-medium">This is a draft for you to review</p>
          <p className="mt-1 text-muted-foreground">Rename, reorder, add or delete anything, and set your weekly hours. Progress tracking and daily plans start once you approve it.</p>
        </Card>
      )}

      <SummaryStrip roadmap={roadmap} />

      <Tabs value={tab} onValueChange={setTab} className="mt-5">
        <TabsList>
          <TabsTrigger value="plan"><ListTree className="size-3.5" /> Plan</TabsTrigger>
          <TabsTrigger value="schedule"><CalendarClock className="size-3.5" /> Schedule</TabsTrigger>
        </TabsList>
        <TabsContent value="plan" className="space-y-4">
          {roadmap.phases.length === 0 && (
            <Card><EmptyState icon={ListTree} title="No phases yet" description="Add a phase, then modules and tasks inside it."
              action={<Button onClick={() => setDialog({ kind: "addPhase" })}><Plus /> Add phase</Button>} /></Card>
          )}
          {roadmap.phases.map((ph, i) => <PhaseCard key={ph.id} phase={ph} index={i} ctx={ctx} />)}
          {editable && roadmap.phases.length > 0 && <Button variant="outline" onClick={() => setDialog({ kind: "addPhase" })}><Plus /> Add phase</Button>}
        </TabsContent>
        <TabsContent value="schedule"><ScheduleView roadmap={roadmap} enabled={tab === "schedule"} /></TabsContent>
      </Tabs>

      {dialog?.kind === "settings" && <SettingsDialog roadmap={roadmap} open onOpenChange={close} onSave={(v) => mutate.mutateAsync(() => roadmapsApi.updateSettings(id, v))} />}
      {dialog?.kind === "addPhase" && <NameDialog title="Add phase" open onOpenChange={close} onSave={(v) => mutate.mutateAsync(() => roadmapsApi.addPhase(id, v))} />}
      {dialog?.kind === "editPhase" && <NameDialog title="Edit phase" initial={dialog.phase} open onOpenChange={close}
        onSave={(v) => mutate.mutateAsync(() => roadmapsApi.updatePhase(dialog.phase.id, v))} />}
      {dialog?.kind === "addModule" && <NameDialog title={`Add module to ${dialog.phase.title}`} withSkill open onOpenChange={close}
        onSave={(v) => mutate.mutateAsync(() => roadmapsApi.addModule(dialog.phase.id, v))} />}
      {dialog?.kind === "editModule" && <NameDialog title="Edit module" withSkill initial={dialog.module} open onOpenChange={close}
        onSave={(v) => mutate.mutateAsync(() => roadmapsApi.updateModule(dialog.module.id, v))} />}
      {dialog?.kind === "addTask" && <TaskDialog defaults={{ skill_name: dialog.module.skill_name, topic: dialog.module.topic }} open onOpenChange={close}
        onSave={(v) => mutate.mutateAsync(() => roadmapsApi.addTask(dialog.module.id, v))} />}
      {dialog?.kind === "editTask" && <TaskDialog task={dialog.task} open onOpenChange={close} onSave={(v) => mutate.mutateAsync(() => roadmapsApi.updateTask(dialog.task.id, v))} />}
      {dialog?.kind === "defer" && <DeferDialog open onOpenChange={close} onSave={(d) => mutate.mutateAsync(() => roadmapsApi.setStatus(dialog.task.id, "deferred", { deferred_until: d }))} />}
      {dialog?.kind === "notes" && <NotesDialog task={dialog.task} open onOpenChange={close} onSave={(n) => mutate.mutateAsync(() => roadmapsApi.setNotes(dialog.task.id, n))} />}
      {dialog?.kind === "prereqs" && <PrerequisitesDialog task={dialog.task} roadmap={roadmap} open onOpenChange={close}
        onSave={(ids) => mutate.mutateAsync(() => roadmapsApi.setPrerequisites(dialog.task.id, ids))} />}
      {dialog?.kind === "log" && <LogTimeDialog open onOpenChange={close} taskId={dialog.task.id} title={dialog.task.title} />}
      {dialog?.kind === "confirm" && <ConfirmDialog open onOpenChange={(o) => !o && close()} destructive={dialog.label.startsWith("Delete")} confirmLabel={dialog.label}
        title={dialog.title} description={dialog.description}
        onConfirm={async () => { try { await dialog.run(); } catch (err) { toast.error(errorMessage(err)); } }} />}
    </>
  );
}

interface Ctx {
  roadmap: Roadmap;
  editable: boolean;
  setDialog: (d: DialogState) => void;
  setStatus: (t: RoadmapTask, s: TaskStatus, o?: { deferred_until?: string | null; force?: boolean }) => Promise<void>;
  reorder: (level: "phases" | "modules" | "tasks", parentId: string, ids: string[], itemId: string, delta: -1 | 1) => void;
  run: (fn: () => Promise<Roadmap>, success?: string) => Promise<void>;
  titles: Map<string, string>;
}

function SummaryStrip({ roadmap }: { roadmap: Roadmap }) {
  const p = roadmap.progress;
  const plan = roadmap.plan;
  const items: { label: string; value: ReactNode; tip?: string }[] = [
    { label: "Progress", value: `${p.percent}%`, tip: "Completed estimated effort ÷ total estimated effort (skipped tasks excluded)." },
    { label: "Tasks done", value: `${p.tasks_completed} / ${p.tasks_total - p.tasks_skipped}` },
    { label: "Recorded time", value: minutesLabel(roadmap.spent_minutes), tip: "Actual study sessions you logged." },
    { label: "Estimated left", value: minutesLabel(plan.remaining_minutes), tip: "From task estimates minus time already logged on each task." },
    {
      label: "Estimated finish",
      value: plan.estimated_completion ? formatDate(plan.estimated_completion) : plan.unschedulable_task_ids.length ? "Blocked" : "—",
      tip: `${minutesLabel(plan.daily_capacity_minutes)} per study day.${plan.unschedulable_task_ids.length ? " Some tasks have circular prerequisites." : ""}`,
    },
  ];
  return (
    <Card className="p-4">
      <Progress value={p.percent} label="Roadmap progress" className="mb-4" />
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        {items.map((i) => (
          <div key={i.label}>
            <dt className="flex items-center gap-1 text-xs text-muted-foreground">{i.label}{i.tip && <InfoTip>{i.tip}</InfoTip>}</dt>
            <dd className="mt-0.5 font-semibold tabular-nums">{i.value}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <EstimateNote />
        {plan.on_track !== null && plan.target_end_date && (
          <Badge variant={plan.on_track ? "success" : "warning"}>{plan.on_track ? "On track for" : "Behind target"} {formatDate(plan.target_end_date)}</Badge>
        )}
      </div>
    </Card>
  );
}

function PhaseCard({ phase, index, ctx }: { phase: RoadmapPhase; index: number; ctx: Ctx }) {
  const [open, setOpen] = useState(index < 2 || phase.progress.percent < 100);
  const ids = ctx.roadmap.phases.map((p) => p.id);
  return (
    <Card>
      <CardHeader className="flex-row items-start gap-3">
        <button onClick={() => setOpen((o) => !o)} className="min-w-0 flex-1 text-left" aria-expanded={open}>
          <p className="text-[0.7rem] font-medium uppercase tracking-wide text-muted-foreground">Phase {index + 1}</p>
          <CardTitle className="text-base">{phase.title}</CardTitle>
          {phase.description && <CardDescription className="mt-0.5">{phase.description}</CardDescription>}
          <div className="mt-2 flex items-center gap-3">
            <Progress value={phase.progress.percent} className="max-w-48" label={`${phase.title} progress`} />
            <span className="text-xs tabular-nums text-muted-foreground">{phase.progress.percent}% · {minutesLabel(phase.progress.total_minutes)} est.</span>
          </div>
        </button>
        {ctx.editable && (
          <div className="flex shrink-0">
            <Button size="icon-sm" variant="ghost" aria-label="Move phase up" disabled={index === 0} onClick={() => ctx.reorder("phases", ctx.roadmap.id, ids, phase.id, -1)}><ArrowUp /></Button>
            <Button size="icon-sm" variant="ghost" aria-label="Move phase down" disabled={index === ids.length - 1} onClick={() => ctx.reorder("phases", ctx.roadmap.id, ids, phase.id, 1)}><ArrowDown /></Button>
            <DropdownMenu>
              <DropdownMenuTrigger asChild><Button size="icon-sm" variant="ghost" aria-label="Phase actions"><MoreHorizontal /></Button></DropdownMenuTrigger>
              <DropdownMenuContent>
                <DropdownMenuItem onSelect={() => ctx.setDialog({ kind: "addModule", phase })}><Plus /> Add module</DropdownMenuItem>
                <DropdownMenuItem onSelect={() => ctx.setDialog({ kind: "editPhase", phase })}><Pencil /> Rename</DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem className="text-destructive focus:text-destructive" onSelect={() => ctx.setDialog({
                  kind: "confirm", label: "Delete phase", title: `Delete “${phase.title}”?`, description: "Its modules and tasks are deleted too.",
                  run: () => ctx.run(() => roadmapsApi.deletePhase(phase.id), "Phase deleted"),
                })}><Trash2 /> Delete phase</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        )}
      </CardHeader>
      {open && (
        <CardContent className="space-y-4">
          {phase.modules.length === 0 && <p className="rounded-md border border-dashed px-3 py-4 text-center text-sm text-muted-foreground">No modules in this phase.</p>}
          {phase.modules.map((m, mi) => <ModuleBlock key={m.id} module={m} index={mi} siblings={phase.modules.map((x) => x.id)} phaseId={phase.id} ctx={ctx} />)}
          {ctx.editable && <Button size="sm" variant="ghost" onClick={() => ctx.setDialog({ kind: "addModule", phase })}><Plus /> Add module</Button>}
        </CardContent>
      )}
    </Card>
  );
}

function ModuleBlock({ module, index, siblings, phaseId, ctx }: { module: RoadmapModule; index: number; siblings: string[]; phaseId: string; ctx: Ctx }) {
  const taskIds = module.tasks.map((t) => t.id);
  const lessons = useLessons();
  const lessonSlug = findLessonSlug(buildLessonIndex(lessons.data), module.title, module.topic);
  return (
    <section className="rounded-lg border">
      <div className="flex items-center gap-2 border-b bg-muted/30 px-3 py-2">
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{module.title}</p>
          <p className="truncate text-xs text-muted-foreground">{module.skill_name ? `Skill: ${module.skill_name} · ` : ""}{module.progress.tasks_completed}/{module.progress.tasks_total} done</p>
        </div>
        {lessonSlug && (
          <Button asChild size="sm" variant="outline">
            <Link to={`/lessons/${lessonSlug}`}><BookOpenText /> Study notes</Link>
          </Button>
        )}
        {ctx.editable && (
          <>
            <Button size="icon-sm" variant="ghost" aria-label="Move module up" disabled={index === 0} onClick={() => ctx.reorder("modules", phaseId, siblings, module.id, -1)}><ArrowUp /></Button>
            <Button size="icon-sm" variant="ghost" aria-label="Move module down" disabled={index === siblings.length - 1} onClick={() => ctx.reorder("modules", phaseId, siblings, module.id, 1)}><ArrowDown /></Button>
            <DropdownMenu>
              <DropdownMenuTrigger asChild><Button size="icon-sm" variant="ghost" aria-label="Module actions"><MoreHorizontal /></Button></DropdownMenuTrigger>
              <DropdownMenuContent>
                <DropdownMenuItem onSelect={() => ctx.setDialog({ kind: "addTask", module })}><Plus /> Add custom task</DropdownMenuItem>
                <DropdownMenuItem onSelect={() => ctx.setDialog({ kind: "editModule", module })}><Pencil /> Edit module</DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem className="text-destructive focus:text-destructive" onSelect={() => ctx.setDialog({
                  kind: "confirm", label: "Delete module", title: `Delete “${module.title}”?`, description: "Its tasks are deleted too.",
                  run: () => ctx.run(() => roadmapsApi.deleteModule(module.id), "Module deleted"),
                })}><Trash2 /> Delete module</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </>
        )}
      </div>
      <ul className="divide-y">
        {module.tasks.map((t, ti) => <TaskRow key={t.id} task={t} index={ti} taskIds={taskIds} moduleId={module.id} ctx={ctx} />)}
        {module.tasks.length === 0 && <li className="px-3 py-3 text-sm text-muted-foreground">No tasks yet.</li>}
      </ul>
      {ctx.editable && (
        <div className="border-t px-2 py-1.5">
          <Button size="sm" variant="ghost" onClick={() => ctx.setDialog({ kind: "addTask", module })}><Plus /> Add task</Button>
        </div>
      )}
    </section>
  );
}

const STATUS_ICON: Record<TaskStatus, typeof Circle> = {
  todo: Circle, in_progress: CircleDashed, completed: CheckCircle2, skipped: CircleSlash, deferred: Clock,
};

function TaskRow({ task, index, taskIds, moduleId, ctx }: { task: RoadmapTask; index: number; taskIds: string[]; moduleId: string; ctx: Ctx }) {
  const Icon = STATUS_ICON[task.status];
  const done = task.status === "completed";
  const isDraft = ctx.roadmap.status === "draft";
  const blockedTitles = task.blocked_by.map((b) => ctx.titles.get(b) ?? "another task");
  const over = task.spent_minutes > task.estimated_minutes;
  return (
    <li className={cn("group flex items-start gap-3 px-3 py-2.5", (done || task.status === "skipped") && "opacity-70")}>
      <Tooltip content={isDraft ? "Activate the roadmap to track progress" : done ? "Mark as to do" : "Mark completed"}>
        <button disabled={isDraft} onClick={() => ctx.setStatus(task, done ? "todo" : "completed")}
          className={cn("mt-0.5 shrink-0 transition-colors disabled:cursor-not-allowed disabled:opacity-50", done ? "text-success" : "text-muted-foreground hover:text-success")}
          aria-label={done ? `Mark ${task.title} as to do` : `Complete ${task.title}`}>
          <Icon className="size-5" />
        </button>
      </Tooltip>
      <div className="min-w-0 flex-1">
        <p className={cn("text-sm", done && "line-through decoration-muted-foreground/60")}>{task.title}</p>
        {task.description && <p className="mt-0.5 text-xs text-muted-foreground">{task.description}</p>}
        <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
          <Badge variant="outline">{TASK_TYPE_LABEL[task.task_type]}</Badge>
          {task.is_milestone && <Badge variant="default"><Flag /> Milestone</Badge>}
          {task.status !== "todo" && task.status !== "completed" && <Badge variant="secondary">{TASK_STATUS_LABEL[task.status]}{task.deferred_until ? ` until ${formatDate(task.deferred_until)}` : ""}</Badge>}
          {blockedTitles.length > 0 && !done && (
            <Tooltip content={<>Waits for: {blockedTitles.join(", ")}</>}><span><Badge variant="warning"><Lock /> Blocked</Badge></span></Tooltip>
          )}
          {task.is_custom && <Badge variant="outline">Custom</Badge>}
          <span className={cn("tabular-nums", over && "text-warning")}>
            {task.spent_minutes > 0 ? `${minutesLabel(task.spent_minutes)} of ` : ""}{minutesLabel(task.estimated_minutes)} est.
          </span>
          {task.planned_start && !done && <span>· planned {formatDate(task.planned_start, { day: "numeric", month: "short" })}</span>}
          {task.notes && <Tooltip content={task.notes}><span className="inline-flex items-center gap-0.5"><NotebookPen className="size-3" /> notes</span></Tooltip>}
        </div>
        {task.resources.length > 0 && (
          <ul className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1">
            {task.resources.map((r) => (
              <li key={r.id}>
                <a href={r.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
                  <ExternalLink className="size-3" aria-hidden />{r.title}<span className="sr-only"> (opens in a new tab)</span>
                </a>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="flex shrink-0 items-center opacity-100 transition-opacity sm:opacity-70 sm:group-hover:opacity-100">
        <Tooltip content="Log study time">
          <Button size="icon-sm" variant="ghost" onClick={() => ctx.setDialog({ kind: "log", task })} aria-label="Log study time"><Timer /></Button>
        </Tooltip>
        <DropdownMenu>
          <DropdownMenuTrigger asChild><Button size="icon-sm" variant="ghost" aria-label="Task actions"><MoreHorizontal /></Button></DropdownMenuTrigger>
          <DropdownMenuContent>
            {!isDraft && task.status !== "in_progress" && <DropdownMenuItem onSelect={() => ctx.setStatus(task, "in_progress")}><CircleDashed /> Start</DropdownMenuItem>}
            {!isDraft && task.status !== "skipped" && <DropdownMenuItem onSelect={() => ctx.setStatus(task, "skipped")}><CircleSlash /> Skip</DropdownMenuItem>}
            {!isDraft && <DropdownMenuItem onSelect={() => ctx.setDialog({ kind: "defer", task })}><Clock /> Defer…</DropdownMenuItem>}
            {!isDraft && task.status !== "todo" && <DropdownMenuItem onSelect={() => ctx.setStatus(task, "todo")}><Circle /> Back to to-do</DropdownMenuItem>}
            {!isDraft && <DropdownMenuSeparator />}
            <DropdownMenuItem onSelect={() => ctx.setDialog({ kind: "notes", task })}><NotebookPen /> Notes</DropdownMenuItem>
            {ctx.editable && <DropdownMenuItem onSelect={() => ctx.setDialog({ kind: "editTask", task })}><Pencil /> Edit</DropdownMenuItem>}
            {ctx.editable && <DropdownMenuItem onSelect={() => ctx.setDialog({ kind: "prereqs", task })}><Link2 /> Prerequisites</DropdownMenuItem>}
            {ctx.editable && index > 0 && <DropdownMenuItem onSelect={() => ctx.reorder("tasks", moduleId, taskIds, task.id, -1)}><ArrowUp /> Move up</DropdownMenuItem>}
            {ctx.editable && index < taskIds.length - 1 && <DropdownMenuItem onSelect={() => ctx.reorder("tasks", moduleId, taskIds, task.id, 1)}><ArrowDown /> Move down</DropdownMenuItem>}
            {ctx.editable && <DropdownMenuSeparator />}
            {ctx.editable && <DropdownMenuItem className="text-destructive focus:text-destructive" onSelect={() => ctx.setDialog({
              kind: "confirm", label: "Delete task", title: "Delete this task?", description: task.title,
              run: () => ctx.run(() => roadmapsApi.deleteTask(task.id), "Task deleted"),
            })}><Trash2 /> Delete</DropdownMenuItem>}
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </li>
  );
}

function ScheduleView({ roadmap, enabled }: { roadmap: Roadmap; enabled: boolean }) {
  const plan = useRoadmapPlan(roadmap.id, 14, enabled);
  if (plan.isPending) return <CardSkeleton rows={6} />;
  if (plan.isError) return <ErrorState error={plan.error} onRetry={() => plan.refetch()} />;
  const p = plan.data;
  const weeks = p.weeks.slice(0, 16).map((w) => ({ week_start: w.week_start, count: Math.round((w.minutes / 60) * 10) / 10 }));
  return (
    <div className="space-y-4">
      {roadmap.status === "draft" && <p className="text-sm text-muted-foreground">Preview of the schedule this draft would produce once activated.</p>}
      {roadmap.status === "paused" && <p className="text-sm text-muted-foreground">Paused: this is what the plan looks like if you resume today.</p>}
      <div className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
        <Card>
          <CardHeader><CardTitle>Next 14 days</CardTitle><CardDescription><EstimateNote /></CardDescription></CardHeader>
          <CardContent>
            <ol className="space-y-3">
              {p.days.map((d) => (
                <li key={d.date} className="grid grid-cols-[5.5rem_1fr] gap-3">
                  <div className="text-xs">
                    <p className="font-medium">{formatDate(d.date, { weekday: "short", day: "numeric", month: "short" })}</p>
                    <p className="tabular-nums text-muted-foreground">{d.minutes ? minutesLabel(d.minutes) : "Rest day"}</p>
                  </div>
                  <ul className="space-y-1">
                    {d.items.map((i) => (
                      <li key={i.task_id} className="flex justify-between gap-2 rounded-md bg-muted/50 px-2 py-1 text-xs">
                        <span className="truncate">{i.title}</span><span className="shrink-0 tabular-nums text-muted-foreground">{minutesLabel(i.minutes)}</span>
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle>Weekly plan</CardTitle><CardDescription>Estimated hours per week</CardDescription></CardHeader>
            <CardContent>{weeks.length ? <WeeklyChart data={weeks} /> : <p className="text-sm text-muted-foreground">Nothing left to schedule.</p>}</CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Milestones</CardTitle><CardDescription>Estimated dates by month</CardDescription></CardHeader>
            <CardContent>
              {p.milestones.length === 0 ? <p className="text-sm text-muted-foreground">No milestone tasks in this roadmap.</p> : (
                <ul className="space-y-2">
                  {p.milestones.map((m) => (
                    <li key={m.task_id} className="flex items-start gap-2 text-sm">
                      {m.status === "completed" ? <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-label="Done" /> : <Flag className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />}
                      <span className="min-w-0 flex-1"><span className="block">{m.title}</span><span className="text-xs text-muted-foreground">{m.phase}</span></span>
                      <span className="shrink-0 text-xs tabular-nums text-muted-foreground">{m.status === "completed" ? "Done" : m.estimated_date ? formatDate(m.estimated_date) : "—"}</span>
                    </li>
                  ))}
                </ul>
              )}
              {p.months.length > 0 && (
                <div className="mt-4 border-t pt-3">
                  <p className="mb-2 text-xs font-medium text-muted-foreground">Monthly load</p>
                  <ul className="grid grid-cols-2 gap-1 text-xs sm:grid-cols-3">
                    {p.months.slice(0, 12).map((m) => (
                      <li key={m.month} className="rounded bg-muted/50 px-2 py-1 tabular-nums">
                        {formatDate(`${m.month}-01`, { month: "short", year: "2-digit" })}: {minutesLabel(m.minutes)}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
