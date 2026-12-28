import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, TrendingUp } from "lucide-react";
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
import { fetchAnalyticsOverview, type StudentSummaryRow } from "@/services/analytics-api";

export function ProgressTrackingPage() {
  const { classes } = useWorkspace();
  const [classFilter, setClassFilter] = useState("all");
  const [subjectFilter, setSubjectFilter] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");

  const query = useQuery({
    queryKey: ["analytics", "progress-table", classFilter, subjectFilter],
    queryFn: () => fetchAnalyticsOverview({ classId: classFilter, subject: subjectFilter }),
  });

  const rows = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return (query.data?.student_summaries ?? [])
      .filter((r) => !q || r.student_name.toLowerCase().includes(q) || r.roll_number.toLowerCase().includes(q))
      .sort((a, b) => a.roll_number.localeCompare(b.roll_number, undefined, { numeric: true }));
  }, [query.data?.student_summaries, searchQuery]);

  const columns: Array<DataTableColumn<StudentSummaryRow>> = [
    {
      key: "roll",
      header: "Roll #",
      render: (r) => (
        <span className="inline-flex h-7 min-w-8 items-center justify-center rounded-lg border border-sage-border bg-sage-subtle px-2 text-xs font-bold tabular-nums text-sage-ink">
          {r.roll_number}
        </span>
      ),
    },
    {
      key: "student",
      header: "Student",
      render: (r) => (
        <div>
          <p className="font-medium text-ink">{r.student_name}</p>
          <p className="text-xs text-ink-muted">{r.class_name}</p>
        </div>
      ),
    },
    {
      key: "previous",
      header: "Previous",
      align: "center",
      render: (r) => (
        <span className="tabular-nums text-ink-secondary">
          {r.comparable_delta && r.previous_pct !== null ? `${r.previous_pct.toFixed(1)}%` : "—"}
        </span>
      ),
    },
    {
      key: "current",
      header: "Latest",
      align: "center",
      render: (r) => (
        <span className="font-semibold tabular-nums text-ink">
          {r.latest_pct !== null ? `${r.latest_pct.toFixed(1)}%` : "—"}
        </span>
      ),
    },
    {
      key: "avg",
      header: "Average",
      align: "center",
      render: (r) => (
        <span className="tabular-nums text-ink-secondary">
          {r.average_pct !== null ? `${r.average_pct.toFixed(1)}%` : "—"}
          <span className="block text-[10px] text-ink-muted">
            {r.confirmed_assessments} confirmed
            {r.pending_scans > 0 ? ` • ${r.pending_scans} pending` : ""}
          </span>
        </span>
      ),
    },
    {
      key: "status",
      header: "Trend",
      render: (r) => {
        if (r.trend_status === "improving") return <StatusBadge label="Improving" tone="sage" />;
        if (r.trend_status === "declining") return <StatusBadge label="Declining" tone="butter" />;
        if (r.trend_status === "needs_support") return <StatusBadge label="Needs practice" tone="butter" />;
        if (r.trend_status === "steady") return <StatusBadge label="Steady" tone="brand" />;
        return <StatusBadge label="Not evaluated yet" tone="neutral" />;
      },
    },
    {
      key: "details",
      header: "History",
      align: "right",
      render: (r) => (
        <Link
          to={`/progress-tracking/${r.student_id}`}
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
        description="Follow each student's growth across confirmed MCQ evaluations. Previous vs latest comparisons only pair assessments from the same class and subject."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Progress Tracking" },
        ]}
      />

      {query.isLoading ? (
        <LoadingState label="Loading student progress..." />
      ) : query.isError ? (
        <ErrorState
          title="Could not load student progress"
          description={query.error instanceof Error ? query.error.message : "Please try again."}
          onRetry={() => { void query.refetch(); }}
        />
      ) : (
        <Card>
          <CardHeader className="space-y-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle>Student progress overview</CardTitle>
                <CardDescription>
                  Pending/unreviewed OMR scans are excluded from averages until confirmed.
                </CardDescription>
              </div>
              <div className="flex flex-wrap gap-2">
                <SearchInput
                  value={searchQuery}
                  onChange={setSearchQuery}
                  placeholder="Search student or roll #..."
                  className="w-48"
                />
                <Select
                  aria-label="Filter by class"
                  value={classFilter}
                  onChange={(e) => setClassFilter(e.target.value)}
                  className="w-48"
                >
                  <option value="all">All my classes</option>
                  {classes.map((c) => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </Select>
                <Select
                  aria-label="Filter by subject"
                  value={subjectFilter}
                  onChange={(e) => setSubjectFilter(e.target.value)}
                  className="w-40"
                >
                  <option value="all">All subjects</option>
                  {(query.data?.subjects_available ?? []).map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </Select>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            <DataTable
              columns={columns}
              data={rows}
              rowKey={(r) => r.student_id}
              caption="Student progress tracking table"
              emptyState={
                <EmptyState
                  compact
                  tone="sage"
                  icon={<TrendingUp className="h-5 w-5" />}
                  title="No students found"
                  description="Add classes and students first, then scan and confirm completed OMR answer sheets."
                  action={
                    <Link to="/classes" className={buttonClasses({ variant: "secondary", size: "sm" })}>
                      Go to My Classes
                    </Link>
                  }
                />
              }
            />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
