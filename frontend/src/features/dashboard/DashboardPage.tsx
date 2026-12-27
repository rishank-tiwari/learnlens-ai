import {
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  FileText,
  Lightbulb,
  Plus,
  Printer,
  ScanLine,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  DataTable,
  EmptyState,
  ErrorState,
  LoadingState,
  ProgressIndicator,
  StatusBadge,
  buttonClasses,
  type DataTableColumn,
} from "@/components/ui";
import { useWorkspace } from "@/context/WorkspaceContext";
import { AssessmentStatusBadge } from "@/features/assessments/AssessmentStatusBadge";
import type { AssessmentDraft } from "@/types";

const QUICK_ACTIONS = [
  {
    title: "My Classes",
    description: "Create classes and manage student lists.",
    to: "/classes",
    icon: Users,
    tileClass: "bg-sage text-sage-ink border-sage-border",
    hoverClass: "hover:border-sage-border hover:bg-sage-subtle/70",
  },
  {
    title: "Assessments",
    description: "Plan skill-based checks and printable sheets.",
    to: "/assessments",
    icon: ClipboardList,
    tileClass: "bg-lavender-soft text-lavender-ink border-lavender-border",
    hoverClass: "hover:border-lavender-border hover:bg-lavender-soft/45",
  },
  {
    title: "Scan Answers",
    description: "Upload completed paper answer sheets.",
    to: "/scan-answers",
    icon: ScanLine,
    tileClass: "bg-butter-soft text-butter-ink border-butter-border",
    hoverClass: "hover:border-butter-border hover:bg-butter-soft/45",
  },
  {
    title: "Learning Insights",
    description: "See which skills need extra practice.",
    to: "/learning-insights",
    icon: Lightbulb,
    tileClass: "bg-brand-soft text-brand border-brand-soft-border",
    hoverClass: "hover:border-brand-soft-border hover:bg-brand-soft/45",
  },
];

export function DashboardPage() {
  const { classes, students, assessments, scanQueue, isLoading, isError, errorMessage, retryLoad } = useWorkspace();

  const hasClasses = classes.length > 0;
  const hasStudents = students.length > 0;
  const hasAssessments = assessments.length > 0;
  const hasConfirmedScans = scanQueue.some((item) => item.status === "confirmed");
  const totalGeneratedQuestions = assessments.reduce((sum, a) => sum + (a.generatedQuestionCount ?? 0), 0);
  const totalIssuedWorksheets = assessments.reduce((sum, a) => sum + (a.issuedWorksheetCount ?? 0), 0);

  const steps = [
    {
      step: 1,
      title: "Create your first class",
      description: "Add the grade, subject, and section for a class you teach.",
      to: "/classes",
      linkLabel: hasClasses ? "Manage classes" : "Create a class",
      done: hasClasses,
      accent: "bg-sage text-sage-ink border-sage-border",
    },
    {
      step: 2,
      title: "Add your students",
      description:
        "Enter students one by one or upload a simple spreadsheet. Students never need a login.",
      to: "/classes",
      linkLabel: hasStudents ? "View student lists" : "Add students",
      done: hasStudents,
      accent: "bg-butter-soft text-butter-ink border-butter-border",
    },
    {
      step: 3,
      title: "Plan a printable assessment",
      description:
        "Choose skills, difficulty, and question count for a paper worksheet.",
      to: "/assessments",
      linkLabel: hasAssessments ? "View assessments" : "Start assessment builder",
      done: hasAssessments,
      accent: "bg-lavender-soft text-lavender-ink border-lavender-border",
    },
    {
      step: 4,
      title: "Scan completed answer sheets",
      description:
        "Upload photos or scans of finished sheets to prepare results and insights.",
      to: "/scan-answers",
      linkLabel: "Open Scan Answers",
      done: hasConfirmedScans,
      accent: "bg-brand-soft text-brand border-brand-soft-border",
    },
  ];

  const completedStepsCount = steps.filter((s) => s.done).length;

  const recentColumns: Array<DataTableColumn<AssessmentDraft>> = [
    {
      key: "title",
      header: "Assessment",
      render: (row) => (
        <div>
          <p className="font-semibold text-ink">{row.title}</p>
          <p className="text-xs text-ink-muted">{row.subject}</p>
        </div>
      ),
    },
    {
      key: "class",
      header: "Class",
      render: (row) => <span className="text-ink-secondary">{row.className}</span>,
    },
    {
      key: "questions",
      header: "Questions",
      align: "center",
      render: (row) => (
        <span className="tabular-nums font-medium text-ink">
          {row.questionCount}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => <AssessmentStatusBadge status={row.status} />,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Friendly pastel sage grid welcome hero */}
      <section className="bg-grid-sage rounded-3xl border border-sage-border px-6 py-7 sm:px-8 sm:py-8">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-sage-border bg-white/85 px-3 py-1 text-xs font-medium text-sage-ink">
              <FileText className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
              Printed paper worksheets • Teacher workspace
            </span>
            <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-[2rem]">
              Welcome to LearnLens AI
            </h1>
            <p className="text-sm leading-relaxed text-ink-secondary sm:text-[0.95rem]">
              A calm, simple place to organize classes, plan skill-based paper checks, scan finished worksheets, and spot what your students need next.
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-3">
            <Link
              to={hasClasses ? "/assessments" : "/classes"}
              className={buttonClasses({
                variant: "primary",
                size: "lg",
                className: "rounded-full px-6",
              })}
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>
                {hasClasses ? "Create Assessment" : "Create Your First Class"}
              </span>
            </Link>
            {!hasClasses && (
              <Link
                to="/assessments"
                className={buttonClasses({
                  variant: "outline",
                  size: "lg",
                  className: "rounded-full bg-white/85 border-sage-border",
                })}
              >
                <span>Preview builder</span>
              </Link>
            )}
          </div>
        </div>
      </section>

      {isLoading && (
        <LoadingState label="Loading your classroom workspace..." className="py-8" />
      )}

      {isError && (
        <ErrorState
          title="We couldn't load your latest records"
          description={
            errorMessage ??
            "Please make sure LearnLens is running and try again."
          }
          onRetry={() => {
            void retryLoad();
          }}
        />
      )}

      {/* Balanced pastel-accented overview cards — honest zeros for new accounts */}
      <section
        aria-label="Classroom overview"
        className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
      >
        <Card className="border-sage-border/80">
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="text-sm font-medium text-ink-secondary">
                Classes
              </CardTitle>
              <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-sage-border bg-sage text-sage-ink">
                <Users className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-2">
            <p className="text-3xl font-bold tabular-nums text-ink">
              {classes.length}
            </p>
            <p className="text-xs leading-relaxed text-ink-muted">
              {classes.length === 0
                ? "No classes added yet. Start by creating your first class."
                : `${classes.length} ${classes.length === 1 ? "class" : "classes"} ready in your workspace.`}
            </p>
            <Link
              to="/classes"
              className="inline-flex items-center gap-1 pt-1 text-xs font-semibold text-brand hover:text-brand-dark"
            >
              <span>{hasClasses ? "Manage classes" : "Create your first class"}</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </CardContent>
        </Card>

        <Card className="border-butter-border/90">
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="text-sm font-medium text-ink-secondary">
                Students
              </CardTitle>
              <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-butter-border bg-butter text-butter-ink">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-2">
            <p className="text-3xl font-bold tabular-nums text-ink">
              {students.length}
            </p>
            <p className="text-xs leading-relaxed text-ink-muted">
              {students.length === 0
                ? "No students listed yet. Students complete printed paper worksheets."
                : `${students.length} ${students.length === 1 ? "student" : "students"} across your classes.`}
            </p>
            <Link
              to="/progress-tracking"
              className="inline-flex items-center gap-1 pt-1 text-xs font-semibold text-brand hover:text-brand-dark"
            >
              <span>Open Progress Tracking</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </CardContent>
        </Card>

        <Card className="border-lavender-border/90 sm:col-span-2 lg:col-span-1">
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="text-sm font-medium text-ink-secondary">
                Assessments
              </CardTitle>
              <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-lavender-border bg-lavender text-lavender-ink">
                <Printer className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-2">
            <p className="text-3xl font-bold tabular-nums text-ink">
              {assessments.length}
            </p>
            <p className="text-xs leading-relaxed text-ink-muted">
              {assessments.length === 0
                ? "No assessments planned yet. Build your first skill-based check."
                : `${assessments.length} ${assessments.length === 1 ? "assessment" : "assessments"} • ${totalGeneratedQuestions} questions • ${totalIssuedWorksheets} QR sheets issued.`}
            </p>
            <Link
              to="/assessments"
              className="inline-flex items-center gap-1 pt-1 text-xs font-semibold text-brand hover:text-brand-dark"
            >
              <span>Open Assessments</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </CardContent>
        </Card>
      </section>

      {/* Guided Getting Started Panel */}
      <Card className="rounded-3xl overflow-hidden">
        <CardHeader className="space-y-4 bg-surface-subtle/60 border-b border-line pb-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <CardTitle className="text-lg">Getting started guide</CardTitle>
              <CardDescription>
                Four easy steps to move from printed worksheets to clear classroom next steps.
              </CardDescription>
            </div>
            <StatusBadge
              label={
                completedStepsCount === 0
                  ? "Ready to begin"
                  : completedStepsCount === steps.length
                    ? "Setup complete"
                    : "In progress"
              }
              tone={completedStepsCount === steps.length ? "sage" : "brand"}
            />
          </div>

          <ProgressIndicator
            label="Initial setup progress"
            current={completedStepsCount}
            total={steps.length}
            helperText={
              completedStepsCount === 0
                ? "Begin with step 1 by creating your first class."
                : completedStepsCount === steps.length
                  ? "Your workspace is ready."
                  : `Complete the remaining ${steps.length - completedStepsCount} ${steps.length - completedStepsCount === 1 ? "step" : "steps"} whenever you are ready.`
            }
          />
        </CardHeader>

        <CardContent className="pt-5">
          <ol className="grid gap-3.5 md:grid-cols-2">
            {steps.map((item) => (
              <li
                key={item.step}
                className="flex flex-col justify-between gap-3 rounded-2xl border border-line bg-canvas/65 p-4.5 transition-colors hover:bg-surface"
              >
                <div className="flex items-start gap-3">
                  <span
                    className={
                      item.done
                        ? "flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-sage-border bg-sage text-sage-ink"
                        : `flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border text-xs font-bold tabular-nums ${item.accent}`
                    }
                    aria-hidden="true"
                  >
                    {item.done ? <CheckCircle2 className="h-4 w-4" /> : item.step}
                  </span>
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-ink">{item.title}</h3>
                      <StatusBadge
                        label={item.done ? "Done" : "Not started"}
                        tone={item.done ? "sage" : "neutral"}
                      />
                    </div>
                    <p className="text-xs leading-relaxed text-ink-secondary">
                      {item.description}
                    </p>
                  </div>
                </div>
                <div className="pl-11">
                  <Link
                    to={item.to}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-brand hover:text-brand-dark"
                  >
                    <span>{item.linkLabel}</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </div>
              </li>
            ))}
          </ol>
        </CardContent>
      </Card>

      {/* Quick Actions */}
      <section aria-label="Quick actions" className="space-y-3">
        <div className="flex items-baseline justify-between gap-2">
          <h2 className="text-base font-semibold text-ink">Quick actions</h2>
          <p className="text-xs text-ink-muted">Jump directly to common tasks</p>
        </div>
        <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          {QUICK_ACTIONS.map((action) => {
            const Icon = action.icon;
            return (
              <Link
                key={action.to}
                to={action.to}
                className={`group flex flex-col gap-3 rounded-2xl border border-line bg-surface p-4.5 shadow-card transition-all duration-150 ${action.hoverClass}`}
              >
                <div className="flex items-center justify-between">
                  <div
                    className={`flex h-10 w-10 items-center justify-center rounded-xl border ${action.tileClass}`}
                  >
                    <Icon className="h-4.5 w-4.5" aria-hidden="true" />
                  </div>
                  <ArrowRight
                    className="h-4 w-4 text-ink-muted transition-transform group-hover:translate-x-0.5 group-hover:text-ink"
                    aria-hidden="true"
                  />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-ink">{action.title}</h3>
                  <p className="mt-0.5 text-xs leading-relaxed text-ink-muted">
                    {action.description}
                  </p>
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Recent Assessments */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Recent assessments</CardTitle>
              <CardDescription>
                Your newest assessment drafts and completed checks appear here.
              </CardDescription>
            </div>
            <Link
              to="/assessments"
              className={buttonClasses({ variant: "outline", size: "sm" })}
            >
              {hasAssessments ? "View all" : "Create assessment"}
            </Link>
          </div>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={recentColumns}
            data={assessments.slice(0, 5)}
            rowKey={(row) => row.id}
            caption="Recent assessments"
            emptyState={
              <EmptyState
                compact
                tone="lavender"
                icon={<ClipboardList className="h-5 w-5" />}
                title="No assessments yet"
                description="Once you build an assessment, it will appear here for easy printing and scanning."
                nextStep={
                  hasClasses
                    ? "Open Assessments to start the 4-step builder."
                    : "Create your first class before setting up an assessment."
                }
                action={
                  <Link
                    to={hasClasses ? "/assessments" : "/classes"}
                    className={buttonClasses({ variant: "secondary", size: "sm" })}
                  >
                    {hasClasses ? "Go to Assessments" : "Create Your First Class"}
                  </Link>
                }
                className="border-none bg-transparent py-6"
              />
            }
          />
        </CardContent>
      </Card>
    </div>
  );
}