import { useQuery } from "@tanstack/react-query";
import { Award, BookOpen, Briefcase, CornerDownLeft, FileText, FolderKanban, Loader2, MessagesSquare, Route, Search, Sparkles, Target } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { useDebounced } from "@/hooks/queries";
import { errorMessage } from "@/services/api";
import { systemApi } from "@/services/endpoints";
import type { SearchHit } from "@/services/types";
import { cn } from "@/lib/utils";

const ICONS = { job: Briefcase, skill: Sparkles, page: FileText, goal: Target, roadmap: Route, resource: BookOpen, project: FolderKanban, certification: Award, interview_question: MessagesSquare } as const;

export function GlobalSearch() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const debounced = useDebounced(query.trim(), 200);
  const navigate = useNavigate();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const search = useQuery({
    queryKey: ["search", debounced],
    queryFn: ({ signal }) => systemApi.search(debounced, signal),
    enabled: open && debounced.length > 0,
    staleTime: 30_000,
  });
  const results: SearchHit[] = search.data?.results ?? [];

  useEffect(() => setActive(0), [debounced]);

  const go = (hit: SearchHit) => {
    setOpen(false);
    setQuery("");
    navigate(hit.url);
  };

  return (
    <>
      <button onClick={() => setOpen(true)}
        className="flex h-9 w-full max-w-md items-center gap-2 rounded-md border bg-card px-3 text-sm text-muted-foreground shadow-xs transition-colors hover:border-ring/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40"
        aria-label="Search">
        <Search className="size-4" aria-hidden />
        <span className="flex-1 truncate text-left">Search goals, roadmaps, resources, skills…</span>
        <kbd className="hidden rounded border bg-muted px-1.5 font-sans text-[0.65rem] sm:inline">Ctrl K</kbd>
      </button>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="top-[15%] max-w-xl translate-y-0 gap-0 p-0" hideClose aria-describedby={undefined}>
          <DialogTitle className="sr-only">Search</DialogTitle>
          <div className="flex items-center gap-2 border-b px-4">
            <Search className="size-4 text-muted-foreground" aria-hidden />
            <input autoFocus value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search goals, roadmaps, resources, skills…"
              className="h-12 flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground"
              role="combobox" aria-expanded={results.length > 0} aria-controls="search-results" aria-activedescendant={results[active] ? `hit-${active}` : undefined}
              onKeyDown={(e) => {
                if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, results.length - 1)); }
                if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
                if (e.key === "Enter" && results[active]) go(results[active]);
              }} />
            {search.isFetching && <Loader2 className="size-4 animate-spin text-muted-foreground" aria-label="Searching" />}
          </div>
          <div id="search-results" role="listbox" className="max-h-80 overflow-y-auto p-2">
            {!debounced && <p className="px-3 py-6 text-center text-sm text-muted-foreground">Type to search your jobs, skills and pages.</p>}
            {search.isError && <p className="px-3 py-6 text-center text-sm text-destructive">{errorMessage(search.error)}</p>}
            {debounced && search.isSuccess && results.length === 0 && (
              <p className="px-3 py-6 text-center text-sm text-muted-foreground">No results for “{debounced}”.</p>
            )}
            {results.map((hit, i) => {
              const Icon = ICONS[hit.type];
              return (
                <button key={`${hit.type}-${hit.id}`} id={`hit-${i}`} role="option" aria-selected={i === active}
                  onMouseEnter={() => setActive(i)} onClick={() => go(hit)}
                  className={cn("flex w-full items-center gap-3 rounded-md px-3 py-2 text-left", i === active && "bg-accent")}>
                  <Icon className="size-4 shrink-0 text-muted-foreground" aria-hidden />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium">{hit.title}</span>
                    {hit.subtitle && <span className="block truncate text-xs text-muted-foreground">{hit.subtitle}</span>}
                  </span>
                  {i === active && <CornerDownLeft className="size-3.5 text-muted-foreground" aria-hidden />}
                </button>
              );
            })}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
