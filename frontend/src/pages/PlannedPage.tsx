import { CheckCircle2, Circle, type LucideIcon } from "lucide-react";
import { Link } from "react-router";
import { PageHeader } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

/** Honest placeholder for modules from later build phases: what it will do and what it needs first. */
export function PlannedPage({ title, step, icon: Icon, summary, features, prerequisites }: {
  title: string; step: number; icon: LucideIcon; summary: string; features: string[]; prerequisites: { label: string; done: boolean; to?: string }[];
}) {
  return (
    <>
      <PageHeader title={title} description={summary} actions={<Badge variant="secondary">Arrives in Step {step}</Badge>} />
      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <Card>
          <CardHeader className="flex-row items-center gap-3">
            <div className="grid size-10 place-items-center rounded-lg bg-accent text-accent-foreground"><Icon className="size-5" aria-hidden /></div>
            <div><CardTitle>What this module will do</CardTitle><CardDescription>Not built yet. Nothing on this page is simulated.</CardDescription></div>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-sm">{features.map((f) => <li key={f} className="flex gap-2"><span className="text-muted-foreground">•</span>{f}</li>)}</ul>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Before it can work</CardTitle><CardDescription>Things you can do now</CardDescription></CardHeader>
          <CardContent className="space-y-3">
            {prerequisites.map((p) => (
              <div key={p.label} className="flex items-start gap-2 text-sm">
                {p.done ? <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-label="Done" /> : <Circle className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-label="To do" />}
                <span className="flex-1">{p.label}</span>
                {p.to && !p.done && <Button asChild variant="link" size="sm" className="h-auto p-0"><Link to={p.to}>Open</Link></Button>}
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
