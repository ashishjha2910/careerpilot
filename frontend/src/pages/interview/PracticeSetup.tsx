import { Layers, ListChecks, Mic, Play, Timer } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { Field } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { useInterviewTopics, useSessionMutation } from "@/hooks/interview";
import { DEFAULT_COUNTS, DIFFICULTIES, DIFFICULTY_LABEL, KIND_LABEL, MOCK_LABEL, MOCK_TYPES, setupToRequest, validateSetup, type SetupState } from "@/lib/interview";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/services/api";
import { interviewApi } from "@/services/interviewApi";
import type { Difficulty, MockType, SessionKind } from "@/services/interviewTypes";

const KINDS: { kind: SessionKind; icon: typeof Layers; hint: string }[] = [
  { kind: "flashcards", icon: Layers, hint: "Reveal and self-mark" },
  { kind: "quiz", icon: ListChecks, hint: "Multiple choice, untimed" },
  { kind: "assessment", icon: Timer, hint: "Multiple choice, timed" },
  { kind: "mock_interview", icon: Mic, hint: "Written answers, one at a time" },
];

const asKind = (v: string | null): SessionKind => (KINDS.some((k) => k.kind === v) ? (v as SessionKind) : "quiz");

export function PracticeSetupPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const topics = useInterviewTopics();
  const initialKind = asKind(params.get("kind"));
  const [s, setS] = useState<SetupState>({
    kind: initialKind, mockType: (params.get("mock") as MockType | null) ?? "", category: params.get("category") ?? "", topic: params.get("topic") ?? "",
    difficulty: "", count: DEFAULT_COUNTS[initialKind], minutes: 15, pool: "all",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const start = useSessionMutation(interviewApi.createSession);

  const set = <K extends keyof SetupState>(k: K, v: SetupState[K]) => setS((p) => ({ ...p, [k]: v }));
  const chooseKind = (kind: SessionKind) => setS((p) => ({ ...p, kind, count: DEFAULT_COUNTS[kind] }));
  const mc = s.kind === "quiz" || s.kind === "assessment";
  const cats = topics.data?.categories ?? [];
  const topicOptions = (s.category ? cats.filter((c) => c.category === s.category) : cats).flatMap((c) => c.topics);
  const available = s.topic
    ? topicOptions.find((t) => t.topic === s.topic)
    : s.category ? cats.find((c) => c.category === s.category) : topics.data && { questions: topics.data.total_questions, multiple_choice: topics.data.total_multiple_choice };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (start.isPending) return;
    setFormError(null);
    const errs = validateSetup(s);
    setErrors(errs);
    if (Object.keys(errs).length) return;
    start.mutate(setupToRequest(s), {
      onSuccess: (session) => navigate(`/interview/sessions/${session.id}`),
      onError: (err) => setFormError(errorMessage(err)),
    });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate aria-label="Practice setup">
      <fieldset>
        <legend className="mb-2 text-sm font-medium">Practice mode</legend>
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4" role="radiogroup" aria-label="Practice mode">
          {KINDS.map(({ kind, icon: Icon, hint }) => (
            <label key={kind} className={cn("flex cursor-pointer items-center gap-3 rounded-lg border p-3 text-sm transition-colors focus-within:ring-2 focus-within:ring-ring",
              s.kind === kind ? "border-primary bg-accent/60" : "hover:bg-muted")}>
              <input type="radio" name="kind" value={kind} checked={s.kind === kind} onChange={() => chooseKind(kind)} className="sr-only" />
              <Icon className="size-4 text-primary" aria-hidden />
              <span><span className="block font-medium">{KIND_LABEL[kind]}</span><span className="text-xs text-muted-foreground">{hint}</span></span>
            </label>
          ))}
        </div>
      </fieldset>

      <Card className="grid gap-4 p-4 sm:grid-cols-2 lg:grid-cols-3">
        {s.kind === "mock_interview" && (
          <Field label="Interview type" htmlFor="ps-mock" required error={errors.mockType}>
            <NativeSelect id="ps-mock" value={s.mockType} onChange={(e) => set("mockType", e.target.value as MockType | "")} aria-invalid={Boolean(errors.mockType)}>
              <option value="">Choose…</option>
              {MOCK_TYPES.map((m) => <option key={m} value={m}>{MOCK_LABEL[m]}</option>)}
            </NativeSelect>
          </Field>
        )}
        <Field label="Category" htmlFor="ps-category" hint={s.kind === "mock_interview" ? "Optional: narrows the interview type" : undefined}>
          <NativeSelect id="ps-category" value={s.category} onChange={(e) => setS((p) => ({ ...p, category: e.target.value, topic: "" }))}>
            <option value="">All categories</option>
            {cats.map((c) => <option key={c.category} value={c.category}>{c.category}</option>)}
          </NativeSelect>
        </Field>
        <Field label="Topic" htmlFor="ps-topic">
          <NativeSelect id="ps-topic" value={s.topic} onChange={(e) => set("topic", e.target.value)}>
            <option value="">All topics</option>
            {topicOptions.map((t) => <option key={t.topic} value={t.topic} disabled={mc && t.multiple_choice === 0}>
              {t.topic}{mc ? ` (${t.multiple_choice} quiz)` : ` (${t.questions})`}</option>)}
          </NativeSelect>
        </Field>
        <Field label="Difficulty" htmlFor="ps-difficulty">
          <NativeSelect id="ps-difficulty" value={s.difficulty} onChange={(e) => set("difficulty", e.target.value as Difficulty | "")}>
            <option value="">Mixed</option>
            {DIFFICULTIES.map((d) => <option key={d} value={d}>{DIFFICULTY_LABEL[d]}</option>)}
          </NativeSelect>
        </Field>
        <Field label="Number of questions" htmlFor="ps-count" error={errors.count}
          hint={available ? `${mc ? available.multiple_choice : available.questions} available before difficulty and pool filters` : undefined}>
          <Input id="ps-count" type="number" min={1} max={50} value={s.count} onChange={(e) => set("count", Number(e.target.value))} aria-invalid={Boolean(errors.count)} />
        </Field>
        {s.kind === "assessment" && (
          <Field label="Time limit (minutes)" htmlFor="ps-minutes" required error={errors.minutes} hint="Enforced by the server; it keeps running if you close the tab.">
            <Input id="ps-minutes" type="number" min={1} max={180} value={s.minutes} onChange={(e) => set("minutes", Number(e.target.value))} aria-invalid={Boolean(errors.minutes)} />
          </Field>
        )}
        <Field label="Question pool" htmlFor="ps-pool">
          <NativeSelect id="ps-pool" value={s.pool} onChange={(e) => set("pool", e.target.value as SetupState["pool"])}>
            <option value="all">All matching questions</option>
            <option value="unattempted">Not practised yet</option>
            <option value="needs_practice">Marked or answered wrong last time</option>
            <option value="bookmarked">Bookmarked</option>
          </NativeSelect>
        </Field>
      </Card>

      <p className="text-xs text-muted-foreground">Questions are picked at random{mc ? " and the options are shuffled for every attempt" : ""}. Correct answers are only shown {mc ? "after you submit" : "when you reveal each one"}.</p>
      {formError && <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">{formError}</p>}
      <Button type="submit" loading={start.isPending}><Play /> Start {KIND_LABEL[s.kind].toLowerCase()}</Button>
    </form>
  );
}
