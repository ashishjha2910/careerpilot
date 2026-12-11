import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Database, Download, Monitor, Moon, Sun } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog, PageHeader } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/context/AuthContext";
import { useTheme, type Theme } from "@/context/ThemeContext";
import { useDashboard, useHealth } from "@/hooks/queries";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { buildUrl, errorMessage } from "@/services/api";
import { systemApi } from "@/services/endpoints";

const THEMES: { value: Theme; label: string; icon: typeof Sun }[] = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System", icon: Monitor },
];

export function SettingsPage() {
  const { user } = useAuth();
  const { theme, setTheme } = useTheme();
  const health = useHealth();
  const dashboard = useDashboard();
  const qc = useQueryClient();
  const [confirmClear, setConfirmClear] = useState(false);
  const [exporting, setExporting] = useState(false);

  const exportData = async () => {
    setExporting(true);
    try {
      const res = await fetch(buildUrl("/export"), { credentials: "same-origin" });
      if (!res.ok) throw new Error(`Export failed (${res.status}).`);
      const blob = await res.blob();
      const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? "careerpilot-export.json";
      const url = URL.createObjectURL(blob);
      const a = Object.assign(document.createElement("a"), { href: url, download: name });
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      toast.success("Export downloaded");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setExporting(false);
    }
  };
  const isDev = health.data?.environment === "development";
  const hasSample = dashboard.data?.has_sample_data ?? false;

  const refresh = () => qc.invalidateQueries();
  const load = useMutation({
    mutationFn: systemApi.loadSampleData,
    onSuccess: (r) => { toast.success(`Loaded ${r.jobs_created} sample jobs`); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader title="Settings" description="Appearance, account and development tools." />
      <div className="grid max-w-3xl gap-4">
        <Card>
          <CardHeader><CardTitle>Appearance</CardTitle><CardDescription>Light is the default. Your choice is saved in this browser.</CardDescription></CardHeader>
          <CardContent>
            <div className="grid grid-cols-3 gap-2" role="radiogroup" aria-label="Theme">
              {THEMES.map((t) => (
                <button key={t.value} role="radio" aria-checked={theme === t.value} onClick={() => setTheme(t.value)}
                  className={cn("flex items-center justify-center gap-2 rounded-lg border px-3 py-2.5 text-sm transition-colors", theme === t.value ? "border-primary bg-accent text-accent-foreground" : "hover:bg-muted")}>
                  <t.icon className="size-4" aria-hidden /> {t.label}
                </button>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Account</CardTitle><CardDescription>Single owner account for this CareerPilot installation.</CardDescription></CardHeader>
          <CardContent>
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <div><dt className="text-xs text-muted-foreground">Name</dt><dd className="font-medium">{user?.full_name}</dd></div>
              <div><dt className="text-xs text-muted-foreground">Email</dt><dd className="font-medium">{user?.email}</dd></div>
              <div><dt className="text-xs text-muted-foreground">Member since</dt><dd>{formatDate(user?.created_at)}</dd></div>
              <div><dt className="text-xs text-muted-foreground">Server</dt><dd>{health.data ? `v${health.data.version} · ${health.data.environment} · schema ${health.data.migration_revision ?? "unknown"}` : "—"}</dd></div>
            </dl>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Export &amp; backup</CardTitle>
            <CardDescription>
              Download everything (profile, goals, roadmaps, study time, resources, jobs, applications) as JSON. Passwords, sessions and OAuth tokens are never included.
              For a full database backup, see “Backup and recovery” in the README.
            </CardDescription>
          </CardHeader>
          <CardContent><Button variant="outline" onClick={exportData} loading={exporting}><Download /> Export my data</Button></CardContent>
        </Card>

        {isDev && (
          <Card className="border-dashed">
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><Database className="size-4 text-muted-foreground" aria-hidden /> Sample data <Badge variant="sample">Development only</Badge></CardTitle>
              <CardDescription>
                Load fictional jobs, scores and applications to try the dashboard. Every sample row is flagged in the database, labelled “Sample” in the UI, and removed in one click.
                Hidden when ENVIRONMENT is not “development”.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => load.mutate()} loading={load.isPending} disabled={hasSample}>Load sample data</Button>
              <Button variant="ghost" onClick={() => setConfirmClear(true)} disabled={!hasSample}>Clear sample data</Button>
              {hasSample && <span className="self-center text-xs text-muted-foreground">Sample data is currently loaded.</span>}
            </CardContent>
          </Card>
        )}
      </div>
      <ConfirmDialog open={confirmClear} onOpenChange={setConfirmClear} destructive confirmLabel="Clear sample data"
        title="Remove all sample data?" description="Deletes every sample job, score, resume and application. Your real data and profile are not touched."
        onConfirm={async () => {
          try {
            const r = await systemApi.clearSampleData();
            toast.success(`Removed ${r.jobs_removed} sample jobs`);
            refresh();
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }} />
    </>
  );
}
