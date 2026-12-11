import { CalendarClock, KanbanSquare, MessageSquarePlus, MoreHorizontal } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, EmptyState, ErrorState, Field, PageHeader, ScorePill } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/misc";
import { useApplication, useBoard, useJobpilotMutation } from "@/hooks/jobpilot";
import { formatDate, humanize, timeAgo } from "@/lib/format";
import { JOB_STATUS_LABEL, JOB_STATUS_VARIANT, localInputToIso, nextActions } from "@/lib/jobpilot";
import { errorMessage } from "@/services/api";
import { jobpilotApi } from "@/services/jobpilotApi";
import type { BoardCard, TrackerStatus } from "@/services/jobpilotTypes";

const ACTION_LABEL: Record<string, string> = {
  approve: "Review in Approval Center", applied: "Record as applied", interview: "Move to Interview", offer_received: "Offer received",
  rejected: "Rejected", on_hold: "Put on hold", withdrawn: "Withdraw",
};

function CardActions({ card }: { card: BoardCard }) {
  const navigate = useNavigate();
  const move = useJobpilotMutation(({ id, status }: { id: string; status: TrackerStatus }) => jobpilotApi.setStatus(id, status));
  const applied = useJobpilotMutation((id: string) => jobpilotApi.markApplied(id, {}));
  const prepare = useJobpilotMutation((jobId: string) => jobpilotApi.prepare(jobId));
  const recordOutside = useJobpilotMutation(async (jobId: string) => {
    const a = await jobpilotApi.prepare(jobId);
    return jobpilotApi.markApplied(a.id, { applied_outside: true });
  });
  const fail = (e: unknown) => toast.error(errorMessage(e));

  if (card.kind === "job") {
    return (
      <DropdownMenu>
        <DropdownMenuTrigger asChild><Button variant="ghost" size="icon-sm" aria-label="Actions"><MoreHorizontal /></Button></DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onSelect={() => prepare.mutate(card.job_id, { onSuccess: () => navigate("/approvals"), onError: fail })}>Prepare for approval</DropdownMenuItem>
          <DropdownMenuItem onSelect={() => recordOutside.mutate(card.job_id, { onSuccess: () => toast.success("Recorded as applied outside CareerPilot."), onError: fail })}>
            I already applied elsewhere
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    );
  }
  const actions = nextActions(card.status, !!card.approved_at);
  if (!actions.length) return null;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild><Button variant="ghost" size="icon-sm" aria-label="Move"><MoreHorizontal /></Button></DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        {actions.map((a) => (
          <DropdownMenuItem key={a} onSelect={() => {
            if (a === "approve") navigate("/approvals");
            else if (a === "applied") applied.mutate(card.id, { onError: fail });
            else move.mutate({ id: card.id, status: a }, { onError: fail });
          }}>{ACTION_LABEL[a]}</DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function BoardItem({ card, onOpen }: { card: BoardCard; onOpen: (id: string) => void }) {
  return (
    <Card className="space-y-1.5 p-3">
      <div className="flex items-start justify-between gap-2">
        {card.kind === "application"
          ? <button type="button" className="text-left text-sm font-medium hover:underline" onClick={() => onOpen(card.id)}>{card.job_title}</button>
          : <Link to={`/jobs/${card.job_id}`} className="text-sm font-medium hover:underline">{card.job_title}</Link>}
        <CardActions card={card} />
      </div>
      <p className="text-xs text-muted-foreground">{card.company_name}{card.location ? ` · ${card.location}` : ""}</p>
      <div className="flex flex-wrap items-center gap-1.5">
        <ScorePill score={card.score} />
        {card.status !== "awaiting_approval" && card.kind === "application" && ["on_hold", "rejected", "withdrawn"].includes(card.status) && (
          <Badge variant={JOB_STATUS_VARIANT[card.status]}>{JOB_STATUS_LABEL[card.status]}</Badge>
        )}
        {card.kind === "application" && card.applied_at && <span className="text-xs text-muted-foreground">applied {formatDate(card.applied_at, { day: "numeric", month: "short" })}</span>}
        {card.kind === "application" && card.next_follow_up_at && (
          <span className="inline-flex items-center gap-1 text-xs text-muted-foreground"><CalendarClock className="size-3" aria-hidden />{formatDate(card.next_follow_up_at, { day: "numeric", month: "short" })}</span>
        )}
      </div>
    </Card>
  );
}

function ApplicationPanel({ id, onClose }: { id: string; onClose: () => void }) {
  const q = useApplication(id);
  const [kind, setKind] = useState<"note" | "interview_scheduled" | "follow_up_set">("note");
  const [note, setNote] = useState("");
  const [when, setWhen] = useState("");
  const add = useJobpilotMutation(() => jobpilotApi.addEvent(id, { event_type: kind, note: note.trim() || null, scheduled_for: localInputToIso(when) }));
  const needsDate = kind !== "note";

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-xl">
        {q.isPending && <CardSkeleton rows={5} />}
        {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
        {q.data && (
          <div className="space-y-5">
            <DialogHeader>
              <DialogTitle>{q.data.job_title}</DialogTitle>
              <DialogDescription>{q.data.company_name}</DialogDescription>
              <div><Badge variant={JOB_STATUS_VARIANT[q.data.status]}>{JOB_STATUS_LABEL[q.data.status]}</Badge></div>
            </DialogHeader>
            <dl className="grid grid-cols-2 gap-2 text-sm">
              <dt className="text-muted-foreground">Resume</dt>
              <dd>{q.data.resume_id ? <Link className="underline" to={`/resume-studio?resume=${q.data.resume_id}`}>{q.data.resume_title}</Link> : "None"}</dd>
              <dt className="text-muted-foreground">Approved</dt><dd>{q.data.approved_at ? formatDate(q.data.approved_at) : "—"}</dd>
              <dt className="text-muted-foreground">Applied</dt><dd>{q.data.applied_at ? formatDate(q.data.applied_at) : "—"}</dd>
              <dt className="text-muted-foreground">Next follow-up</dt><dd>{q.data.next_follow_up_at ? formatDate(q.data.next_follow_up_at) : "—"}</dd>
            </dl>

            <form className="space-y-2 rounded-md border p-3" onSubmit={(e) => {
              e.preventDefault();
              if (needsDate && !when) return toast.error("Choose a date and time.");
              if (!needsDate && !note.trim()) return toast.error("Write a note.");
              add.mutate(undefined, { onSuccess: () => { setNote(""); setWhen(""); }, onError: (err) => toast.error(errorMessage(err)) });
            }}>
              <p className="flex items-center gap-1.5 text-sm font-medium"><MessageSquarePlus className="size-4" aria-hidden /> Add to timeline</p>
              <NativeSelect aria-label="Entry type" value={kind} onChange={(e) => setKind(e.target.value as typeof kind)}>
                <option value="note">Note</option>
                <option value="interview_scheduled">Interview scheduled</option>
                <option value="follow_up_set">Follow-up reminder</option>
              </NativeSelect>
              {needsDate && <Field label="When" htmlFor="ev-when"><Input id="ev-when" type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} /></Field>}
              <Textarea aria-label="Note" rows={3} maxLength={5000} placeholder={needsDate ? "Optional details" : "What happened?"} value={note} onChange={(e) => setNote(e.target.value)} />
              <Button type="submit" size="sm" loading={add.isPending}>Add</Button>
            </form>

            <section>
              <h3 className="mb-2 text-sm font-medium">Timeline</h3>
              <ol className="space-y-3 border-l pl-4">
                {q.data.events.map((e) => (
                  <li key={e.id} className="text-sm">
                    <p className="font-medium">
                      {e.event_type === "status_change" ? `${e.from_status ? humanize(e.from_status) + " → " : ""}${humanize(e.to_status ?? "")}` : humanize(e.event_type)}
                      {e.scheduled_for && <span className="font-normal text-muted-foreground"> · {formatDate(e.scheduled_for, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</span>}
                    </p>
                    {e.note && <p className="text-foreground/80">{e.note}</p>}
                    <p className="text-xs text-muted-foreground">{timeAgo(e.occurred_at)}</p>
                  </li>
                ))}
              </ol>
            </section>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

export function TrackerPage() {
  const board = useBoard();
  const [open, setOpen] = useState<string | null>(null);
  const empty = board.data?.columns.every((c) => c.items.length === 0);
  return (
    <>
      <PageHeader title="Application tracker" description="From saved to offer. “Applied” is only ever set when you record it." />
      {board.isPending && <CardSkeleton rows={4} />}
      {board.isError && <ErrorState error={board.error} onRetry={() => board.refetch()} />}
      {board.data && empty && (
        <EmptyState icon={KanbanSquare} title="Nothing tracked yet" description="Save jobs in JobPilot or prepare one for approval to see it here."
          action={<Button variant="outline" asChild><Link to="/jobs">Browse jobs</Link></Button>} />
      )}
      {board.data && !empty && (
        <div className="flex gap-3 overflow-x-auto pb-3">
          {board.data.columns.map((col) => (
            <section key={col.key} aria-label={col.title} className="w-64 shrink-0 space-y-2">
              <h2 className="flex items-center justify-between px-1 text-sm font-semibold">{col.title}<span className="text-xs font-normal text-muted-foreground">{col.items.length}</span></h2>
              <div className="min-h-24 space-y-2 rounded-lg bg-muted/40 p-2">
                {col.items.map((c) => <BoardItem key={`${c.kind}-${c.id}`} card={c} onOpen={setOpen} />)}
                {col.items.length === 0 && <p className="px-1 py-4 text-center text-xs text-muted-foreground">Empty</p>}
              </div>
            </section>
          ))}
        </div>
      )}
      {open && <ApplicationPanel id={open} onClose={() => setOpen(null)} />}
    </>
  );
}
