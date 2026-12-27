import { ArrowLeft, CalendarClock, TrendingUp, User } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatusBadge,
  buttonClasses,
} from "@/components/ui";
import { useWorkspace } from "@/context/WorkspaceContext";

export function StudentProgressPage() {
  const { studentId } = useParams<{ studentId: string }>();
  const { students, classes, isLoading, isError, errorMessage, retryLoad } = useWorkspace();

  const student = students.find((s) => s.id === studentId);
  const classroom = student
    ? classes.find((c) => c.id === student.classId)
    : undefined;

  if (isLoading) {
    return <LoadingState label="Loading student record..." />;
  }

  if (isError) {
    return (
      <ErrorState
        title="We couldn't load this student record"
        description={errorMessage ?? "Please try again in a moment."}
        onRetry={() => {
          void retryLoad();
        }}
      />
    );
  }

  if (!student) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Student progress"
          description="Individual student progress and assessment history."
          breadcrumbs={[
            { label: "Dashboard", to: "/" },
            { label: "Progress Tracking", to: "/progress-tracking" },
            { label: "Student" },
          ]}
        />
        <Card>
          <CardContent className="p-6">
            <EmptyState
              tone="lavender" icon={<User className="h-6 w-6" />}
              title="Student record not found"
              description="This student may have been removed or is not in your current class list."
              action={
                <Link
                  to="/progress-tracking"
                  className={buttonClasses({ variant: "primary", size: "sm" })}
                >
                  Back to Progress Tracking
                </Link>
              }
            />
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={student.fullName}
        description={`${classroom ? `${classroom.name} • ` : ""}Roll #${student.rollNumber}${student.notes ? ` • ${student.notes}` : ""}`}
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Progress Tracking", to: "/progress-tracking" },
          { label: student.fullName },
        ]}
        badge={<StatusBadge label="Not assessed yet" tone="neutral" />}
        actions={
          <Link
            to="/progress-tracking"
            className={buttonClasses({ variant: "outline", size: "sm" })}
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to all students</span>
          </Link>
        }
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-secondary">Previous score</p>
            <p className="mt-2 text-2xl font-bold tabular-nums text-ink">—</p>
            <p className="mt-1 text-xs text-ink-muted">No completed check yet</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-secondary">Current score</p>
            <p className="mt-2 text-2xl font-bold tabular-nums text-ink">—</p>
            <p className="mt-1 text-xs text-ink-muted">No completed check yet</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-secondary">
              Reassessment status
            </p>
            <p className="mt-2 text-sm font-semibold text-ink">Not started</p>
            <p className="mt-1 text-xs text-ink-muted">
              Updates once assessments are recorded
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4.5 w-4.5 text-brand" aria-hidden="true" />
              <CardTitle className="text-base">Skill-level progress</CardTitle>
            </div>
            <CardDescription>
              How {student.fullName} is progressing across assessed skills.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <EmptyState
              compact
              tone="brand" icon={<TrendingUp className="h-5 w-5" />}
              title="No skill results yet"
              description="Individual skill mastery will appear here after worksheets are scanned and confirmed."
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
              Chronological history of printed worksheets completed by this student.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <EmptyState
              compact
              tone="sage" icon={<CalendarClock className="h-5 w-5" />}
              title="No assessments completed yet"
              description="Every scored worksheet will be recorded here over time."
            />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}