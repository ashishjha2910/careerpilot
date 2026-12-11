import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { Field } from "@/components/common";
import { TagInput } from "@/components/common/TagInput";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/misc";
import { useUpdateProfile } from "@/hooks/queries";
import { humanize, toNumber } from "@/lib/format";
import { ApiError, errorMessage } from "@/services/api";
import type { EmploymentType, Profile, ProfileUpdate, WorkMode } from "@/services/types";

const EMPLOYMENT: EmploymentType[] = ["full_time", "internship", "contract", "part_time", "freelance"];
const WORK_MODES: WorkMode[] = ["onsite", "hybrid", "remote"];
const CURRENCIES = ["INR", "USD", "EUR", "GBP", "SGD", "AED"];

export function profileToForm(p: Profile): ProfileUpdate {
  return {
    full_name: p.full_name,
    email: p.email,
    phone: p.phone,
    location: p.location,
    headline: p.headline,
    summary: p.summary,
    preferred_job_titles: p.preferred_job_titles,
    preferred_locations: p.preferred_locations,
    preferred_industries: p.preferred_industries ?? [],
    expected_salary_min: toNumber(p.expected_salary_min),
    expected_salary_max: toNumber(p.expected_salary_max),
    salary_currency: p.salary_currency,
    employment_preferences: p.employment_preferences,
  };
}

function toggle<T>(list: T[], v: T): T[] {
  return list.includes(v) ? list.filter((x) => x !== v) : [...list, v];
}

export function BasicsForm({ profile }: { profile: Profile }) {
  const [form, setForm] = useState<ProfileUpdate>(() => profileToForm(profile));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const update = useUpdateProfile();
  const dirty = JSON.stringify(form) !== JSON.stringify(profileToForm(profile));

  const set = <K extends keyof ProfileUpdate>(key: K, value: ProfileUpdate[K]) => setForm((f) => ({ ...f, [key]: value }));
  const setPref = <K extends keyof ProfileUpdate["employment_preferences"]>(key: K, value: ProfileUpdate["employment_preferences"][K]) =>
    setForm((f) => ({ ...f, employment_preferences: { ...f.employment_preferences, [key]: value } }));
  const text = (key: "email" | "phone" | "location" | "headline" | "summary") => ({
    value: form[key] ?? "",
    onChange: (e: { target: { value: string } }) => set(key, e.target.value === "" ? null : e.target.value),
    "aria-invalid": !!errors[key],
  });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErrors({});
    if (!form.full_name.trim()) return setErrors({ full_name: "Name is required." });
    try {
      const saved = await update.mutateAsync(form);
      setForm(profileToForm(saved));
      toast.success("Profile saved");
    } catch (err) {
      if (err instanceof ApiError && err.fieldErrors.length) {
        setErrors(Object.fromEntries(err.fieldErrors.map((f) => [f.field || "_", f.message.replace(/^Value error, /, "")])));
        toast.error("Some fields need attention");
      } else {
        toast.error(errorMessage(err));
      }
    }
  };

  const prefs = form.employment_preferences;

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <Card>
        <CardHeader><CardTitle>Personal details</CardTitle><CardDescription>Shown at the top of every generated resume.</CardDescription></CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <Field label="Full name" htmlFor="full_name" required error={errors.full_name}>
            <Input id="full_name" value={form.full_name} onChange={(e) => set("full_name", e.target.value)} maxLength={200} aria-invalid={!!errors.full_name} />
          </Field>
          <Field label="Email" htmlFor="email" error={errors.email}><Input id="email" type="email" {...text("email")} /></Field>
          <Field label="Phone" htmlFor="phone" error={errors.phone}><Input id="phone" type="tel" {...text("phone")} maxLength={40} /></Field>
          <Field label="Location" htmlFor="location" error={errors.location}><Input id="location" {...text("location")} placeholder="City, Country" /></Field>
          <Field label="Professional headline" htmlFor="headline" error={errors.headline} className="sm:col-span-2" hint="One line, e.g. “Cloud & network security engineer · CDN/WAF · Python automation”">
            <Input id="headline" {...text("headline")} maxLength={300} />
          </Field>
          <Field label="Professional summary" htmlFor="summary" error={errors.summary} className="sm:col-span-2" hint="3–5 sentences. The AI adapts emphasis per job but never adds claims that aren't here.">
            <Textarea id="summary" {...text("summary")} className="min-h-32" />
          </Field>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Job preferences</CardTitle><CardDescription>Used for location compatibility and filtering, never shared.</CardDescription></CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <Field label="Preferred job titles" htmlFor="titles" className="sm:col-span-2" hint="Press Enter after each title.">
            <TagInput id="titles" value={form.preferred_job_titles} onChange={(v) => set("preferred_job_titles", v)} placeholder="DevOps Engineer, Cloud Engineer…" />
          </Field>
          <Field label="Preferred locations" htmlFor="locations" className="sm:col-span-2">
            <TagInput id="locations" value={form.preferred_locations} onChange={(v) => set("preferred_locations", v)} placeholder="Noida, Bengaluru, Remote…" />
          </Field>
          <Field label="Preferred industries" htmlFor="industries" className="sm:col-span-2">
            <TagInput id="industries" value={form.preferred_industries} onChange={(v) => set("preferred_industries", v)} placeholder="Media & internet, Fintech, Cloud services…" />
          </Field>
          <div className="grid grid-cols-[1fr_1fr_6rem] gap-2 sm:col-span-2">
            <Field label="Expected salary (min)" htmlFor="smin" error={errors.expected_salary_min}>
              <Input id="smin" type="number" min={0} step={10000} value={form.expected_salary_min ?? ""} onChange={(e) => set("expected_salary_min", e.target.value === "" ? null : Number(e.target.value))} />
            </Field>
            <Field label="(max)" htmlFor="smax" error={errors.expected_salary_max}>
              <Input id="smax" type="number" min={0} step={10000} value={form.expected_salary_max ?? ""} onChange={(e) => set("expected_salary_max", e.target.value === "" ? null : Number(e.target.value))} />
            </Field>
            <Field label="Currency" htmlFor="currency">
              <NativeSelect id="currency" value={form.salary_currency} onChange={(e) => set("salary_currency", e.target.value)}>
                {CURRENCIES.map((c) => <option key={c}>{c}</option>)}
              </NativeSelect>
            </Field>
          </div>
          <fieldset>
            <legend className="mb-2 text-[0.8rem] font-medium">Employment types</legend>
            <div className="flex flex-wrap gap-2">
              {EMPLOYMENT.map((t) => (
                <label key={t} className={`cursor-pointer rounded-md border px-2.5 py-1 text-xs transition-colors ${prefs.employment_types.includes(t) ? "border-primary bg-accent text-accent-foreground" : "hover:bg-muted"}`}>
                  <input type="checkbox" className="sr-only" checked={prefs.employment_types.includes(t)} onChange={() => setPref("employment_types", toggle(prefs.employment_types, t))} />
                  {humanize(t)}
                </label>
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend className="mb-2 text-[0.8rem] font-medium">Work modes</legend>
            <div className="flex flex-wrap gap-2">
              {WORK_MODES.map((m) => (
                <label key={m} className={`cursor-pointer rounded-md border px-2.5 py-1 text-xs transition-colors ${prefs.work_modes.includes(m) ? "border-primary bg-accent text-accent-foreground" : "hover:bg-muted"}`}>
                  <input type="checkbox" className="sr-only" checked={prefs.work_modes.includes(m)} onChange={() => setPref("work_modes", toggle(prefs.work_modes, m))} />
                  {humanize(m)}
                </label>
              ))}
            </div>
          </fieldset>
          <Field label="Notice period (days)" htmlFor="notice">
            <Input id="notice" type="number" min={0} max={365} value={prefs.notice_period_days ?? ""} onChange={(e) => setPref("notice_period_days", e.target.value === "" ? null : Number(e.target.value))} />
          </Field>
          <div className="flex flex-col justify-end gap-3">
            <label className="flex items-center justify-between gap-3 text-sm">Willing to relocate
              <Switch checked={prefs.willing_to_relocate === true} onCheckedChange={(c) => setPref("willing_to_relocate", c)} />
            </label>
            <label className="flex items-center justify-between gap-3 text-sm">Actively looking
              <Switch checked={prefs.open_to_work} onCheckedChange={(c) => setPref("open_to_work", c)} />
            </label>
          </div>
          {errors._ && <p className="text-sm text-destructive sm:col-span-2">{errors._}</p>}
        </CardContent>
        <CardFooter className="justify-end gap-2">
          {dirty && <span className="mr-auto text-xs text-muted-foreground">Unsaved changes</span>}
          <Button type="button" variant="outline" disabled={!dirty || update.isPending} onClick={() => { setForm(profileToForm(profile)); setErrors({}); }}>Discard</Button>
          <Button type="submit" loading={update.isPending} disabled={!dirty}>Save profile</Button>
        </CardFooter>
      </Card>
    </form>
  );
}
