import { ArrowLeft, BookmarkCheck, BookmarkPlus, CheckCircle2, ExternalLink, Layers, ListChecks, Search } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useParams } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, EmptyState, ErrorState } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Tooltip } from "@/components/ui/misc";
import { useBookmark, useInterviewTopics, useQuestion, useQuestions } from "@/hooks/interview";
import { useDebounced } from "@/hooks/queries";
import { formatDate, humanize, timeAgo } from "@/lib/format";
import { DIFFICULTIES, DIFFICULTY_LABEL, RATING_LABEL } from "@/lib/interview";
import { isSafeUrl } from "@/lib/portfolio";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/services/api";
import type { Difficulty, QuestionFilters, QuestionListItem, QuestionSort, QuestionType } from "@/services/interviewTypes";

const PAGE = 20;
const TYPES: QuestionType[] = ["conceptual", "practical", "scenario", "behavioural", "multiple_choice"];
const DIFF_VARIANT: Record<Difficulty, "secondary" | "warning" | "destructive"> = { beginner: "secondary", intermediate: "warning", advanced: "destructive" };

function BookmarkButton({ id, on, label }: { id: string; on: boolean; label: string }) {
  const m = useBookmark();
  return (
    <Tooltip content={on ? "Remove from practise later" : "Practise later"}>
      <Button size="icon-sm" variant="ghost" aria-pressed={on} aria-label={on ? `Remove bookmark: ${label}` : `Bookmark: ${label}`} disabled={m.isPending}
        onClick={() => m.mutate({ id, on: !on }, { onError: (e) => toast.error(errorMessage(e)) })}>
        {on ? <BookmarkCheck className="text-primary" /> : <BookmarkPlus />}
      </Button>
    </Tooltip>
  );
}

function QuestionRow({ q }: { q: QuestionListItem }) {
  return (
    <li className="flex items-start gap-3 py-3">
      <div className="min-w-0 flex-1">
        <Link to={`/interview/questions/${q.id}`} className="font-medium leading-snug hover:underline">{q.question}</Link>
        <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
          <span>{q.topic}</span><span aria-hidden>·</span><span>{humanize(q.question_type)}</span>
          <Badge variant={DIFF_VARIANT[q.difficulty]}>{DIFFICULTY_LABEL[q.difficulty]}</Badge>
          {q.has_choices && <Badge variant="outline">Quiz-ready</Badge>}
          {q.attempts > 0 && (
            <span className="inline-flex items-center gap-1"><CheckCircle2 className="size-3 text-success" aria-hidden />
              Practised {q.attempts}× {q.last_practiced_at ? `· ${timeAgo(q.last_practiced_at)}` : ""}
              {q.last_self_rating ? ` · ${RATING_LABEL[q.last_self_rating]}` : ""}</span>
          )}
        </div>
      </div>
      <BookmarkButton id={q.id} on={q.bookmarked} label={q.question} />
    </li>
  );
}

export function QuestionBankPage() {
  const topics = useInterviewTopics();
  const [search, setSearch] = useState("");
  const [f, setF] = useState<QuestionFilters>({ sort: "recommended" });
  const [offset, setOffset] = useState(0);
  const q = useDebounced(search.trim(), 250);
  const res = useQuestions({ ...f, q: q || undefined, limit: PAGE, offset });
  const set = <K extends keyof QuestionFilters>(k: K, v: QuestionFilters[K]) => { setF((p) => ({ ...p, [k]: v })); setOffset(0); };
  const categoryTopics = topics.data?.categories.find((c) => c.category === f.category)?.topics
    ?? topics.data?.categories.flatMap((c) => c.topics) ?? [];
  const active = [f.category, f.topic, f.difficulty, f.question_type, f.bookmarked, f.attempted !== undefined ? 1 : undefined, q].filter(Boolean).length;

  return (
    <div className="space-y-4">
      <Card className="space-y-3 p-3">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input type="search" value={search} onChange={(e) => { setSearch(e.target.value); setOffset(0); }} className="pl-8"
            placeholder="Search questions, topics or tags…" aria-label="Search questions" />
        </div>
        <div className="grid grid-cols-2 gap-2 md:grid-cols-3 xl:grid-cols-6">
          <NativeSelect aria-label="Category" value={f.category ?? ""} onChange={(e) => { setF((p) => ({ ...p, category: e.target.value || undefined, topic: undefined })); setOffset(0); }}>
            <option value="">All categories</option>
            {topics.data?.categories.map((c) => <option key={c.category} value={c.category}>{c.category} ({c.questions})</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Topic" value={f.topic ?? ""} onChange={(e) => set("topic", e.target.value || undefined)}>
            <option value="">All topics</option>
            {categoryTopics.map((t) => <option key={t.topic} value={t.topic}>{t.topic} ({t.questions})</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Difficulty" value={f.difficulty ?? ""} onChange={(e) => set("difficulty", (e.target.value || undefined) as Difficulty | undefined)}>
            <option value="">Any difficulty</option>
            {DIFFICULTIES.map((d) => <option key={d} value={d}>{DIFFICULTY_LABEL[d]}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Question type" value={f.question_type ?? ""} onChange={(e) => set("question_type", (e.target.value || undefined) as QuestionType | undefined)}>
            <option value="">Any type</option>
            {TYPES.map((t) => <option key={t} value={t}>{humanize(t)}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Practice status" value={f.bookmarked ? "bookmarked" : f.attempted === undefined ? "" : f.attempted ? "attempted" : "new"}
            onChange={(e) => {
              const v = e.target.value;
              setF((p) => ({ ...p, bookmarked: v === "bookmarked" ? true : undefined, attempted: v === "attempted" ? true : v === "new" ? false : undefined }));
              setOffset(0);
            }}>
            <option value="">Any status</option><option value="bookmarked">Bookmarked</option><option value="new">Not practised yet</option><option value="attempted">Practised</option>
          </NativeSelect>
          <NativeSelect aria-label="Sort questions" value={f.sort} onChange={(e) => set("sort", e.target.value as QuestionSort)}>
            <option value="recommended">By topic</option><option value="difficulty">Easiest first</option>
            <option value="difficulty_desc">Hardest first</option><option value="recent">Recently added</option>
          </NativeSelect>
        </div>
        {active > 0 && <Button size="sm" variant="ghost" onClick={() => { setF({ sort: f.sort }); setSearch(""); setOffset(0); }}>Clear filters</Button>}
      </Card>

      {res.isPending && <CardSkeleton rows={6} />}
      {res.isError && <ErrorState error={res.error} onRetry={() => res.refetch()} />}
      {res.data && res.data.total === 0 && (
        <Card><EmptyState icon={Search} title="No questions match" description="Try a different search or remove a filter." /></Card>
      )}
      {res.data && res.data.items.length > 0 && (
        <Card className={cn("px-4", res.isFetching && "opacity-70")}>
          <p className="border-b py-2 text-xs text-muted-foreground" aria-live="polite">{res.data.total} question{res.data.total === 1 ? "" : "s"}</p>
          <ul className="divide-y">{res.data.items.map((item) => <QuestionRow key={item.id} q={item} />)}</ul>
        </Card>
      )}
      {res.data && res.data.total > PAGE && (
        <nav className="flex items-center justify-between text-sm text-muted-foreground" aria-label="Pagination">
          <span>{offset + 1}–{Math.min(offset + PAGE, res.data.total)} of {res.data.total}</span>
          <div className="flex gap-2">
            <Button size="sm" variant="outline" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Previous</Button>
            <Button size="sm" variant="outline" disabled={offset + PAGE >= res.data.total} onClick={() => setOffset(offset + PAGE)}>Next</Button>
          </div>
        </nav>
      )}
    </div>
  );
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</h3>
      <div className="whitespace-pre-line text-sm leading-relaxed">{children}</div>
    </section>
  );
}

export function QuestionDetailPage() {
  const { id = "" } = useParams();
  const q = useQuestion(id);
  if (q.isPending) return <CardSkeleton rows={8} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const d = q.data;
  const practise = `topic=${encodeURIComponent(d.topic)}`;
  return (
    <div className="space-y-4">
      <Link to="/interview/questions" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft className="size-4" aria-hidden /> Question bank</Link>
      <Card className="space-y-5 p-5">
        <div className="flex items-start gap-3">
          <div className="min-w-0 flex-1">
            <p className="text-xs text-muted-foreground">{d.category} · {d.topic} · {humanize(d.question_type)}</p>
            <h2 className="mt-1 text-lg font-semibold leading-snug">{d.question}</h2>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <Badge variant={DIFF_VARIANT[d.difficulty]}>{DIFFICULTY_LABEL[d.difficulty]}</Badge>
              {d.has_choices && <Badge variant="outline">Also in quizzes</Badge>}
              {d.tags.map((t) => <Badge key={t} variant="outline">{t}</Badge>)}
            </div>
          </div>
          <BookmarkButton id={d.id} on={d.bookmarked} label={d.question} />
        </div>
        <Block title="Expected answer">{d.expected_answer}</Block>
        {d.explanation && <Block title="Why it matters">{d.explanation}</Block>}
        {d.example && <Block title="Example">{d.example}</Block>}
        {d.follow_ups.length > 0 && (
          <Block title="Likely follow-up questions"><ul className="list-disc space-y-1 pl-5">{d.follow_ups.map((f) => <li key={f}>{f}</li>)}</ul></Block>
        )}
        <section className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t pt-4 text-xs text-muted-foreground">
          {d.reference_url && isSafeUrl(d.reference_url) ? (
            <span className="inline-flex items-center gap-1">
              <a href={d.reference_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-primary hover:underline">
                Reference <ExternalLink className="size-3" aria-hidden /><span className="sr-only"> (opens in a new tab)</span>
              </a>
              {d.reference_checked_on ? `· link checked ${formatDate(d.reference_checked_on)}` : "· link not checked"}
            </span>
          ) : <span>No reference link</span>}
          <span>{d.attempts > 0 ? `You've practised this ${d.attempts}×` : "Not practised yet"}
            {d.graded_attempts > 0 ? ` · ${d.graded_correct}/${d.graded_attempts} correct in quizzes` : ""}</span>
          {d.skill && <span>Linked skill: {d.skill.name}</span>}
        </section>
      </Card>
      <div className="flex flex-wrap gap-2">
        <Button asChild variant="outline"><Link to={`/interview/practice?kind=flashcards&${practise}`}><Layers /> Flashcards on {d.topic}</Link></Button>
        {d.has_choices && <Button asChild variant="outline"><Link to={`/interview/practice?kind=quiz&${practise}`}><ListChecks /> Quiz on {d.topic}</Link></Button>}
      </div>
    </div>
  );
}
