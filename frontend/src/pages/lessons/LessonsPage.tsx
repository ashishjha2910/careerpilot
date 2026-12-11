import { useQuery } from "@tanstack/react-query";
import { BookOpenText, Clock, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { CardSkeleton, EmptyState, ErrorState, PageHeader } from "@/components/common";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { minutesLabel } from "@/lib/learning";
import { lessonsApi } from "@/services/lessonsApi";

export const lessonKeys = {
  all: ["lessons"] as const,
  one: (slug: string) => ["lessons", slug] as const,
};

export function useLessons() {
  return useQuery({ queryKey: lessonKeys.all, queryFn: lessonsApi.list, staleTime: Infinity });
}

export function LessonsPage() {
  const lessons = useLessons();
  const [q, setQ] = useState("");
  const shown = useMemo(() => {
    const term = q.trim().toLowerCase();
    const items = lessons.data ?? [];
    if (!term) return items;
    return items.filter((l) => [l.title, l.summary, ...l.matches].some((t) => t.toLowerCase().includes(term)));
  }, [lessons.data, q]);

  return (
    <>
      <PageHeader title="Study notes"
        description="Built-in lessons for your roadmap topics: explanations, diagrams, commands to try, a self-check quiz and interview questions. They work offline." />
      <div className="relative mb-4 max-w-sm">
        <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" />
        <Input className="pl-9" placeholder="Search lessons" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search lessons" />
      </div>
      {lessons.isPending && <CardSkeleton rows={6} />}
      {lessons.isError && <ErrorState error={lessons.error} onRetry={() => lessons.refetch()} />}
      {lessons.data && shown.length === 0 && (
        <EmptyState icon={BookOpenText} title="No lessons match" description="Try another word, such as DNS, Linux or WAF." />
      )}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {shown.map((l) => (
          <Link key={l.slug} to={`/lessons/${l.slug}`} className="group rounded-xl focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">
            <Card className="h-full transition-colors group-hover:border-primary/50">
              <CardContent className="space-y-2 p-4">
                <p className="font-medium group-hover:text-primary">{l.title}</p>
                <p className="line-clamp-3 text-sm text-muted-foreground">{l.summary}</p>
                <p className="flex items-center gap-1 text-xs text-muted-foreground"><Clock className="size-3.5" /> {minutesLabel(l.minutes)}</p>
              </CardContent>
            </Card>
          </Link>
        ))}
      </div>
    </>
  );
}
