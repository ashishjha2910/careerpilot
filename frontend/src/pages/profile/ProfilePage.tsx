import { FileUp } from "lucide-react";
import { useSearchParams } from "react-router";
import { CardSkeleton, ErrorState, InfoTip, PageHeader } from "@/components/common";
import { Card } from "@/components/ui/card";
import { Progress, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/misc";
import { useProfile } from "@/hooks/queries";
import { timeAgo } from "@/lib/format";
import { BasicsForm } from "./BasicsForm";
import { achievementsConfig, certificationsConfig, educationConfig, experienceConfig, projectsConfig, SectionEditor } from "./sections";
import { SkillsPanel } from "./SkillsPanel";

const TABS = ["basics", "experience", "education", "projects", "skills", "certifications", "achievements"] as const;
type Tab = (typeof TABS)[number];

export function ProfilePage() {
  const profile = useProfile();
  const [params, setParams] = useSearchParams();
  const tab: Tab = (TABS as readonly string[]).includes(params.get("tab") ?? "") ? (params.get("tab") as Tab) : "basics";

  return (
    <>
      <PageHeader title="My professional profile"
        description="Your master profile is the single source of truth for matching and resume generation. Nothing is ever added that isn't here." />
      {profile.isPending && <div className="space-y-4"><CardSkeleton rows={2} /><CardSkeleton rows={6} /></div>}
      {profile.isError && <ErrorState error={profile.error} onRetry={() => profile.refetch()} />}
      {profile.data && (
        <>
          <div className="mb-5 grid gap-3 md:grid-cols-[1fr_auto]">
            <Card className="flex flex-col justify-center gap-2 p-4">
              <div className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-1.5 font-medium">Profile completeness
                  <InfoTip>Counts contact details, summary, preferences, education, experience, projects and at least 5 skills.</InfoTip>
                </span>
                <span className="tabular-nums text-muted-foreground">{profile.data.completeness}%</span>
              </div>
              <Progress value={profile.data.completeness} label="Profile completeness" />
              <p className="text-xs text-muted-foreground">Last updated {timeAgo(profile.data.updated_at)}</p>
            </Card>
            <Card className="flex items-center gap-3 p-4 md:max-w-xs">
              <FileUp className="size-5 shrink-0 text-muted-foreground" aria-hidden />
              <p className="text-xs leading-snug text-muted-foreground">
                <span className="block font-medium text-foreground">Import from resume</span>
                PDF/DOCX import with a review step arrives with the AI phase. For now, enter details below.
              </p>
            </Card>
          </div>

          <Tabs value={tab} onValueChange={(v) => setParams(v === "basics" ? {} : { tab: v }, { replace: true })}>
            <TabsList>
              <TabsTrigger value="basics">Basics</TabsTrigger>
              <TabsTrigger value="experience">Experience <Count n={profile.data.experience.length} /></TabsTrigger>
              <TabsTrigger value="education">Education <Count n={profile.data.education.length} /></TabsTrigger>
              <TabsTrigger value="projects">Projects <Count n={profile.data.projects.length} /></TabsTrigger>
              <TabsTrigger value="skills">Skills <Count n={profile.data.skills.length} /></TabsTrigger>
              <TabsTrigger value="certifications">Certifications <Count n={profile.data.certifications.length} /></TabsTrigger>
              <TabsTrigger value="achievements">Achievements <Count n={profile.data.achievements.length} /></TabsTrigger>
            </TabsList>
            <TabsContent value="basics"><BasicsForm key={profile.data.updated_at} profile={profile.data} /></TabsContent>
            <TabsContent value="experience"><SectionEditor config={experienceConfig} items={profile.data.experience} /></TabsContent>
            <TabsContent value="education"><SectionEditor config={educationConfig} items={profile.data.education} /></TabsContent>
            <TabsContent value="projects"><SectionEditor config={projectsConfig} items={profile.data.projects} /></TabsContent>
            <TabsContent value="skills"><SkillsPanel skills={profile.data.skills} /></TabsContent>
            <TabsContent value="certifications"><SectionEditor config={certificationsConfig} items={profile.data.certifications} /></TabsContent>
            <TabsContent value="achievements"><SectionEditor config={achievementsConfig} items={profile.data.achievements} /></TabsContent>
          </Tabs>
        </>
      )}
    </>
  );
}

function Count({ n }: { n: number }) {
  return n ? <span className="rounded bg-muted px-1 text-[0.68rem] tabular-nums text-muted-foreground">{n}</span> : null;
}
