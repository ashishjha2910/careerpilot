import {
  Award, BookOpen, CalendarDays, ExternalLink, FolderGit2, GitBranch, Globe, Pencil, Plus, Search, ShieldCheck, ShieldOff,
  Star, Target, Trash2, Trophy,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { useSearchParams } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, ConfirmDialog, EmptyState, ErrorState, InfoTip, PageHeader } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger, Tooltip } from "@/components/ui/misc";
import { useCertifications, usePortfolioMutation, usePortfolioSummary, useProjects } from "@/hooks/portfolio";
import { useDebounced } from "@/hooks/queries";
import { formatDate } from "@/lib/format";
import {
  CATEGORY_LABEL, CERT_STATUS_LABEL, CERT_STATUS_VARIANT, expiryText, isSafeUrl, PROJECT_CATEGORIES, PROJECT_STATUS_LABEL,
  PROJECT_STATUS_VARIANT, PROJECT_STATUSES,
} from "@/lib/portfolio";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/services/api";
import { portfolioApi } from "@/services/portfolioApi";
import type {
  CertStatus, Certification, CertificationFilters, PortfolioSummary, Project, ProjectCategory, ProjectFilters, ProjectStatus,
} from "@/services/portfolioTypes";
import { CertificationDialog, ProjectDialog } from "./PortfolioDialogs";

const PAGE = 12;
type Tab = "projects" | "certifications";

export function PortfolioPage() {
  const [params, setParams] = useSearchParams();
  const tab: Tab = params.get("tab") === "certifications" ? "certifications" : "projects";
  const newParam = params.get("new");
  const [adding, setAdding] = useState<Tab | null>(newParam === "project" ? "projects" : newParam === "certification" ? "certifications" : null);
  const summary = usePortfolioSummary();

  const setTab = (t: string) => {
    const next = new URLSearchParams(params);
    if (t === "certifications") next.set("tab", "certifications");
    else next.delete("tab");
    next.delete("project");
    next.delete("certification");
    setParams(next, { replace: true });
  };
  const closeAdd = () => {
    setAdding(null);
    if (params.has("new")) {
      const next = new URLSearchParams(params);
      next.delete("new");
      setParams(next, { replace: true });
    }
  };

  return (
    <>
      <PageHeader title="Projects & Certifications" description="Evidence of what you've built and the credentials you hold, linked to your skills."
        actions={tab === "projects"
          ? <Button onClick={() => setAdding("projects")}><Plus /> Add project</Button>
          : <Button onClick={() => setAdding("certifications")}><Plus /> Add certification</Button>} />
      <SummaryRow summary={summary.data} loading={summary.isPending} />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="projects"><FolderGit2 className="size-3.5" /> Projects{summary.data ? ` (${summary.data.projects.total})` : ""}</TabsTrigger>
          <TabsTrigger value="certifications"><Award className="size-3.5" /> Certifications{summary.data ? ` (${summary.data.certifications.total})` : ""}</TabsTrigger>
        </TabsList>
        <TabsContent value="projects"><ProjectsView highlighted={params.get("project")} onAdd={() => setAdding("projects")} /></TabsContent>
        <TabsContent value="certifications"><CertificationsView highlighted={params.get("certification")} onAdd={() => setAdding("certifications")} /></TabsContent>
      </Tabs>
      {adding === "projects" && <ProjectDialog open onOpenChange={(o) => !o && closeAdd()} />}
      {adding === "certifications" && <CertificationDialog open onOpenChange={(o) => !o && closeAdd()} />}
    </>
  );
}

function Stat({ label, value, hint, tone }: { label: string; value: number | string; hint?: string; tone?: "warning" | "destructive" | "success" }) {
  return (
    <Card className="p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className={cn("mt-1 text-xl font-semibold tabular-nums", tone === "warning" && "text-warning", tone === "destructive" && "text-destructive",
        tone === "success" && "text-success")}>{value}</p>
      {hint && <p className="truncate text-[0.7rem] text-muted-foreground">{hint}</p>}
    </Card>
  );
}

function SummaryRow({ summary, loading }: { summary?: PortfolioSummary; loading: boolean }) {
  if (loading || !summary) {
    return <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-4" aria-busy="true">{[0, 1, 2, 3].map((i) => <Card key={i} className="h-[74px] animate-pulse bg-muted/40" />)}</div>;
  }
  const p = summary.projects;
  const c = summary.certifications;
  return (
    <section aria-label="Portfolio summary" className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-4">
      <Stat label="Projects" value={p.total} hint={`${p.completed} completed · ${p.in_progress} in progress`} />
      <Stat label="Featured" value={p.featured} hint={`${p.planning} planning · ${p.archived} archived`} />
      <Stat label="Valid certifications" value={c.valid} tone={c.valid ? "success" : undefined} hint={`${c.verified} verified by you · ${c.unverified} unverified`} />
      <Stat label="Expiring / expired" value={`${c.expiring_soon} / ${c.expired}`} tone={c.expired ? "destructive" : c.expiring_soon ? "warning" : undefined}
        hint={`Within ${summary.expiring_soon_days} days`} />
    </section>
  );
}

function Pager({ offset, total, onChange }: { offset: number; total: number; onChange: (o: number) => void }) {
  if (total <= PAGE) return null;
  return (
    <nav className="flex items-center justify-between text-sm text-muted-foreground" aria-label="Pagination">
      <span>{offset + 1}–{Math.min(offset + PAGE, total)} of {total}</span>
      <div className="flex gap-2">
        <Button size="sm" variant="outline" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - PAGE))}>Previous</Button>
        <Button size="sm" variant="outline" disabled={offset + PAGE >= total} onClick={() => onChange(offset + PAGE)}>Next</Button>
      </div>
    </nav>
  );
}

function SearchBox({ value, onChange, label, placeholder }: { value: string; onChange: (v: string) => void; label: string; placeholder: string }) {
  return (
    <div className="relative min-w-56 flex-1">
      <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
      <Input type="search" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} className="pl-8" aria-label={label} />
    </div>
  );
}

/* ------------------------------------------------------------------ Projects */

function ProjectsView({ highlighted, onAdd }: { highlighted: string | null; onAdd: () => void }) {
  const [q, setQ] = useState("");
  const [filters, setFilters] = useState<ProjectFilters>({ sort: "featured" });
  const [offset, setOffset] = useState(0);
  const debounced = useDebounced(q.trim(), 250);
  const res = useProjects({ ...filters, q: debounced || undefined, limit: PAGE, offset });
  const set = <K extends keyof ProjectFilters>(k: K, v: ProjectFilters[K]) => { setFilters((f) => ({ ...f, [k]: v })); setOffset(0); };
  const active = (filters.status ? 1 : 0) + (filters.category ? 1 : 0) + (filters.featured ? 1 : 0) + (debounced ? 1 : 0);

  return (
    <div className="space-y-4">
      <Card className="flex flex-col gap-3 p-3 lg:flex-row lg:items-center">
        <SearchBox value={q} onChange={(v) => { setQ(v); setOffset(0); }} label="Search projects" placeholder="Search name, description, technology…" />
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:flex">
          <NativeSelect aria-label="Project status" value={filters.status ?? ""} onChange={(e) => set("status", (e.target.value || undefined) as ProjectStatus | undefined)} className="lg:w-36">
            <option value="">Any status</option>
            {PROJECT_STATUSES.map((s) => <option key={s} value={s}>{PROJECT_STATUS_LABEL[s]}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Project category" value={filters.category ?? ""} onChange={(e) => set("category", (e.target.value || undefined) as ProjectCategory | undefined)} className="lg:w-36">
            <option value="">Any category</option>
            {PROJECT_CATEGORIES.map((c) => <option key={c} value={c}>{CATEGORY_LABEL[c]}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Sort projects" value={filters.sort} onChange={(e) => set("sort", e.target.value as ProjectFilters["sort"])} className="lg:w-40">
            <option value="featured">Featured first</option><option value="recent">Recently updated</option><option value="name">Name</option>
            <option value="start_date">Start date</option><option value="completion_date">Completion date</option>
          </NativeSelect>
          <button type="button" aria-pressed={!!filters.featured} onClick={() => set("featured", filters.featured ? undefined : true)}
            className={cn("h-9 rounded-md border px-3 text-xs font-medium transition-colors", filters.featured ? "border-primary bg-accent text-accent-foreground" : "bg-card hover:bg-muted")}>
            Featured only
          </button>
        </div>
        {active > 0 && <Button size="sm" variant="ghost" onClick={() => { setFilters({ sort: filters.sort }); setQ(""); setOffset(0); }}>Clear</Button>}
      </Card>

      {res.isPending && <div className="grid gap-3 md:grid-cols-2" aria-label="Loading projects">{[0, 1].map((i) => <CardSkeleton key={i} rows={4} />)}</div>}
      {res.isError && <ErrorState error={res.error} onRetry={() => res.refetch()} />}
      {res.data && res.data.total === 0 && (active > 0
        ? <Card><EmptyState icon={Search} title="No projects match" description="Try a different search or remove a filter." /></Card>
        : <Card><EmptyState icon={FolderGit2} title="No projects yet" description="Add a project you've built — a lab, a script, a coursework system. Recruiters look for evidence like this."
          action={<Button onClick={onAdd}><Plus /> Add your first project</Button>} /></Card>)}
      {res.data && res.data.items.length > 0 && (
        <>
          <div className={cn("grid gap-3 md:grid-cols-2", res.isFetching && "opacity-70")}>
            {res.data.items.map((p) => <ProjectCard key={p.id} project={p} highlighted={p.id === highlighted} />)}
          </div>
          <Pager offset={offset} total={res.data.total} onChange={setOffset} />
        </>
      )}
    </div>
  );
}

function SafeLink({ href, icon, children }: { href: string | null; icon: ReactNode; children: ReactNode }) {
  if (!href || !isSafeUrl(href)) return null; // never render javascript:/file: or other non-http links
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
      {icon}{children}<ExternalLink className="size-3" aria-hidden /><span className="sr-only"> (opens in a new tab)</span>
    </a>
  );
}

function dateSpan(p: Project) {
  if (!p.start_date && !p.completion_date) return null;
  const start = p.start_date ? formatDate(p.start_date, { month: "short", year: "numeric" }) : "?";
  const end = p.completion_date ? formatDate(p.completion_date, { month: "short", year: "numeric" }) : p.status === "in_progress" ? "Present" : "";
  return end ? `${start} – ${end}` : start;
}

function ProjectCard({ project: p, highlighted }: { project: Project; highlighted: boolean }) {
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const remove = usePortfolioMutation(() => portfolioApi.deleteProject(p.id));
  const span = dateSpan(p);

  return (
    <Card className={cn("flex flex-col gap-3 p-4", highlighted && "ring-2 ring-ring")} aria-label={`Project: ${p.name}`}>
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <h3 className="flex items-center gap-1.5 font-medium">
            {p.is_featured && <Star className="size-4 shrink-0 fill-warning text-warning" aria-label="Featured" />}
            <span className="line-clamp-2">{p.name}</span>
          </h3>
          <p className="text-xs text-muted-foreground">
            {[p.role, CATEGORY_LABEL[p.category]].filter(Boolean).join(" · ")}
          </p>
        </div>
        <Badge variant={PROJECT_STATUS_VARIANT[p.status]}>{PROJECT_STATUS_LABEL[p.status]}</Badge>
        <div className="flex shrink-0">
          <Tooltip content="Edit"><Button size="icon-sm" variant="ghost" aria-label={`Edit ${p.name}`} onClick={() => setEditing(true)}><Pencil /></Button></Tooltip>
          <Tooltip content="Delete"><Button size="icon-sm" variant="ghost" aria-label={`Delete ${p.name}`} onClick={() => setDeleting(true)}><Trash2 /></Button></Tooltip>
        </div>
      </div>
      {p.description && <p className="line-clamp-3 text-sm text-foreground/85">{p.description}</p>}
      {(p.problem_statement || p.solution) && (
        <dl className="grid gap-2 text-xs sm:grid-cols-2">
          {p.problem_statement && <div><dt className="font-medium text-muted-foreground">Problem</dt><dd className="line-clamp-3">{p.problem_statement}</dd></div>}
          {p.solution && <div><dt className="font-medium text-muted-foreground">Solution</dt><dd className="line-clamp-3">{p.solution}</dd></div>}
        </dl>
      )}
      {p.technologies.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label="Technology stack">
          {p.technologies.map((t) => <li key={t}><Badge variant="outline">{t}</Badge></li>)}
        </ul>
      )}
      {p.skills.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs text-muted-foreground">Skills:</span>
          {p.skills.map((s) => <Badge key={s.id} variant="default">{s.name}</Badge>)}
        </div>
      )}
      {(p.outcomes.length > 0 || p.achievements.length > 0) && (
        <ul className="space-y-1 text-xs">
          {p.outcomes.slice(0, 3).map((o) => <li key={`o-${o}`} className="flex gap-1.5"><Target className="mt-0.5 size-3 shrink-0 text-success" aria-hidden />{o}</li>)}
          {p.achievements.slice(0, 3).map((a) => <li key={`a-${a}`} className="flex gap-1.5"><Trophy className="mt-0.5 size-3 shrink-0 text-warning" aria-hidden />{a}</li>)}
        </ul>
      )}
      <div className="mt-auto flex flex-wrap items-center gap-x-4 gap-y-1 border-t pt-3">
        {span && <span className="inline-flex items-center gap-1 text-xs text-muted-foreground"><CalendarDays className="size-3" aria-hidden />{span}</span>}
        <SafeLink href={p.repository_url} icon={<GitBranch className="size-3" aria-hidden />}>Repository</SafeLink>
        <SafeLink href={p.demo_url} icon={<Globe className="size-3" aria-hidden />}>Live demo</SafeLink>
        <SafeLink href={p.documentation_url} icon={<BookOpen className="size-3" aria-hidden />}>Docs</SafeLink>
      </div>
      {editing && <ProjectDialog project={p} open onOpenChange={(o) => !o && setEditing(false)} />}
      <ConfirmDialog open={deleting} onOpenChange={setDeleting} destructive confirmLabel="Delete project" title={`Delete “${p.name}”?`}
        description="This removes the project and its skill links. Your skills themselves aren't changed. This can't be undone."
        onConfirm={() => remove.mutateAsync(undefined).then(() => toast.success("Project deleted")).catch((e: unknown) => { toast.error(errorMessage(e)); })} />
    </Card>
  );
}

/* ------------------------------------------------------------ Certifications */

function CertificationsView({ highlighted, onAdd }: { highlighted: string | null; onAdd: () => void }) {
  const [q, setQ] = useState("");
  const [filters, setFilters] = useState<CertificationFilters>({ sort: "recent" });
  const [offset, setOffset] = useState(0);
  const debounced = useDebounced(q.trim(), 250);
  const res = useCertifications({ ...filters, q: debounced || undefined, limit: PAGE, offset });
  const set = <K extends keyof CertificationFilters>(k: K, v: CertificationFilters[K]) => { setFilters((f) => ({ ...f, [k]: v })); setOffset(0); };
  const active = (filters.status ? 1 : 0) + (filters.verified !== undefined ? 1 : 0) + (debounced ? 1 : 0);

  return (
    <div className="space-y-4">
      <Card className="flex flex-col gap-3 p-3 lg:flex-row lg:items-center">
        <SearchBox value={q} onChange={(v) => { setQ(v); setOffset(0); }} label="Search certifications" placeholder="Search name, issuer, credential ID…" />
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:flex">
          <NativeSelect aria-label="Certification status" value={filters.status ?? ""} onChange={(e) => set("status", (e.target.value || undefined) as CertStatus | undefined)} className="lg:w-36">
            <option value="">Any validity</option>
            {(Object.keys(CERT_STATUS_LABEL) as CertStatus[]).map((s) => <option key={s} value={s}>{CERT_STATUS_LABEL[s]}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Verification" value={filters.verified === undefined ? "" : String(filters.verified)}
            onChange={(e) => set("verified", e.target.value === "" ? undefined : e.target.value === "true")} className="lg:w-36">
            <option value="">Verified or not</option><option value="true">Verified by you</option><option value="false">Unverified</option>
          </NativeSelect>
          <NativeSelect aria-label="Sort certifications" value={filters.sort} onChange={(e) => set("sort", e.target.value as CertificationFilters["sort"])} className="col-span-2 sm:col-span-1 lg:w-36">
            <option value="recent">Recently updated</option><option value="name">Name</option><option value="issue_date">Issue date</option><option value="expiry_date">Expiry date</option>
          </NativeSelect>
        </div>
        {active > 0 && <Button size="sm" variant="ghost" onClick={() => { setFilters({ sort: filters.sort }); setQ(""); setOffset(0); }}>Clear</Button>}
      </Card>

      {res.isPending && <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3" aria-label="Loading certifications">{[0, 1, 2].map((i) => <CardSkeleton key={i} />)}</div>}
      {res.isError && <ErrorState error={res.error} onRetry={() => res.refetch()} />}
      {res.data && res.data.total === 0 && (active > 0
        ? <Card><EmptyState icon={Search} title="No certifications match" description="Try a different search or remove a filter." /></Card>
        : <Card><EmptyState icon={Award} title="No certifications yet" description="Record certifications you've earned, with issue and expiry dates so you're reminded before they lapse."
          action={<Button onClick={onAdd}><Plus /> Add a certification</Button>} /></Card>)}
      {res.data && res.data.items.length > 0 && (
        <>
          <div className={cn("grid gap-3 md:grid-cols-2 xl:grid-cols-3", res.isFetching && "opacity-70")}>
            {res.data.items.map((c) => <CertificationCard key={c.id} cert={c} highlighted={c.id === highlighted} />)}
          </div>
          <Pager offset={offset} total={res.data.total} onChange={setOffset} />
        </>
      )}
    </div>
  );
}

function CertificationCard({ cert: c, highlighted }: { cert: Certification; highlighted: boolean }) {
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const remove = usePortfolioMutation(() => portfolioApi.deleteCertification(c.id));
  const verify = usePortfolioMutation((v: boolean) => portfolioApi.setVerification(c.id, v));

  return (
    <Card className={cn("flex flex-col gap-3 p-4", highlighted && "ring-2 ring-ring")} aria-label={`Certification: ${c.name}`}>
      <div className="flex items-start gap-2">
        <div className="grid size-9 shrink-0 place-items-center rounded-md bg-accent text-accent-foreground"><Award className="size-4" aria-hidden /></div>
        <div className="min-w-0 flex-1">
          <h3 className="line-clamp-2 font-medium">{c.name}</h3>
          <p className="truncate text-xs text-muted-foreground">{c.issuer ?? "Issuer not recorded"}</p>
        </div>
        <div className="flex shrink-0">
          <Tooltip content="Edit"><Button size="icon-sm" variant="ghost" aria-label={`Edit ${c.name}`} onClick={() => setEditing(true)}><Pencil /></Button></Tooltip>
          <Tooltip content="Delete"><Button size="icon-sm" variant="ghost" aria-label={`Delete ${c.name}`} onClick={() => setDeleting(true)}><Trash2 /></Button></Tooltip>
        </div>
      </div>
      <div className="flex flex-wrap gap-1.5">
        <Badge variant={CERT_STATUS_VARIANT[c.status]}>{CERT_STATUS_LABEL[c.status]}</Badge>
        {c.is_verified
          ? <Badge variant="success"><ShieldCheck /> Verified by you</Badge>
          : <Badge variant="outline">Unverified</Badge>}
        {c.is_verified && c.verified_at && (
          <InfoTip label="About this verification">
            You marked this verified on {formatDate(c.verified_at)}.{c.verification_note ? ` Note: ${c.verification_note}` : ""} CareerPilot doesn't check credentials automatically.
          </InfoTip>
        )}
      </div>
      <dl className="grid grid-cols-2 gap-2 text-xs">
        <div><dt className="text-muted-foreground">Issued</dt><dd>{formatDate(c.issue_date)}</dd></div>
        <div><dt className="text-muted-foreground">Expires</dt><dd>{c.expiry_date ? formatDate(c.expiry_date) : "No expiry"}</dd></div>
        {c.credential_id && <div className="col-span-2"><dt className="text-muted-foreground">Credential ID</dt><dd className="break-all font-mono">{c.credential_id}</dd></div>}
      </dl>
      <p className={cn("text-xs", c.status === "expired" ? "text-destructive" : c.status === "expiring_soon" ? "text-warning" : "text-muted-foreground")}>{expiryText(c)}</p>
      {c.skills.length > 0 && <div className="flex flex-wrap gap-1.5">{c.skills.map((s) => <Badge key={s.id} variant="default">{s.name}</Badge>)}</div>}
      <div className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t pt-3">
        {c.credential_url && isSafeUrl(c.credential_url)
          ? <SafeLink href={c.credential_url} icon={null}>Verification page</SafeLink>
          : <span className="text-xs text-muted-foreground">No verification link</span>}
        <Button size="sm" variant="ghost" onClick={() => setVerifying(true)}>
          {c.is_verified ? <><ShieldOff /> Mark unverified</> : <><ShieldCheck /> Mark verified</>}
        </Button>
      </div>
      {editing && <CertificationDialog certification={c} open onOpenChange={(o) => !o && setEditing(false)} />}
      <ConfirmDialog open={verifying} onOpenChange={setVerifying} confirmLabel={c.is_verified ? "Mark unverified" : "Mark verified"}
        title={c.is_verified ? "Mark as unverified?" : "Mark as verified?"}
        description={c.is_verified
          ? "The verified date will be cleared."
          : "Only do this if you've checked the credential yourself, for example on the issuer's verification page. This is your own record; CareerPilot doesn't verify credentials automatically."}
        onConfirm={() => verify.mutateAsync(!c.is_verified)
          .then(() => toast.success(c.is_verified ? "Marked as unverified" : "Marked as verified"))
          .catch((e: unknown) => { toast.error(errorMessage(e)); })} />
      <ConfirmDialog open={deleting} onOpenChange={setDeleting} destructive confirmLabel="Delete certification" title={`Delete “${c.name}”?`}
        description="This removes the certification and its skill links. Your skills themselves aren't changed. This can't be undone."
        onConfirm={() => remove.mutateAsync(undefined).then(() => toast.success("Certification deleted")).catch((e: unknown) => { toast.error(errorMessage(e)); })} />
    </Card>
  );
}
