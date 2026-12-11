import { useQuery } from "@tanstack/react-query";
import { Lock, ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router";
import { Field } from "@/components/common";
import { Brand } from "@/components/layout/Sidebar";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/misc";
import { useAuth } from "@/context/AuthContext";
import { ApiError, errorMessage } from "@/services/api";
import { authApi } from "@/services/endpoints";
import { ServerDown } from "./ServerDown";

export function passwordProblems(pw: string): string[] {
  const problems: string[] = [];
  if (pw.length < 10) problems.push("at least 10 characters");
  const classes = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(pw)).length;
  if (classes < 3) problems.push("3 of: lowercase, uppercase, digit, symbol");
  return problems;
}

export function LoginPage() {
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? "/";
  const setup = useQuery({ queryKey: ["auth", "setup"], queryFn: authApi.setupStatus, retry: 1 });

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={from} replace />;
  if (setup.isError) return <ServerDown error={setup.error} onRetry={() => setup.refetch()} />;

  const isSetup = setup.data ? !setup.data.has_users : false;
  const pwProblems = isSetup && password ? passwordProblems(password) : [];

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setFieldErrors({});
    setBusy(true);
    try {
      if (isSetup) await register(fullName.trim(), email.trim(), password);
      else await login(email.trim(), password);
      navigate(from, { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.fieldErrors.length) {
        setFieldErrors(Object.fromEntries(err.fieldErrors.map((f) => [f.field, f.message.replace(/^Value error, /, "")])));
      } else {
        setError(errorMessage(err));
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex justify-center"><Brand /></div>
        <Card className="p-6 sm:p-7">
          {setup.isPending ? (
            <div className="space-y-3"><Skeleton className="h-5 w-1/2" /><Skeleton className="h-9" /><Skeleton className="h-9" /></div>
          ) : (
            <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
              <div>
                <h1 className="text-lg font-semibold">{isSetup ? "Create your owner account" : "Welcome back"}</h1>
                <p className="mt-1 text-sm text-muted-foreground">
                  {isSetup ? "CareerPilot is a personal app. This first account is the only one." : "Sign in to your career dashboard."}
                </p>
              </div>
              {isSetup && (
                <Field label="Full name" htmlFor="name" required error={fieldErrors.full_name}>
                  <Input id="name" autoComplete="name" value={fullName} onChange={(e) => setFullName(e.target.value)} required maxLength={200} />
                </Field>
              )}
              <Field label="Email" htmlFor="email" required error={fieldErrors.email}>
                <Input id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
              </Field>
              <Field label="Password" htmlFor="password" required error={fieldErrors.password}
                hint={isSetup ? (pwProblems.length ? `Needs ${pwProblems.join(" and ")}.` : password ? "Looks good." : "At least 10 characters, mixing letters, digits and symbols.") : undefined}>
                <Input id="password" type="password" autoComplete={isSetup ? "new-password" : "current-password"} value={password}
                  onChange={(e) => setPassword(e.target.value)} required maxLength={256} />
              </Field>
              {error && <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive" role="alert">{error}</p>}
              <Button type="submit" loading={busy} disabled={!email || !password || (isSetup && (!fullName.trim() || pwProblems.length > 0))}>
                {isSetup ? "Create account" : "Sign in"}
              </Button>
            </form>
          )}
        </Card>
        <p className="mt-6 flex items-center justify-center gap-1.5 text-center text-xs text-muted-foreground">
          {isSetup ? <ShieldCheck className="size-3.5" /> : <Lock className="size-3.5" />}
          Passwords are hashed with scrypt. Data stays in your own database.
        </p>
      </div>
    </div>
  );
}
