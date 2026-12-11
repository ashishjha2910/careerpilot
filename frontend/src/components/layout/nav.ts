import {
  BarChart3,
  BookOpen,
  BookOpenText,
  Briefcase,
  FolderKanban,
  Gauge,
  KanbanSquare,
  LayoutDashboard,
  MessagesSquare,
  Plug,
  Route,
  Settings,
  Target,
  UserRound,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** Build step that delivers this page (see DEVELOPMENT_STATUS.md). Unset = available now. */
  step?: number;
}

export const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
  { label: "", items: [{ to: "/", label: "Overview", icon: LayoutDashboard }] },
  {
    label: "Grow",
    items: [
      { to: "/goals", label: "Career Goals", icon: Target },
      { to: "/roadmaps", label: "Learning Roadmap", icon: Route },
      { to: "/lessons", label: "Study Notes", icon: BookOpenText },
      { to: "/learning-hub", label: "Learning Hub", icon: BookOpen },
      { to: "/skills", label: "Skills Assessment", icon: Gauge },
      { to: "/projects", label: "Projects & Certs", icon: FolderKanban },
      { to: "/interview", label: "Interview Prep", icon: MessagesSquare },
    ],
  },
  {
    label: "Job search",
    items: [
      { to: "/jobs", label: "JobPilot AI", icon: Briefcase },
      { to: "/tracker", label: "Application Tracker", icon: KanbanSquare },
    ],
  },
  { label: "Insights", items: [{ to: "/analytics", label: "Analytics", icon: BarChart3 }] },
  {
    label: "Account",
    items: [
      { to: "/profile", label: "My profile", icon: UserRound },
      { to: "/integrations", label: "Integrations", icon: Plug },
      { to: "/settings", label: "Settings", icon: Settings },
    ],
  },
];
