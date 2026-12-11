import { ServerCrash } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { errorMessage } from "@/services/api";

export function ServerDown({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <Card className="w-full max-w-md p-7 text-center" role="alert">
        <ServerCrash className="mx-auto size-8 text-destructive" aria-hidden />
        <h1 className="mt-3 text-lg font-semibold">Can't reach the CareerPilot server</h1>
        <p className="mt-1 text-sm text-muted-foreground">{errorMessage(error)}</p>
        <div className="mt-4 rounded-md bg-muted px-3 py-2 text-left font-mono text-xs leading-relaxed text-muted-foreground">
          docker compose up<br />
          # or: cd backend &amp;&amp; uvicorn app.main:app --reload
        </div>
        <Button className="mt-5" onClick={() => (onRetry ? onRetry() : window.location.reload())}>Try again</Button>
      </Card>
    </div>
  );
}
