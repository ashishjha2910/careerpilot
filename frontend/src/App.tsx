import { SearchX } from "lucide-react";
import { Link, Route, Routes } from "react-router";
import { EmptyState } from "@/components/common";
import { Button } from "@/components/ui/button";
import { AppLayout } from "@/layouts/AppLayout";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { GoalsPage } from "@/pages/goals/GoalsPage";
import { LearningHubPage } from "@/pages/hub/LearningHubPage";
import { LessonPage } from "@/pages/lessons/LessonPage";
import { LessonsPage } from "@/pages/lessons/LessonsPage";
import { IntegrationsPage } from "@/pages/IntegrationsPage";
import { LoginPage } from "@/pages/LoginPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { HistoryPage, WeakTopicsPage } from "@/pages/interview/Insights";
import { InterviewDashboard, InterviewLayout } from "@/pages/interview/InterviewHome";
import { PracticeSetupPage } from "@/pages/interview/PracticeSetup";
import { ApprovalsPage } from "@/pages/jobs/ApprovalsPage";
import { JobDetailPage } from "@/pages/jobs/JobDetailPage";
import { JobsPage } from "@/pages/jobs/JobsPage";
import { ResumeStudioPage } from "@/pages/jobs/ResumeStudioPage";
import { TrackerPage } from "@/pages/jobs/TrackerPage";
import { QuestionBankPage, QuestionDetailPage } from "@/pages/interview/QuestionBank";
import { SessionPage } from "@/pages/interview/SessionRunner";
import { PortfolioPage } from "@/pages/portfolio/PortfolioPage";
import { ProfilePage } from "@/pages/profile/ProfilePage";
import { RoadmapDetailPage } from "@/pages/roadmaps/RoadmapDetailPage";
import { RoadmapsPage } from "@/pages/roadmaps/RoadmapsPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { SkillsAssessmentPage } from "@/pages/skills/SkillsAssessmentPage";

function NotFound() {
  return <EmptyState icon={SearchX} title="Page not found" description="That page doesn't exist." action={<Button asChild variant="outline"><Link to="/">Back to overview</Link></Button>} />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<AppLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="goals" element={<GoalsPage />} />
        <Route path="roadmaps" element={<RoadmapsPage />} />
        <Route path="roadmaps/:id" element={<RoadmapDetailPage />} />
        <Route path="learning-hub" element={<LearningHubPage />} />
        <Route path="lessons" element={<LessonsPage />} />
        <Route path="lessons/:slug" element={<LessonPage />} />
        <Route path="skills" element={<SkillsAssessmentPage />} />
        <Route path="projects" element={<PortfolioPage />} />
        <Route path="interview" element={<InterviewLayout />}>
          <Route index element={<InterviewDashboard />} />
          <Route path="questions" element={<QuestionBankPage />} />
          <Route path="questions/:id" element={<QuestionDetailPage />} />
          <Route path="practice" element={<PracticeSetupPage />} />
          <Route path="sessions/:id" element={<SessionPage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="insights" element={<WeakTopicsPage />} />
        </Route>
        <Route path="jobs" element={<JobsPage />} />
        <Route path="jobs/:id" element={<JobDetailPage />} />
        <Route path="approvals" element={<ApprovalsPage />} />
        <Route path="resume-studio" element={<ResumeStudioPage />} />
        <Route path="tracker" element={<TrackerPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="integrations" element={<IntegrationsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
