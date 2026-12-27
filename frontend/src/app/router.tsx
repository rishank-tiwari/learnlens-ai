import { createBrowserRouter } from "react-router-dom";
import { AppShell } from "@/components/layout";
import { AssessmentsPage } from "@/features/assessments/AssessmentsPage";
import { ClassesPage } from "@/features/classes/ClassesPage";
import { CurriculumCoveragePage } from "@/features/curriculum/CurriculumCoveragePage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { LearningInsightsPage } from "@/features/insights/LearningInsightsPage";
import { NotFoundPage } from "@/features/not-found/NotFoundPage";
import { ProgressTrackingPage } from "@/features/progress/ProgressTrackingPage";
import { StudentProgressPage } from "@/features/progress/StudentProgressPage";
import { ScanAnswersPage } from "@/features/scan/ScanAnswersPage";
import { TeachingPlansPage } from "@/features/teaching-plans/TeachingPlansPage";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <AppShell />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "classes", element: <ClassesPage /> },
      { path: "assessments", element: <AssessmentsPage /> },
      { path: "curriculum-coverage", element: <CurriculumCoveragePage /> },
      { path: "scan-answers", element: <ScanAnswersPage /> },
      { path: "learning-insights", element: <LearningInsightsPage /> },
      { path: "teaching-plans", element: <TeachingPlansPage /> },
      { path: "progress-tracking", element: <ProgressTrackingPage /> },
      { path: "progress-tracking/:studentId", element: <StudentProgressPage /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);