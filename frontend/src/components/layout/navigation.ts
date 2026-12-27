import {
  ClipboardList,
  LayoutDashboard,
  Lightbulb,
  NotebookPen,
  ScanLine,
  TrendingUp,
  Users,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  id: string;
  label: string;
  to: string;
  icon: LucideIcon;
  shortDescription: string;
}

export const PRIMARY_NAV_ITEMS: NavItem[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    to: "/",
    icon: LayoutDashboard,
    shortDescription: "Overview and getting-started steps",
  },
  {
    id: "classes",
    label: "My Classes",
    to: "/classes",
    icon: Users,
    shortDescription: "Manage classes and student lists",
  },
  {
    id: "assessments",
    label: "Assessments",
    to: "/assessments",
    icon: ClipboardList,
    shortDescription: "Skill-based checks and printable sheets",
  },
  {
    id: "scan-answers",
    label: "Scan Answers",
    to: "/scan-answers",
    icon: ScanLine,
    shortDescription: "Capture completed paper answer sheets",
  },
  {
    id: "learning-insights",
    label: "Learning Insights",
    to: "/learning-insights",
    icon: Lightbulb,
    shortDescription: "Spot skills students find challenging",
  },
  {
    id: "teaching-plans",
    label: "Teaching Plans",
    to: "/teaching-plans",
    icon: NotebookPen,
    shortDescription: "Practical next steps for your lessons",
  },
  {
    id: "progress-tracking",
    label: "Progress Tracking",
    to: "/progress-tracking",
    icon: TrendingUp,
    shortDescription: "Follow student growth over time",
  },
];