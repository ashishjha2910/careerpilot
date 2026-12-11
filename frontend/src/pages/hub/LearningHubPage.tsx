import {
  AlertTriangle, BadgeCheck, Bookmark, BookmarkCheck, BookOpen, Check, ExternalLink, Library, Link2, MoreHorizontal, Pencil, Plus, Search, Star, Timer, Trash2,
} from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, ConfirmDialog, EmptyState, ErrorState, PageHeader } from "@/components/common";
import { LogTimeDialog } from "@/components/learning/shared";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
  Tabs, TabsContent, TabsList, TabsTrigger, Tooltip,
} from "@/components/ui/misc";
import { useCatalog, useGoals, useLearningMutation, useResources } from "@/hooks/learning";
import { useDebounced } from "@/hooks/queries";
import { formatDate, humanize } from "@/lib/format";
import { costLabel, LINK_STATUS_LABEL, minutesLabel } from "@/lib/learning";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/services/api";
import { resourcesApi } from "@/services/learningApi";
import type { Difficulty, Resource, ResourceFilters, ResourceStatus, ResourceType } from "@/services/learningTypes";
import { DIFFICULTIES, RESOURCE_TYPES, ResourceDialog } from "./ResourceDialog";

const PAGE = 24;

function hostOf(url: string) {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

export function LearningHubPage() {
  const [tab, setTab] = useState("library");
  const [adding, setAdding] = useState(false);
  return (
    <>
      <PageHeader title="Learning Hub" description="Your library of documentation, courses and labs, plus a curated set of official docs whose links were checked."
        actions={<Button onClick={() => setAdding(true)}><Plus /> Add resource</Button>} />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="library"><Library className="size-3.5" /> My library</TabsTrigger>
          <TabsTrigger value="catalog"><BadgeCheck className="size-3.5" /> Curated catalogue</TabsTrigger>
        </TabsList>
        <TabsContent value="library"><LibraryView onAdd={() => setAdding(true)} onBrowse={() => setTab("catalog")} /></TabsContent>
        <TabsContent value="catalog"><CatalogView enabled={tab === "catalog"} /></TabsContent>
      </Tabs>
      {adding && <ResourceDialog open onOpenChange={(o) => !o && setAdding(false)} />}
    </>
  );
}

function LibraryView({ onAdd, onBrowse }: { onAdd: () => void; onBrowse: () => void }) {
  const [params] = useSearchParams();
  const goals = useGoals();
  const [q, setQ] = useState(() => params.get("q") ?? "");
  const [filters, setFilters] = useState<ResourceFilters>({ sort: "recent" });
  const [offset, setOffset] = useState(0);
  const debounced = useDebounced(q.trim(), 250);
  const query: ResourceFilters = { ...filters, q: debounced || undefined, limit: PAGE, offset };
  const res = useResources(query);
  const set = <K extends keyof ResourceFilters>(k: K, v: ResourceFilters[K]) => { setFilters((f) => ({ ...f, [k]: v })); setOffset(0); };
  const highlighted = params.get("resource");
  const active = Object.entries(filters).filter(([k, v]) => k !== "sort" && v !== undefined && v !== false).length + (debounced ? 1 : 0);

  return (
    <div className="space-y-4">
      <Card className="flex flex-col gap-3 p-3 lg:flex-row lg:flex-wrap lg:items-center">
        <div className="relative min-w-56 flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input value={q} onChange={(e) => { setQ(e.target.value); setOffset(0); }} placeholder="Search title, provider, topic…" className="pl-8" aria-label="Search resources" />
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:flex">
          <NativeSelect aria-label="Career path" value={filters.goal_id ?? ""} onChange={(e) => set("goal_id", e.target.value || undefined)} className="lg:w-40">
            <option value="">All career paths</option>
            {goals.data?.map((g) => <option key={g.id} value={g.id}>{g.title}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Type" value={filters.resource_type ?? ""} onChange={(e) => set("resource_type", (e.target.value || undefined) as ResourceType | undefined)} className="lg:w-36">
            <option value="">All types</option>
            {RESOURCE_TYPES.map((t) => <option key={t} value={t}>{humanize(t)}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Difficulty" value={filters.difficulty ?? ""} onChange={(e) => set("difficulty", (e.target.value || undefined) as Difficulty | undefined)} className="lg:w-36">
            <option value="">Any level</option>
            {DIFFICULTIES.map((d) => <option key={d} value={d}>{humanize(d)}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Status" value={filters.status ?? ""} onChange={(e) => set("status", (e.target.value || undefined) as ResourceStatus | undefined)} className="lg:w-36">
            <option value="">Any status</option>
            <option value="not_started">Not started</option><option value="in_progress">In progress</option><option value="completed">Completed</option>
          </NativeSelect>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Toggle on={!!filters.free_only} onClick={() => set("free_only", filters.free_only ? undefined : true)} label="Verified free" />
          <Toggle on={!!filters.bookmarked} onClick={() => set("bookmarked", filters.bookmarked ? undefined : true)} label="Bookmarked" />
          <NativeSelect aria-label="Sort" value={filters.sort} onChange={(e) => set("sort", e.target.value as ResourceFilters["sort"])} className="w-32">
            <option value="recent">Newest</option><option value="title">Title</option><option value="rating">Rating</option><option value="status">Status</option>
          </NativeSelect>
          {active > 0 && <Button size="sm" variant="ghost" onClick={() => { setFilters({ sort: filters.sort }); setQ(""); setOffset(0); }}>Clear</Button>}
        </div>
      </Card>

      {res.isPending && <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{[0, 1, 2].map((i) => <CardSkeleton key={i} />)}</div>}
      {res.isError && <ErrorState error={res.error} onRetry={() => res.refetch()} />}
      {res.data && res.data.total === 0 && (
        active > 0 ? <Card><EmptyState icon={Search} title="No resources match" description="Try removing a filter." /></Card> : (
          <Card><EmptyState icon={BookOpen} title="Your library is empty" description="Add the official docs and courses you use, or start from the curated catalogue."
            action={<div className="flex gap-2"><Button onClick={onBrowse}><BadgeCheck /> Browse catalogue</Button><Button variant="outline" onClick={onAdd}><Plus /> Add your own</Button></div>} /></Card>
        )
      )}
      {res.data && res.data.items.length > 0 && (
        <>
          <div className={cn("grid gap-3 md:grid-cols-2 xl:grid-cols-3", res.isFetching && "opacity-70")}>
            {res.data.items.map((r) => <ResourceCard key={r.id} r={r} highlighted={r.id === highlighted} />)}
          </div>
          <div className="flex items-center justify-between text-sm text-muted-foreground">
            <span>{offset + 1}–{Math.min(offset + PAGE, res.data.total)} of {res.data.total}</span>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={offset === 0} onClick={() => setOffset((o) => Math.max(0, o - PAGE))}>Previous</Button>
              <Button size="sm" variant="outline" disabled={offset + PAGE >= res.data.total} onClick={() => setOffset((o) => o + PAGE)}>Next</Button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function Toggle({ on, onClick, label }: { on: boolean; onClick: () => void; label: string }) {
  return (
    <button type="button" aria-pressed={on} onClick={onClick}
      className={cn("h-9 rounded-md border px-3 text-xs font-medium transition-colors", on ? "border-primary bg-accent text-accent-foreground" : "bg-card hover:bg-muted")}>
      {label}
    </button>
  );
}

function ResourceCard({ r, highlighted }: { r: Resource; highlighted: boolean }) {
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [logging, setLogging] = useState(false);
  const patch = useLearningMutation((b: Parameters<typeof resourcesApi.patch>[1]) => resourcesApi.patch(r.id, b));
  const check = useLearningMutation(() => resourcesApi.checkLink(r.id));
  const remove = useLearningMutation(() => resourcesApi.remove(r.id));
  const cost = costLabel(r.cost, r.cost_verified_at);
  const linkBad = r.link_status === "broken" || r.link_status === "blocked";

  return (
    <Card className={cn("flex flex-col gap-3 p-4", highlighted && "ring-2 ring-ring")}>
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <a href={r.url} target="_blank" rel="noopener noreferrer" className="group inline-flex items-start gap-1 font-medium hover:underline">
            <span className="line-clamp-2">{r.title}</span><ExternalLink className="mt-1 size-3 shrink-0 text-muted-foreground" aria-hidden />
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
          <p className="truncate text-xs text-muted-foreground">{r.provider ?? hostOf(r.url)}</p>
        </div>
        <Tooltip content={r.bookmarked ? "Remove bookmark" : "Bookmark"}>
          <Button size="icon-sm" variant="ghost" aria-pressed={r.bookmarked} aria-label="Bookmark" onClick={() => patch.mutate({ bookmarked: !r.bookmarked })}>
            {r.bookmarked ? <BookmarkCheck className="text-primary" /> : <Bookmark />}
          </Button>
        </Tooltip>
        <DropdownMenu>
          <DropdownMenuTrigger asChild><Button size="icon-sm" variant="ghost" aria-label="Resource actions"><MoreHorizontal /></Button></DropdownMenuTrigger>
          <DropdownMenuContent>
            <DropdownMenuItem onSelect={() => setLogging(true)}><Timer /> Log study time</DropdownMenuItem>
            <DropdownMenuItem onSelect={() => setEditing(true)}><Pencil /> Edit</DropdownMenuItem>
            <DropdownMenuItem onSelect={() => check.mutate(undefined, {
              onSuccess: (c) => (c.status === "ok" || c.status === "redirected" ? toast.success(c.detail) : toast.warning(c.detail)),
              onError: (e) => toast.error(errorMessage(e)),
            })}><Link2 /> Check link</DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem className="text-destructive focus:text-destructive" onSelect={() => setDeleting(true)}><Trash2 /> Delete</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
      {r.description && <p className="line-clamp-2 text-xs text-foreground/80">{r.description}</p>}
      <div className="flex flex-wrap gap-1.5">
        <Badge variant="outline">{humanize(r.resource_type)}</Badge>
        {r.difficulty && <Badge variant="secondary">{humanize(r.difficulty)}</Badge>}
        {r.skill_name && <Badge variant="default">{r.skill_name}</Badge>}
        <Tooltip content={r.cost_notes ?? (cost.verified ? "Price was checked" : "Price hasn't been checked")}>
          <span><Badge variant={cost.verified ? "success" : "outline"}>{cost.label}</Badge></span>
        </Tooltip>
        {linkBad && <Tooltip content={`${LINK_STATUS_LABEL[r.link_status]}${r.link_checked_at ? ` · checked ${formatDate(r.link_checked_at)}` : ""}`}>
          <span><Badge variant="destructive"><AlertTriangle /> {LINK_STATUS_LABEL[r.link_status]}</Badge></span></Tooltip>}
        {r.catalog_key && <Tooltip content="From the curated catalogue"><span><Badge variant="outline"><BadgeCheck /> Curated</Badge></span></Tooltip>}
      </div>
      <div className="mt-auto flex items-center justify-between gap-2 border-t pt-3">
        <NativeSelect aria-label="Learning status" value={r.status} onChange={(e) => patch.mutate({ status: e.target.value })} className="h-8 w-36 text-xs">
          <option value="not_started">Not started</option><option value="in_progress">In progress</option><option value="completed">Completed</option>
        </NativeSelect>
        <div className="flex items-center" role="radiogroup" aria-label="Usefulness rating">
          {[1, 2, 3, 4, 5].map((n) => (
            <button key={n} role="radio" aria-checked={r.rating === n} aria-label={`${n} star${n > 1 ? "s" : ""}`}
              onClick={() => patch.mutate(r.rating === n ? { clear_rating: true } : { rating: n })} className="p-0.5">
              <Star className={cn("size-3.5", (r.rating ?? 0) >= n ? "fill-warning text-warning" : "text-muted-foreground/50")} />
            </button>
          ))}
        </div>
      </div>
      {(r.estimated_minutes || r.linked_task_count > 0) && (
        <p className="-mt-1 text-xs text-muted-foreground">
          {r.estimated_minutes ? `~${minutesLabel(r.estimated_minutes)}` : ""}{r.estimated_minutes && r.linked_task_count ? " · " : ""}
          {r.linked_task_count ? `used in ${r.linked_task_count} roadmap task${r.linked_task_count === 1 ? "" : "s"}` : ""}
        </p>
      )}
      {editing && <ResourceDialog resource={r} open onOpenChange={(o) => !o && setEditing(false)} />}
      {logging && <LogTimeDialog open onOpenChange={(o) => !o && setLogging(false)} resourceId={r.id} title={r.title} />}
      <ConfirmDialog open={deleting} onOpenChange={setDeleting} destructive confirmLabel="Delete" title="Delete this resource?"
        description={r.linked_task_count ? `It's linked to ${r.linked_task_count} roadmap task(s); the links are removed.` : r.title}
        onConfirm={async () => { try { await remove.mutateAsync(undefined); toast.success("Resource deleted"); } catch (err) { toast.error(errorMessage(err)); } }} />
    </Card>
  );
}

function CatalogView({ enabled }: { enabled: boolean }) {
  const catalog = useCatalog(enabled);
  const add = useLearningMutation(resourcesApi.addFromCatalog);
  const [skill, setSkill] = useState("");
  if (catalog.isPending) return <CardSkeleton rows={6} />;
  if (catalog.isError) return <ErrorState error={catalog.error} onRetry={() => catalog.refetch()} />;
  const skills = Array.from(new Set(catalog.data.map((c) => c.skill))).sort();
  const items = catalog.data.filter((c) => !skill || c.skill === skill);
  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-muted-foreground">
          Official documentation and free books. Every link was opened and confirmed working on {formatDate(catalog.data[0]?.verified_on)}. Free labels say what was checked.
        </p>
        <NativeSelect aria-label="Filter by skill" value={skill} onChange={(e) => setSkill(e.target.value)} className="sm:w-48">
          <option value="">All skills</option>
          {skills.map((s) => <option key={s}>{s}</option>)}
        </NativeSelect>
      </div>
      <Card className="divide-y">
        {items.map((c) => (
          <div key={c.key} className="flex flex-col gap-2 p-3 sm:flex-row sm:items-center">
            <div className="min-w-0 flex-1">
              <a href={c.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-sm font-medium hover:underline">
                {c.title}<ExternalLink className="size-3 text-muted-foreground" aria-hidden /><span className="sr-only"> (opens in a new tab)</span>
              </a>
              <p className="text-xs text-muted-foreground">{c.provider} · {humanize(c.resource_type)} · {humanize(c.difficulty)} · {c.skill}</p>
              <p className="text-xs text-muted-foreground">{c.cost_notes}</p>
            </div>
            {c.resource_id ? (
              <Badge variant="success" className="self-start sm:self-center"><Check /> In library</Badge>
            ) : (
              <Button size="sm" variant="outline" className="self-start sm:self-center" loading={add.isPending && add.variables === c.key}
                onClick={() => add.mutate(c.key, { onSuccess: () => toast.success("Added to your library"), onError: (e) => toast.error(errorMessage(e)) })}>
                <Plus /> Add
              </Button>
            )}
          </div>
        ))}
      </Card>
    </div>
  );
}
