import { useMemo, useState } from "react";
import { ArrowRight, CalendarClock, TrendingUp, Users } from "lucide-react";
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
  PageHeader,
  SearchInput,
  Select,
  StatusBadge,
  buttonClasses,
  type DataTableColumn,
} from "@/components/ui";
import { useWorkspace } from "@/context/WorkspaceContext";
import type { Student } from "@/types";

export function ProgressTrackingPage() {
  const { classes, students, assessments, isLoading, isError, errorMessage, retryLoad } = useWorkspace();

  const [classFilter, setClassFilter] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");

  const filteredStudents = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return students
      .filter((stu) => classFilter === "all" || stu.classId === classFilter)
      .filter(
        (stu) =>
          !query ||
          stu.fullName.toLowerCase().includes(query) ||
          stu.rollNumber.toLowerCase().includes(query)
      )
      .sort((a, b) =>
        a.rollNumber.localeCompare(b.rollNumber, undefined, { numeric: true })
      );
  }, [students, classFilter, searchQuery]);

  const classNameById = useMemo(() => {
    return new Map(classes.map((c) => [c.id, c.name]));
  }, [classes]);

  const columns: Array<DataTableColumn<Student>> = [
    {
      key: "roll",
      header: "Roll #",
      render: (stu) => (
        <span className="inline-flex h-7 min-w-8 items-center justify-center rounded-lg border border-sage-border bg-sage-subtle px-2 text-xs font-bold tabular-nums text-sage-ink">{stu.rollNumber}</span>
      ),
    },
    {
      key: "student",
      header: "Student",
      render: (stu) => (
        <div>
          <p className="font-medium text-ink">{stu.fullName}</p>
          <p className="text-xs text-ink-muted">
            {classNameById.get(stu.classId) ?? "Class"}
          </p>
        </div>
      ),
    },
    {
      key: "previous",
      header: "Previous",
      align: "center",
      render: () => <span className="text-ink-muted">—</span>,
    },
    {
      key: "current",
      header: "Current",
      align: "center",
      render: () => <span className="text-ink-muted">—</span>,
    },
    {
      key: "reassessment",
      header: "Reassessment status",
      render: () => <StatusBadge label="Not assessed yet" tone="neutral" />,
    },
    {
      key: "details",
      header: "History",
      align: "right",
      render: (stu) => (
        <Link
          to={`/progress-tracking/${stu.id}`}
          className="inline-flex items-center gap-1 text-xs font-semibold text-brand hover:text-brand-dark"
        >
          <span>View student</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Progress Tracking"
        description="Follow each student's growth across skills from one printed assessment to the next."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Progress Tracking" },
        ]}
      />

      {isLoading ? (
        <LoadingState label="Loading student progress..." />
      ) : isError ? (
        <ErrorState
          title="We couldn't load student progress"
          description={errorMessage ?? "Please try again in a moment."}
          onRetry={() => {
            void retryLoad();
          }}
        />
      ) : (
      <>
      {/* Class-level progress summary (honest empty values) */}
      <section
        aria-label="Class progress summary"
        className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-secondary">Students tracked</p>
            <p className="mt-2 text-2xl font-bold tabular-nums text-ink">
              {students.length}
            </p>
            <p className="mt-1 text-xs text-ink-muted">
              {students.length === 0 ? "No students added yet" : "Across your classes"}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-secondary">
              Assessment drafts
            </p>
            <p className="mt-2 text-2xl font-bold tabular-nums text-ink">
              {assessments.length}
            </p>
            <p className="mt-1 text-xs text-ink-muted">
              {assessments.length === 0 ? "None planned yet" : "Awaiting completion"}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-secondary">
              Previous vs current
            </p>
            <p className="mt-2 text-2xl font-bold tabular-nums text-ink">—</p>
            <p className="mt-1 text-xs text-ink-muted">Needs 2 scored checks</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-secondary">
              Reassessments due
            </p>
            <p className="mt-2 text-2xl font-bold tabular-nums text-ink">0</p>
            <p className="mt-1 text-xs text-ink-muted">None scheduled</p>
          </CardContent>
        </Card>
      </section>

      {/* Student progress table */}
      <Card>
        <CardHeader className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <CardTitle>Student progress overview</CardTitle>
              <CardDescription>
                Select any student to view their individual assessment history and skill progress.
              </CardDescription>
            </div>
          </div>

          {students.length > 0 && (
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <SearchInput
                value={searchQuery}
                onChange={setSearchQuery}
                placeholder="Search students..."
                ariaLabel="Search student progress"
              />
              <div className="w-full sm:w-56">
                <Select
                  aria-label="Filter progress by class"
                  value={classFilter}
                  onChange={(e) => setClassFilter(e.target.value)}
                >
                  <option value="all">All classes</option>
                  {classes.map((cls) => (
                    <option key={cls.id} value={cls.id}>
                      {cls.name}
                    </option>
                  ))}
                </Select>
              </div>
            </div>
          )}
        </CardHeader>

        <CardContent>
          <DataTable
            columns={columns}
            data={filteredStudents}
            rowKey={(stu) => stu.id}
            caption="Student progress table"
            emptyState={
              students.length > 0 ? (
                <p className="py-8 text-center text-sm text-ink-muted">
                  No students match your search filter.
                </p>
              ) : (
                <EmptyState
                  compact
                  tone="sage" icon={<Users className="h-5 w-5" />}
                  title="No student progress records yet"
                  description="Add students in My Classes first. Real scores and growth comparisons will appear here after worksheets are scanned."
                  action={
                    <Link
                      to="/classes"
                      className={buttonClasses({ variant: "secondary", size: "sm" })}
                    >
                      Go to My Classes
                    </Link>
                  }
                  className="border-none bg-transparent py-6"
                />
              )
            }
          />
        </CardContent>
      </Card>

      {/* Previous vs current & Timeline empty panels */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4.5 w-4.5 text-brand" aria-hidden="true" />
              <CardTitle className="text-base">
                Skill-level progress comparison
              </CardTitle>
            </div>
            <CardDescription>
              Compare previous vs current assessment results for each skill.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <EmptyState
              compact
              tone="brand" icon={<TrendingUp className="h-5 w-5" />}
              title="No comparison available yet"
              description="Once at least two assessments covering the same skill are completed, progress changes will show here."
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <CalendarClock className="h-4.5 w-4.5 text-brand" aria-hidden="true" />
              <CardTitle className="text-base">Assessment history timeline</CardTitle>
            </div>
            <CardDescription>
              A chronological record of completed assessments and follow-up checks.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <EmptyState
              compact
              tone="lavender" icon={<CalendarClock className="h-5 w-5" />}
              title="No assessment history yet"
              description="Completed paper assessments will be listed in date order once results are confirmed."
            />
          </CardContent>
        </Card>
      </div>
      </>
      )}
    </div>
  );
}