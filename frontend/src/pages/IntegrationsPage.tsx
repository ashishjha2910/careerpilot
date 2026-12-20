import { Bot, Briefcase, Building2, Globe, Link2, Mail, RefreshCw, ShieldCheck, Unplug, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";
import { toast } from "sonner";
import { CardSkeleton, ConfirmDialog, ErrorState, PageHeader } from "@/components/common";
import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useGmail, useJobpilotMutation } from "@/hooks/jobpilot";
import { useIntegrations } from "@/hooks/queries";
import { formatDate, timeAgo } from "@/lib/format";
import { errorMessage } from "@/services/api";
import { jobpilotApi } from "@/services/jobpilotApi";
import type { IntegrationState, IntegrationStatus } from "@/services/types";

const CALLBACK_MESSAGES: Record<string, [ok: boolean, text: string]> = {
  connected: [true, "Gmail connected (read-only)."],
  denied: [false, "Gmail connection was cancelled."],
  invalid: [false, "That sign-in link expired or was already used. Try connecting again."],
  failed: [false, "Google sign-in didn't complete. Check the Google credentials in .env and try again."],
  signin: [false, "Sign in to CareerPilot first, then connect Gmail."],
};

function GmailPanel() {
  const gmail = useGmail();
  const [params, setParams] = useSearchParams();
  const [confirm, setConfirm] = useState(false);
  const connect = useJobpilotMutation(() => jobpilotApi.gmailConnect());
  const sync = useJobpilotMutation(() => jobpilotApi.gmailSync(14));
  const disconnect = useJobpilotMutation(() => jobpilotApi.gmailDisconnect());
  const fail = (e: unknown) => toast.error(errorMessage(e));

  useEffect(() => {
    const result = params.get("gmail");
    if (!result) return;
    const msg = CALLBACK_MESSAGES[result];
    if (msg) (msg[0] ? toast.success : toast.error)(msg[1]);
    const next = new URLSearchParams(params);
    next.delete("gmail");
    setParams(next, { replace: true });
  }, [params, setParams]);

  if (gmail.isPending) return <CardSkeleton rows={3} />;
  if (gmail.isError) return <ErrorState error={gmail.error} onRetry={() => gmail.refetch()} />;
  const g = gmail.data;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Mail className="size-4 text-muted-foreground" aria-hidden /> Gmail job alerts</CardTitle>
        <CardDescription>Read-only. CareerPilot scans alert emails from LinkedIn, Naukri, Indeed and Foundit for job links, and never sends, labels or deletes mail.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {!g.configured && (
          <div className="rounded-md border border-dashed p-3 text-foreground/85">
            <p className="font-medium">Not configured</p>
            <p className="mt-1">Create an OAuth client (type “Web application”) in Google Cloud Console with the Gmail API enabled, add the redirect URI
              <code className="mx-1 rounded bg-muted px-1">http://localhost:8000/api/v1/integrations/gmail/callback</code>, then set GOOGLE_CLIENT_ID,
              GOOGLE_CLIENT_SECRET and TOKEN_ENCRYPTION_KEY in .env and restart. Manual import works without any of this.</p>
          </div>
        )}
        {g.configured && !g.connected && (
          <div className="flex flex-wrap items-center gap-3">
            {g.status === "error" && <p className="w-full text-destructive">{g.last_error}</p>}
            <Button loading={connect.isPending}
              onClick={() => connect.mutate(undefined, { onSuccess: (r) => { window.location.assign(r.authorization_url); }, onError: fail })}>
              <Mail /> {g.status === "error" ? "Reconnect Gmail" : "Connect Gmail"}
            </Button>
            <span className="text-muted-foreground">You'll be sent to Google to approve read-only access.</span>
          </div>
        )}
        {g.connected && (
          <>
            <p>Connected as <span className="font-medium">{g.email_address}</span>{g.last_synced_at && <span className="text-muted-foreground"> · last sync {timeAgo(g.last_synced_at)}</span>}</p>
            <div className="flex flex-wrap gap-2">
              <Button loading={sync.isPending}
                onClick={() => sync.mutate(undefined, {
                  onSuccess: (r) => (r.status === "success" ? toast.success(`${r.jobs_created} new jobs from ${r.messages_scanned} emails.`)
                    : r.status === "running" ? toast.info("Still syncing in the background. Check back in a few minutes.")
                    : toast.warning(r.error_message ?? "Sync had problems.")),
                  onError: fail,
                })}>
                <RefreshCw /> Sync last 14 days
              </Button>
              <Button variant="outline" onClick={() => setConfirm(true)}><Unplug /> Disconnect</Button>
            </div>
          </>
        )}
        {g.history.length > 0 && (
          <div>
            <p className="mb-1 font-medium">Recent syncs</p>
            <ul className="divide-y text-xs">
              {g.history.map((h) => (
                <li key={h.started_at} className="flex flex-wrap justify-between gap-2 py-1.5">
                  <span>{formatDate(h.started_at, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</span>
                  <span className="text-muted-foreground">{h.messages_scanned} emails · {h.jobs_created} new · {h.duplicates_skipped} known</span>
                  <Badge variant={h.status === "success" ? "success" : h.status === "running" ? "secondary" : "destructive"}>{h.status}</Badge>
                  {h.error_message && <span className="w-full text-destructive">{h.error_message}</span>}
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
      <ConfirmDialog open={confirm} onOpenChange={setConfirm} title="Disconnect Gmail?" confirmLabel="Disconnect"
        description="Stored tokens are deleted and Google is asked to revoke access. Jobs already imported stay."
        onConfirm={() => disconnect.mutateAsync(undefined).catch(fail)} />
    </Card>
  );
}

const ICONS: Record<string, LucideIcon> = {
  gmail: Mail, naukri: Briefcase, linkedin: Briefcase, indeed: Briefcase, foundit: Briefcase,
  company_portal: Building2, manual: Link2, llm: Bot,
};

const STATE: Record<IntegrationState, { label: string; variant: BadgeProps["variant"] }> = {
  connected: { label: "Connected", variant: "success" },
  available: { label: "Available", variant: "success" },
  not_connected: { label: "Not connected", variant: "outline" },
  not_configured: { label: "Not configured", variant: "warning" },
  planned: { label: "Not available yet", variant: "secondary" },
  needs_gmail: { label: "Needs Gmail", variant: "outline" },
  error: { label: "Error", variant: "destructive" },
};

function IntegrationCard({ item }: { item: IntegrationStatus }) {
  const Icon = ICONS[item.key] ?? Globe;
  const state = STATE[item.state];
  return (
    <Card className="flex gap-4 p-4">
      <div className="grid size-10 shrink-0 place-items-center rounded-lg bg-muted text-muted-foreground"><Icon className="size-5" aria-hidden /></div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="font-medium">{item.name}</p>
          <Badge variant={state.variant}>{state.label}</Badge>
        </div>
        <p className="text-xs text-muted-foreground">{item.kind}</p>
        <p className="mt-1.5 text-sm text-foreground/80">{item.detail}</p>
      </div>
    </Card>
  );
}

export function IntegrationsPage() {
  const q = useIntegrations();
  return (
    <>
      <PageHeader title="Integrations" description="The real connection state of every source. Nothing is shown as connected unless it actually is." />
      {q.isPending && <div className="grid gap-3 md:grid-cols-2"><CardSkeleton /><CardSkeleton /><CardSkeleton /><CardSkeleton /></div>}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && (
        <div className="space-y-6">
          <GmailPanel />
          <section className="space-y-3">
            <h2 className="text-sm font-semibold">Job sources</h2>
            <div className="grid gap-3 md:grid-cols-2">{q.data.integrations.map((i) => <IntegrationCard key={i.key} item={i} />)}</div>
          </section>
          <section className="space-y-3">
            <h2 className="text-sm font-semibold">AI</h2>
            <div className="grid gap-3 md:grid-cols-2"><IntegrationCard item={q.data.llm} /></div>
          </section>
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><ShieldCheck className="size-4 text-success" aria-hidden /> How CareerPilot handles your accounts</CardTitle>
              <CardDescription>The rules every integration follows</CardDescription>
            </CardHeader>
            <CardContent>
              <ul className="grid gap-2 text-sm text-foreground/85 md:grid-cols-2">
                <li>• Gmail uses Google OAuth with read-only scope. Your Gmail password is never requested or stored.</li>
                <li>• OAuth tokens are encrypted at rest with a key only your server holds.</li>
                <li>• Job portals are read via their alert emails and public pages. No logins, CAPTCHAs or access controls are bypassed.</li>
                <li>• CareerPilot never submits applications or sends email. You approve and submit everything yourself.</li>
                <li>• AI is optional and off unless you add an API key. It only suggests resume-summary wording after you confirm sending.</li>
              </ul>
            </CardContent>
          </Card>
        </div>
      )}
    </>
  );
}
