import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowLeft, BookOpenText, Clock, Sparkles } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";
import { CardSkeleton, EmptyState, ErrorState } from "@/components/common";
import { LessonMarkdown } from "@/components/learning/LessonMarkdown";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/input";
import { minutesLabel } from "@/lib/learning";
import { lessonSections, sectionId } from "@/lib/lessons";
import { ApiError, errorMessage } from "@/services/api";
import { lessonsApi } from "@/services/lessonsApi";
import { lessonKeys } from "./LessonsPage";

export function LessonPage() {
  const { slug = "" } = useParams();
  const lesson = useQuery({ queryKey: lessonKeys.one(slug), queryFn: () => lessonsApi.get(slug), staleTime: Infinity });

  if (lesson.isPending) return <div className="space-y-4"><CardSkeleton rows={2} /><CardSkeleton rows={10} /></div>;
  if (lesson.isError) {
    if (lesson.error instanceof ApiError && lesson.error.status === 404) {
      return <EmptyState icon={BookOpenText} title="Lesson not found" description="It may have been renamed."
        action={<Button asChild variant="outline"><Link to="/lessons">All study notes</Link></Button>} />;
    }
    return <ErrorState error={lesson.error} onRetry={() => lesson.refetch()} />;
  }

  const l = lesson.data;
  const sections = lessonSections(l.body);
  return (
    <div className="mx-auto max-w-6xl">
      <Button asChild variant="ghost" size="sm" className="mb-2 -ml-2"><Link to="/lessons"><ArrowLeft /> All study notes</Link></Button>
      <h1 className="text-2xl font-semibold tracking-tight">{l.title}</h1>
      <p className="mt-1 text-muted-foreground">{l.summary}</p>
      <p className="mt-2 flex items-center gap-1 text-sm text-muted-foreground"><Clock className="size-4" /> About {minutesLabel(l.minutes)} of study</p>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_16rem]">
        <article className="min-w-0 rounded-xl border bg-card p-5 sm:p-8">
          <LessonMarkdown body={l.body} />
        </article>
        <aside className="space-y-4 lg:sticky lg:top-20 lg:self-start">
          <nav aria-label="Lesson sections" className="rounded-xl border bg-card p-4 text-sm">
            <p className="mb-2 font-medium">On this page</p>
            <ul className="space-y-1">
              {sections.map((s) => (
                <li key={s}><a className="text-muted-foreground hover:text-foreground" href={`#${sectionId(s)}`}>{s}</a></li>
              ))}
            </ul>
          </nav>
          <ExplainCard slug={l.slug} />
        </aside>
      </div>
    </div>
  );
}

function ExplainCard({ slug }: { slug: string }) {
  const [question, setQuestion] = useState("");
  const [consent, setConsent] = useState(false);
  const ask = useMutation({ mutationFn: () => lessonsApi.explain(slug, question.trim()) });
  const tooShort = question.trim().length < 3;

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 text-sm"><Sparkles className="size-4" /> Explain more (optional AI)</CardTitle>
        <CardDescription className="text-xs">Ask about anything in this lesson. Needs an AI key in <code>.env</code>. Answers can be wrong; nothing is saved.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <Textarea rows={3} maxLength={500} placeholder="e.g. Explain the CNAME part with a simpler example" value={question}
          onChange={(e) => setQuestion(e.target.value)} aria-label="Your question" />
        <label className="flex items-start gap-2 text-xs">
          <input type="checkbox" className="mt-0.5" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          Send my question and this lesson's text to my configured AI provider.
        </label>
        <Button size="sm" className="w-full" disabled={!consent || tooShort} loading={ask.isPending} onClick={() => ask.mutate()}>Ask</Button>
        {ask.isError && <p role="alert" className="text-xs text-destructive">{errorMessage(ask.error)}</p>}
        {ask.data && (
          <div className="rounded-md border bg-muted/40 p-3 text-sm">
            <LessonMarkdown body={ask.data.answer} />
            <p className="mt-2 text-xs text-muted-foreground">{ask.data.note}</p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
