import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Download, TrendingUp } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import {
  ProgressTrendChart,
  ResponseBreakdownBar,
  TopicAccuracyChart,
} from "@/components/charts/AnalyticsCharts";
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
  StatusBadge,
  buttonClasses,
  type DataTableColumn,
} from "@/components/ui";
import {
  fetchStudentProgress,
  getStudentReportPdfUrl,
  type StudentAssessmentHistoryItem,
} from "@/services/analytics-api";

export function StudentProgressPage() {
  const { studentId } = useParams<{ studentId: string }>();

  const query = useQuery({
    queryKey: ["analytics", "student", studentId],
    queryFn: () => fetchStudentProgress(studentId ?? ""),
    enabled: Boolean(studentId),
  });

  if (query.isLoading) {
    return <LoadingState label="Loading student progress..." />;
  }

  if (query.isError || !query.data) {
    return (
      <ErrorState
        title="Could not load student progress"
        description={
          query.error instanceof Error
            ? query.error.message
            : "This student may have been removed or you may not have access."
        }
        onRetry={() => { void query.refetch(); }}
      />
    );
  }

  const data = query.data;
  const historyCols: Array<DataTableColumn<StudentAssessmentHistoryItem>> = [
    {
      key: "asm",
      header: "Assessment",
      render: (h) => (
        <div>
          <p className="font-medium text-ink">{h.assessment_title}</p>
          <p className="text-xs text-ink-muted">
            {h.comparable_group}
            {h.topic_label ? ` • ${h.topic_label}` : ""}
          </p>
        </div>
      ),
    },
    {
      key: "score",
      header: "Score",
      align: "center",
      render: (h) => (
        <span className="font-semibold tabular-nums text-ink">
          {h.total_marks}/{h.max_marks}
        </span>
      ),
    },
    {
      key: "pct",
      header: "Percentage",
      align: "center",
      render: (h) => (
        <StatusBadge
          label={`${h.percentage.toFixed(1)}%`}
          tone={h.percentage >= 75 ? "sage" : h.percentage >= 50 ? "brand" : "butter"}
        />
      ),
    },
    {
      key: "detail",
      header: "Breakdown",
      render: (h) => (
        <span className="text-xs tabular-nums text-ink-secondary">
          {h.correct_count}C / {h.incorrect_count}W / {h.blank_count}B
          {h.skipped_non_mcq_count > 0 ? ` (+${h.skipped_non_mcq_count} manual)` : ""}
        </span>
      ),
    },
    {
      key: "date",
      header: "Confirmed",
      align: "right",
      render: (h) => (
        <span className="text-xs text-ink-muted">
          {new Date(h.confirmed_at).toLocaleDateString()}
        </span>
      ),
    },
  ];

  const trendPoints = data.history.map((h) => ({
    label: h.assessment_title,
    percentage: h.percentage,
    subject: h.subject,
    date: new Date(h.confirmed_at).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
    }),
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${data.student_name} (Roll ${data.roll_number})`}
        description={`${data.class_name} • Individual progress based strictly on confirmed MCQ evaluations.`}
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Progress Tracking", to: "/progress-tracking" },
          { label: data.student_name },
        ]}
        actions={
          <div className="flex flex-wrap gap-2">
            <Link
              to="/progress-tracking"
              className={buttonClasses({ variant: "outline", size: "sm" })}
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              <span>All students</span>
            </Link>
            <a
              href={getStudentReportPdfUrl(data.student_id)}
              target="_blank"
              rel="noreferrer"
              className={buttonClasses({ variant: "secondary", size: "sm" })}
            >
              <Download className="h-4 w-4" aria-hidden="true" />
              <span>Download PDF report</span>
            </a>
          </div>
        }
      />

      <div className="rounded-2xl border border-sage-border bg-sage-soft/50 px-4 py-3 text-xs text-sage-ink">
        {data.sample_note}
        {data.pending_scans > 0 && (
          <span className="ml-1 font-semibold">
            ({data.pending_scans} pending scan(s) excluded until confirmed.)
          </span>
        )}
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {[
          { label: "Confirmed assessments", value: String(data.confirmed_assessments) },
          { label: "Average score", value: data.average_pct !== null ? `${data.average_pct.toFixed(1)}%` : "—" },
          { label: "Highest", value: data.highest_pct !== null ? `${data.highest_pct.toFixed(1)}%` : "—" },
          { label: "Lowest", value: data.lowest_pct !== null ? `${data.lowest_pct.toFixed(1)}%` : "—" },
          { label: "Evaluated MCQs", value: String(data.response_distribution.total_evaluated_mcqs) },
        ].map((k) => (
          <Card key={k.label}>
            <CardContent className="p-4 text-center">
              <p className="text-[11px] font-medium text-ink-muted">{k.label}</p>
              <p className="mt-1 text-xl font-bold tabular-nums text-ink">{k.value}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {data.confirmed_assessments === 0 ? (
        <EmptyState
          tone="sage"
          icon={<TrendingUp className="h-6 w-6" />}
          title="No confirmed evaluations yet"
          description="Once an OMR answer sheet for this student is scanned and confirmed, score progression and topic strengths will appear here."
        />
      ) : (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Score progression over time</CardTitle>
              <CardDescription>Confirmed evaluation percentages ordered chronologically.</CardDescription>
            </CardHeader>
            <CardContent>
              <ProgressTrendChart points={trendPoints} />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Overall response breakdown</CardTitle>
            </CardHeader>
            <CardContent>
              <ResponseBreakdownBar data={data.response_distribution} />
            </CardContent>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Strengths (sufficient sample)</CardTitle>
                <CardDescription>Topics with ≥5 evaluated MCQ responses and ≥75% accuracy.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                {data.strengths.length === 0 ? (
                  <p className="text-xs text-ink-muted">Not enough evaluated responses on any topic yet to list a strength.</p>
                ) : (
                  data.strengths.map((t) => (
                    <div key={t.topic_name} className="flex items-center justify-between rounded-xl border border-sage-border bg-sage-soft/50 px-3 py-2 text-xs">
                      <span className="font-medium text-ink">{t.topic_name}</span>
                      <StatusBadge label={`${t.accuracy_pct?.toFixed(1)}% (${t.evaluated_responses} Qs)`} tone="sage" />
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Topics needing extra practice</CardTitle>
                <CardDescription>Topics with ≥5 evaluated MCQ responses and below 60% accuracy.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                {data.needs_practice.length === 0 ? (
                  <p className="text-xs text-ink-muted">No topics currently flagged for extra practice.</p>
                ) : (
                  data.needs_practice.map((t) => (
                    <div key={t.topic_name} className="flex items-center justify-between rounded-xl border border-butter-border bg-butter-soft/60 px-3 py-2 text-xs">
                      <span className="font-medium text-ink">{t.topic_name}</span>
                      <StatusBadge label={`${t.accuracy_pct?.toFixed(1)}% (${t.evaluated_responses} Qs)`} tone="butter" />
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </div>

          {data.topic_performance.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>All topic-wise MCQ accuracy</CardTitle>
                <CardDescription>Small samples (&lt;5 responses) are shown neutrally so they are not over-interpreted.</CardDescription>
              </CardHeader>
              <CardContent>
                <TopicAccuracyChart items={data.topic_performance} />
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Assessment history</CardTitle>
            </CardHeader>
            <CardContent>
              <DataTable
                columns={historyCols}
                data={data.history}
                rowKey={(h) => h.scan_id}
                caption="Student confirmed assessment history"
              />
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
