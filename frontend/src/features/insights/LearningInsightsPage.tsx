import { useMemo, useState } from "react";
import {
  AlertCircle,
  BarChart3,
  HelpCircle,
  Lightbulb,
  User,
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
  FormField,
  PageHeader,
  Select,
  StatusBadge,
  buttonClasses,
  type DataTableColumn,
} from "@/components/ui";
import { useWorkspace } from "@/context/WorkspaceContext";
import { cn } from "@/lib/cn";
import type { SkillInsight } from "@/types";

type InsightsView = "class" | "student";

export function LearningInsightsPage() {
  const { classes, students, skillInsights } = useWorkspace();

  const [view, setView] = useState<InsightsView>("class");
  const [selectedClassId, setSelectedClassId] = useState<string>("all");
  const [selectedStudentId, setSelectedStudentId] = useState<string>("");

  const availableStudents = useMemo(() => {
    if (selectedClassId === "all") return students;
    return students.filter((s) => s.classId === selectedClassId);
  }, [students, selectedClassId]);

  const filteredInsights = useMemo(() => {
    if (selectedClassId === "all") return skillInsights;
    return skillInsights.filter((i) => i.classId === selectedClassId);
  }, [skillInsights, selectedClassId]);

  const columns: Array<DataTableColumn<SkillInsight>> = [
    {
      key: "skill",
      header: "Skill",
      render: (row) => <span className="font-medium text-ink">{row.skill}</span>,
    },
    {
      key: "students",
      header: "Students assessed",
      align: "center",
      render: (row) => (
        <span className="tabular-nums text-ink-secondary">
          {row.assessedStudents}
        </span>
      ),
    },
    {
      key: "mastery",
      header: "Mastery level",
      render: (row) =>
        row.masteryLevel === "proficient" ? (
          <StatusBadge label="Strong" tone="sage" />
        ) : row.masteryLevel === "developing" ? (
          <StatusBadge label="Developing" tone="butter" />
        ) : row.masteryLevel === "needs_support" ? (
          <StatusBadge label="Needs support" tone="butter" />
        ) : (
          <StatusBadge label="No data" tone="neutral" />
        ),
    },
    {
      key: "gap",
      header: "Learning gap",
      render: (row) =>
        row.gapFlag ? (
          <StatusBadge label="Review recommended" tone="butter" />
        ) : (
          <StatusBadge label="No gap flagged" tone="neutral" />
        ),
    },
    {
      key: "confidence",
      header: "Confidence",
      render: (row) =>
        row.confidence ? (
          <StatusBadge
            label={row.confidence.charAt(0).toUpperCase() + row.confidence.slice(1)}
            tone={row.confidence === "high" ? "success" : "neutral"}
          />
        ) : (
          <span className="text-xs text-ink-muted">—</span>
        ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Learning Insights"
        description="Spot which skills your students understand well, where learning gaps are forming, and how confident each signal is based on completed worksheets."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Learning Insights" },
        ]}
        actions={
          <div
            role="tablist"
            aria-label="Insights view selector"
            className="inline-flex rounded-full border border-line bg-surface p-1 shadow-card"
          >
            <button
              type="button"
              role="tab"
              aria-selected={view === "class"}
              onClick={() => setView("class")}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer",
                view === "class"
                  ? "bg-ink text-white shadow-card"
                  : "text-ink-secondary hover:text-ink"
              )}
            >
              <Users className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Class overview</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={view === "student"}
              onClick={() => setView("student")}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer",
                view === "student"
                  ? "bg-ink text-white shadow-card"
                  : "text-ink-secondary hover:text-ink"
              )}
            >
              <User className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Individual student</span>
            </button>
          </div>
        }
      />

      {/* Filter Bar */}
      <Card>
        <CardContent className="grid gap-4 p-4 sm:grid-cols-2 lg:grid-cols-3">
          <FormField id="insights-class" label="Class">
            <Select
              id="insights-class"
              value={selectedClassId}
              onChange={(e) => {
                setSelectedClassId(e.target.value);
                setSelectedStudentId("");
              }}
            >
              <option value="all">All classes</option>
              {classes.map((cls) => (
                <option key={cls.id} value={cls.id}>
                  {cls.name}
                </option>
              ))}
            </Select>
          </FormField>

          {view === "student" && (
            <FormField id="insights-student" label="Student">
              <Select
                id="insights-student"
                value={selectedStudentId}
                onChange={(e) => setSelectedStudentId(e.target.value)}
                disabled={availableStudents.length === 0}
              >
                <option value="">
                  {availableStudents.length === 0
                    ? "No students added yet"
                    : "Choose a student"}
                </option>
                {availableStudents.map((stu) => (
                  <option key={stu.id} value={stu.id}>
                    #{stu.rollNumber} — {stu.fullName}
                  </option>
                ))}
              </Select>
            </FormField>
          )}
        </CardContent>
      </Card>

      {/* Honest KPI Summary */}
      <section
        aria-label="Mastery summary"
        className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        {[
          { label: "Skills assessed", note: "Waiting for results" },
          { label: "Strong understanding", note: "No data yet" },
          { label: "Developing", note: "No data yet" },
          { label: "Needs support", note: "No data yet" },
        ].map((metric) => (
          <Card key={metric.label}>
            <CardContent className="p-4">
              <p className="text-xs font-medium text-ink-secondary">{metric.label}</p>
              <p className="mt-2 text-2xl font-bold tabular-nums text-ink">—</p>
              <p className="mt-1 text-xs text-ink-muted">{metric.note}</p>
            </CardContent>
          </Card>
        ))}
      </section>

      {/* Skill-level performance table */}
      <Card>
        <CardHeader>
          <CardTitle>
            {view === "class" ? "Skill-level performance" : "Student skill mastery"}
          </CardTitle>
          <CardDescription>
            {view === "class"
              ? "Mastery levels appear only after real student answer sheets have been scanned and confirmed."
              : "Select a student to inspect their mastery across each assessed skill."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={columns}
            data={filteredInsights}
            rowKey={(row) => row.id}
            caption="Skill-level performance"
            emptyState={
              <EmptyState
                compact
                tone="lavender" icon={<BarChart3 className="h-5 w-5" />}
                title="No assessment insights yet"
                description="Once completed paper worksheets are scanned and confirmed, skill mastery percentages and learning gaps will appear here."
                nextStep="Prepare an assessment and scan completed student sheets first."
                action={
                  <Link
                    to="/assessments"
                    className={buttonClasses({ variant: "secondary", size: "sm" })}
                  >
                    Go to Assessments
                  </Link>
                }
                className="border-none bg-transparent py-6"
              />
            }
          />
        </CardContent>
      </Card>

      {/* Learning Gap & Misconception Evidence + Confidence Guide */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4.5 w-4.5 text-lavender-ink" aria-hidden="true" />
              <CardTitle className="text-base">
                Possible misconception evidence
              </CardTitle>
            </div>
            <CardDescription>
              Patterns in common wrong choices that may reveal a misunderstanding.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <EmptyState
              compact
              tone="butter" icon={<Lightbulb className="h-5 w-5" />}
              title="No misconceptions detected yet"
              description="Common answer patterns will be summarized here once enough student worksheets are scanned."
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <HelpCircle className="h-4.5 w-4.5 text-brand" aria-hidden="true" />
              <CardTitle className="text-base">
                Understanding confidence indicators
              </CardTitle>
            </div>
            <CardDescription>
              Shows how much worksheet evidence backs each learning insight.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex items-start justify-between gap-3 rounded-lg border border-line bg-canvas/80 p-3.5 rounded-xl">
              <div>
                <p className="font-semibold text-ink">High confidence</p>
                <p className="text-xs text-ink-secondary">
                  Consistent results across several questions on the same skill.
                </p>
              </div>
              <StatusBadge label="High" tone="sage" />
            </div>
            <div className="flex items-start justify-between gap-3 rounded-lg border border-line bg-canvas/80 p-3.5 rounded-xl">
              <div>
                <p className="font-semibold text-ink">Moderate confidence</p>
                <p className="text-xs text-ink-secondary">
                  Some evidence available; a quick follow-up check can confirm.
                </p>
              </div>
              <StatusBadge label="Moderate" tone="butter" />
            </div>
            <div className="flex items-start justify-between gap-3 rounded-lg border border-line bg-canvas/80 p-3.5 rounded-xl">
              <div>
                <p className="font-semibold text-ink">Low confidence</p>
                <p className="text-xs text-ink-secondary">
                  Based on very few questions or sheets—treat as an early hint.
                </p>
              </div>
              <StatusBadge label="Low" tone="lavender" />
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}