import { CalendarCheck, CheckCircle2, Clock, Flame, Loader2, Timer } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { toast } from "sonner";
import { EmptyState, Field } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";
import { Skeleton, Tooltip } from "@/components/ui/misc";
import { useLearningMutation, useToday } from "@/hooks/learning";
import { LEVEL_LABEL, minutesLabel, SEVERITY_LABEL, SEVERITY_VARIANT, TASK_TYPE_LABEL } from "@/lib/learning";
import { cn } from "@/lib/utils";
import { ApiError, errorMessage } from "@/services/api";
import { learningApi, roadmapsApi } from "@/services/learningApi";
import type { CurrentLevel, PlannedItem, Severity } from "@/services/learningTypes";

export function LevelBadge({ level }: { level: CurrentLevel }) {
  const variant = level === "verified" ? "success" : level === "practical_exposure" ? "default" : level === "learning" ? "warning" : "outline";
  return <Badge variant={variant}>{LEVEL_LABEL[level]}</Badge>;
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  return <Badge variant={SEVERITY_VARIANT[severity]}>{SEVERITY_LABEL[severity]}</Badge>;
}

export function EstimateNote({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1 text-xs text-muted-foreground", className)}>
      <Clock className="size-3" aria-hidden /> Estimate based on your task estimates and weekly hours
    </span>
  );
}

/** Log recorded study time against a task or resource. */
export function LogTimeDialog({ open, onOpenChange, taskId, resourceId, title }: {
  open: boolean; onOpenChange: (o: boolean) => void; taskId?: string; resourceId?: string; title: string;
}) {
  const [minutes, setMinutes] = useState("30");
  const [when, setWhen] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const log = useLearningMutation(learningApi.logSession);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const m = Number(minutes);
    if (!Number.isInteger(m) || m < 1 || m > 1440) return setError("Enter whole minutes between 1 and 1440.");
    try {
      await log.mutateAsync({
        duration_minutes: m, task_id: taskId, resource_id: resourceId, notes: notes.trim() || null,
        started_at: when ? new Date(when).toISOString() : undefined,
      });
      toast.success(`Logged ${minutesLabel(m)}`);
      onOpenChange(false);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Log study time</DialogTitle>
          <DialogDescription className="line-clamp-2">{title}</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="grid gap-4" noValidate>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Quick durations">
            {[15, 30, 45, 60, 90, 120].map((m) => (
              <Button key={m} type="button" size="sm" variant={minutes === String(m) ? "default" : "outline"} onClick={() => setMinutes(String(m))}>
                {minutesLabel(m)}
              </Button>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Minutes" htmlFor="log-min" required>
              <Input id="log-min" type="number" min={1} max={1440} value={minutes} onChange={(e) => setMinutes(e.target.value)} />
            </Field>
            <Field label="Started at" htmlFor="log-when" hint="Leave empty for just now">
              <Input id="log-when" type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} />
            </Field>
          </div>
          <Field label="Notes" htmlFor="log-notes">
            <Textarea id="log-notes" value={notes} onChange={(e) => setNotes(e.target.value)} className="min-h-16" placeholder="What did you cover?" />
          </Field>
          {error && <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive" role="alert">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" loading={log.isPending}>Log time</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Complete a task from anywhere; asks before overriding unfinished prerequisites. */
export function useCompleteTask() {
  const mutation = useLearningMutation((v: { taskId: string; force?: boolean }) => roadmapsApi.setStatus(v.taskId, "completed", { force: v.force }));
  return async (taskId: string, title: string) => {
    try {
      await mutation.mutateAsync({ taskId });
      toast.success("Task completed", { description: title });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && (err.details as { blocked_by?: string[] })?.blocked_by) {
        const pending = (err.details as { blocked_by: string[] }).blocked_by;
        toast.warning("This task builds on unfinished work", {
          description: pending.slice(0, 3).join(" · "),
          action: { label: "Mark done anyway", onClick: () => mutation.mutate({ taskId, force: true }) },
        });
      } else {
        toast.error(errorMessage(err));
      }
    }
  };
}

function PlannedRow({ item, onLog }: { item: PlannedItem; onLog: (i: PlannedItem) => void }) {
  const complete = useCompleteTask();
  return (
    <li className="flex items-center gap-3 py-2.5">
      <Tooltip content="Mark completed">
        <button onClick={() => complete(item.task_id, item.title)} className="shrink-0 text-muted-foreground transition-colors hover:text-success" aria-label={`Complete ${item.title}`}>
          <CheckCircle2 className="size-5" />
        </button>
      </Tooltip>
      <div className="min-w-0 flex-1">
        <Link to={`/roadmaps/${item.roadmap_id}`} className="block truncate text-sm font-medium hover:underline">{item.title}</Link>
        <p className="truncate text-xs text-muted-foreground">{item.roadmap_title} · {item.module} · {TASK_TYPE_LABEL[item.task_type]}</p>
      </div>
      <span className="shrink-0 text-xs tabular-nums text-muted-foreground">{minutesLabel(item.minutes)}</span>
      <Tooltip content="Log study time">
        <Button size="icon-sm" variant="ghost" onClick={() => onLog(item)} aria-label="Log study time"><Timer /></Button>
      </Tooltip>
    </li>
  );
}

export function TodayPanel({ compact = false }: { compact?: boolean }) {
  const today = useToday();
  const [logging, setLogging] = useState<PlannedItem | null>(null);
  const d = today.data;
  const items = d ? [...d.in_progress.filter((ip) => !d.planned.some((p) => p.task_id === ip.task_id)), ...d.planned] : [];
  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between gap-3">
        <div>
          <CardTitle className="flex items-center gap-2"><CalendarCheck className="size-4 text-muted-foreground" aria-hidden /> Today's learning</CardTitle>
          <CardDescription>Planned from your active roadmaps. Recorded time is shown on the right.</CardDescription>
        </div>
        {d && (
          <div className="flex shrink-0 items-center gap-3 text-xs text-muted-foreground">
            <span className="tabular-nums"><span className="font-semibold text-foreground">{minutesLabel(d.minutes_logged_today)}</span> today</span>
            <Tooltip content="Consecutive days with recorded study time">
              <span className="inline-flex items-center gap-1 tabular-nums"><Flame className="size-3.5 text-warning" aria-hidden />{d.streak_days}d</span>
            </Tooltip>
          </div>
        )}
      </CardHeader>
      <CardContent>
        {today.isPending && <div className="space-y-2"><Skeleton className="h-4" /><Skeleton className="h-4 w-2/3" /></div>}
        {today.isError && <p className="text-sm text-destructive">{errorMessage(today.error)}</p>}
        {d && d.active_roadmaps === 0 && (
          <EmptyState compact icon={CalendarCheck} title="No active roadmap" description="Create a roadmap from a template, review it and activate it to get a daily plan."
            action={<Button asChild size="sm"><Link to="/roadmaps">Plan your learning</Link></Button>} />
        )}
        {d && d.active_roadmaps > 0 && items.length === 0 && (
          <p className="rounded-md border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
            Nothing planned for today: it's not one of your study days, or everything is done.
          </p>
        )}
        {items.length > 0 && <ul className={cn("divide-y", compact && "max-h-72 overflow-y-auto")}>{items.map((i) => <PlannedRow key={i.task_id} item={i} onLog={setLogging} />)}</ul>}
        {today.isFetching && !today.isPending && <Loader2 className="mt-2 size-3 animate-spin text-muted-foreground" aria-label="Refreshing" />}
      </CardContent>
      {logging && <LogTimeDialog open onOpenChange={(o) => !o && setLogging(null)} taskId={logging.task_id} title={logging.title} />}
    </Card>
  );
}
