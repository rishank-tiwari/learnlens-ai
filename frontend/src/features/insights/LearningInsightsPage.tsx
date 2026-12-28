import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Check,
  Download,
  ScanLine,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  ResponseBreakdownBar,
  ScoreDistributionChart,
  TopicAccuracyChart,
} from "@/components/charts/AnalyticsCharts";
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  DataTable,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  LoadingState,
  PageHeader,
  Select,
  StatusBadge,
  buttonClasses,
  useToast,
  type DataTableColumn,
} from "@/components/ui";
import { useWorkspace } from "@/context/WorkspaceContext";
import {
  fetchAnalyticsOverview,
  fetchAssessmentAnalytics,
  getAssessmentReportPdfUrl,
  getClassReportPdfUrl,
  updateIndicatorStateApi,
  type AttentionIndicator,
  type IndicatorStatus,
  type QuestionPerformanceItem,
  type StudentSummaryRow,
} from "@/services/analytics-api";

export function LearningInsightsPage() {
  const queryClient = useQueryClient();
  const { classes } = useWorkspace();
  const { showToast } = useToast();

  const [classId, setClassId] = useState("all");
  const [subject, setSubject] = useState("all");
  const [assessmentId, setAssessmentId] = useState("all");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [threshold, setThreshold] = useState(50);
  const [showDismissed, setShowDismissed] = useState(false);
  const [busyIndicator, setBusyIndicator] = useState<string | null>(null);

  const filters = useMemo(
    () => ({
      classId,
      subject,
      assessmentId,
      startDate: startDate || undefined,
      endDate: endDate || undefined,
      lowScoreThreshold: threshold,
    }),
    [classId, subject, assessmentId, startDate, endDate, threshold]
  );

  const overviewQuery = useQuery({
    queryKey: ["analytics", "overview", filters],
    queryFn: () => fetchAnalyticsOverview(filters),
  });

  const assessmentDetailQuery = useQuery({
    queryKey: ["analytics", "assessment", assessmentId],
    queryFn: () => fetchAssessmentAnalytics(assessmentId),
    enabled: assessmentId !== "all",
  });

  const overview = overviewQuery.data;
  const visibleIndicators = useMemo(
    () =>
      (overview?.indicators ?? []).filter(
        (i) => showDismissed || i.status !== "dismissed"
      ),
    [overview?.indicators, showDismissed]
  );

  const handleIndicatorAction = async (
    ind: AttentionIndicator,
    status: IndicatorStatus
  ) => {
    setBusyIndicator(ind.indicator_key);
    try {
      await updateIndicatorStateApi(ind.indicator_key, status);
      await queryClient.invalidateQueries({ queryKey: ["analytics"] });
      showToast({
        variant: "success",
        title:
          status === "acknowledged"
            ? "Indicator acknowledged"
            : status === "dismissed"
              ? "Indicator dismissed"
              : "Indicator restored",
        description: ind.entity_label,
      });
    } catch (error) {
      showToast({
        variant: "error",
        title: "Could not update indicator",
        description: error instanceof Error ? error.message : "Please try again.",
      });
    } finally {
      setBusyIndicator(null);
    }
  };

  const studentColumns: Array<DataTableColumn<StudentSummaryRow>> = [
    {
      key: "student",
      header: "Student",
      render: (r) => (
        <div>
          <p className="font-medium text-ink">{r.student_name}</p>
          <p className="text-xs text-ink-muted">
            Roll {r.roll_number} • {r.class_name}
          </p>
        </div>
      ),
    },
    {
      key: "eval",
      header: "Confirmed",
      align: "center",
      render: (r) => (
        <span className="tabular-nums text-ink-secondary">
          {r.confirmed_assessments}
          {r.pending_scans > 0 ? (
            <span className="ml-1 text-[11px] text-butter-ink">
              (+{r.pending_scans} pending)
            </span>
          ) : null}
        </span>
      ),
    },
    {
      key: "avg",
      header: "Average",
      align: "center",
      render: (r) => (
        <span className="font-semibold tabular-nums text-ink">
          {r.average_pct !== null ? `${r.average_pct.toFixed(1)}%` : "—"}
        </span>
      ),
    },
    {
      key: "latest",
      header: "Latest",
      align: "center",
      render: (r) => (
        <span className="tabular-nums text-ink-secondary">
          {r.latest_pct !== null ? `${r.latest_pct.toFixed(1)}%` : "—"}
          {r.comparable_delta && r.delta_pct !== null ? (
            <span
              className={
                r.delta_pct > 0
                  ? "ml-1 text-[11px] font-semibold text-sage-ink"
                  : r.delta_pct < 0
                    ? "ml-1 text-[11px] font-semibold text-danger"
                    : "ml-1 text-[11px] text-ink-muted"
              }
            >
              ({r.delta_pct > 0 ? "+" : ""}
              {r.delta_pct.toFixed(0)}pp)
            </span>
          ) : null}
        </span>
      ),
    },
    {
      key: "trend",
      header: "Status",
      render: (r) => {
        if (r.trend_status === "improving") return <StatusBadge label="Improving" tone="sage" />;
        if (r.trend_status === "declining") return <StatusBadge label="Declining" tone="butter" />;
        if (r.trend_status === "needs_support") return <StatusBadge label="Needs practice" tone="butter" />;
        if (r.trend_status === "steady") return <StatusBadge label="Steady" tone="brand" />;
        return <StatusBadge label="No confirmed data" tone="neutral" />;
      },
    },
    {
      key: "action",
      header: "Progress",
      align: "right",
      render: (r) => (
        <Link
          to={`/progress-tracking/${r.student_id}`}
          className="inline-flex items-center gap-1 text-xs font-semibold text-brand hover:text-brand-dark"
        >
          <span>View</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      ),
    },
  ];

  const questionColumns: Array<DataTableColumn<QuestionPerformanceItem>> = [
    {
      key: "q",
      header: "Q#",
      render: (q) => <span className="font-semibold tabular-nums text-ink">Q{q.question_order}</span>,
    },
    {
      key: "skill",
      header: "Skill / Question",
      render: (q) => (
        <div className="max-w-md space-y-0.5">
          <p className="text-xs font-semibold text-ink">{q.skill}</p>
          <p className="truncate text-[11px] text-ink-muted">{q.question_text_preview}</p>
        </div>
      ),
    },
    {
      key: "correct",
      header: "Correct %",
      align: "center",
      render: (q) => <span className="font-semibold tabular-nums text-sage-ink">{q.correct_pct.toFixed(1)}%</span>,
    },
    {
      key: "wrong",
      header: "Incorrect %",
      align: "center",
      render: (q) => <span className="tabular-nums text-danger">{q.incorrect_pct.toFixed(1)}%</span>,
    },
    {
      key: "blank",
      header: "Blank %",
      align: "center",
      render: (q) => <span className="tabular-nums text-ink-muted">{q.blank_pct.toFixed(1)}%</span>,
    },
    {
      key: "flag",
      header: "Observation",
      render: (q) =>
        q.frequently_missed ? (
          <StatusBadge label="Frequently missed" tone="butter" />
        ) : (
          <StatusBadge label="Within range" tone="neutral" />
        ),
    },
  ];

  const activeClassIdForExport = classId !== "all" ? classId : classes[0]?.id;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Learning Analytics"
        description="Analyze classroom performance, topic accuracy, question difficulty, and students needing attention using confirmed OMR evaluations only."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Learning Insights" },
        ]}
        actions={
          <div className="flex flex-wrap gap-2">
            {activeClassIdForExport && (
              <a
                href={getClassReportPdfUrl(activeClassIdForExport, filters)}
                target="_blank"
                rel="noreferrer"
                className={buttonClasses({ variant: "outline", size: "sm" })}
              >
                <Download className="h-4 w-4" aria-hidden="true" />
                <span>Class report PDF</span>
              </a>
            )}
            {assessmentId !== "all" && (
              <a
                href={getAssessmentReportPdfUrl(assessmentId)}
                target="_blank"
                rel="noreferrer"
                className={buttonClasses({ variant: "secondary", size: "sm" })}
              >
                <Download className="h-4 w-4" aria-hidden="true" />
                <span>Assessment PDF</span>
              </a>
            )}
          </div>
        }
      />

      {/* Filter Bar */}
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-6">
          <FormField id="an-class" label="Classroom">
            <Select
              id="an-class"
              value={classId}
              onChange={(e) => {
                setClassId(e.target.value);
                setAssessmentId("all");
              }}
            >
              <option value="all">All my classes</option>
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="an-subject" label="Subject">
            <Select id="an-subject" value={subject} onChange={(e) => setSubject(e.target.value)}>
              <option value="all">All subjects</option>
              {(overview?.subjects_available ?? []).map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="an-asm" label="Assessment">
            <Select id="an-asm" value={assessmentId} onChange={(e) => setAssessmentId(e.target.value)}>
              <option value="all">All assessments</option>
              {(overview?.assessments ?? []).map((a) => (
                <option key={a.assessment_id} value={a.assessment_id}>
                  {a.title}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="an-from" label="From date">
            <Input id="an-from" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </FormField>
          <FormField id="an-to" label="To date">
            <Input id="an-to" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </FormField>
          <FormField id="an-thresh" label="Low-score rule (%)">
            <Input
              id="an-thresh"
              type="number"
              min={10}
              max={95}
              value={threshold}
              onChange={(e) => setThreshold(Math.max(10, Math.min(95, Number(e.target.value) || 50)))}
            />
          </FormField>
        </CardContent>
      </Card>

      {overviewQuery.isLoading ? (
        <LoadingState label="Calculating confirmed classroom analytics..." />
      ) : overviewQuery.isError ? (
        <ErrorState
          title="Could not load analytics"
          description={overviewQuery.error instanceof Error ? overviewQuery.error.message : "Please check your date filters and try again."}
          onRetry={() => { void overviewQuery.refetch(); }}
        />
      ) : !overview || overview.confirmed_evaluations === 0 ? (
        <div className="space-y-4">
          {overview && overview.pending_scans > 0 && (
            <div className="rounded-2xl border border-butter-border bg-butter-soft px-4 py-3 text-xs text-butter-ink">
              <strong>{overview.pending_scans} unconfirmed scan(s) waiting for review:</strong>{" "}
              Draft or unreviewed scans are excluded from analytics until you confirm them on the{" "}
              <Link to="/scan-answers" className="underline font-semibold">Scan Answers</Link> page.
            </div>
          )}
          <EmptyState
            tone="sage"
            icon={<BarChart3 className="h-6 w-6" />}
            title="No confirmed evaluations in this selection yet"
            description="Once you scan completed OMR answer sheets and confirm the results, real class scores, distributions, topic accuracy, and attention indicators will appear here."
            action={
              <Link to="/scan-answers" className={buttonClasses({ variant: "primary", size: "md" })}>
                <ScanLine className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Go to Scan Answers
              </Link>
            }
          />
        </div>
      ) : (
        <div className="space-y-6">
          {overview.pending_scans > 0 && (
            <div className="rounded-2xl border border-butter-border bg-butter-soft px-4 py-3 text-xs text-butter-ink">
              <strong>Note:</strong> {overview.pending_scans} pending/unconfirmed scan(s) are excluded from these finalized figures.{" "}
              <Link to="/scan-answers" className="underline font-semibold">Review pending scans</Link>.
            </div>
          )}

          {/* KPI Summary Row */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[
              { label: "Total students", value: String(overview.total_students) },
              { label: "Participating", value: String(overview.participating_students) },
              { label: "Evaluated sheets", value: String(overview.confirmed_evaluations) },
              { label: "Average score", value: overview.average_pct !== null ? `${overview.average_pct.toFixed(1)}%` : "—" },
              { label: "High / Low", value: `${overview.highest_pct?.toFixed(0) ?? "—"}% / ${overview.lowest_pct?.toFixed(0) ?? "—"}%` },
              { label: "Completion", value: `${overview.completion_pct.toFixed(1)}%` },
            ].map((k) => (
              <Card key={k.label}>
                <CardContent className="p-4 text-center">
                  <p className="text-[11px] font-medium text-ink-muted">{k.label}</p>
                  <p className="mt-1 text-xl font-bold tabular-nums text-ink">{k.value}</p>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Charts Grid */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Score distribution</CardTitle>
                <CardDescription>Confirmed MCQ evaluation percentages grouped into four bands.</CardDescription>
              </CardHeader>
              <CardContent>
                <ScoreDistributionChart buckets={overview.score_distribution} />
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Topic-wise MCQ accuracy</CardTitle>
                <CardDescription>
                  Topics with fewer than 5 evaluated responses are labeled as small samples.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <TopicAccuracyChart items={overview.topic_performance} />
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Response breakdown</CardTitle>
              <CardDescription>
                Distribution of evaluated single-answer MCQs. Skipped non-MCQ items are never counted as incorrect.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ResponseBreakdownBar data={overview.response_distribution} />
            </CardContent>
          </Card>

          {/* Explainable Rules-Based Attention Indicators */}
          <Card>
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <AlertTriangle className="h-4.5 w-4.5 text-butter-ink" aria-hidden="true" />
                  <span>Students & topics needing attention</span>
                </CardTitle>
                <CardDescription>
                  Rules-based observations backed by evidence from confirmed evaluations (never medical or diagnostic labels).
                </CardDescription>
              </div>
              <Button variant="ghost" size="sm" onClick={() => setShowDismissed((v) => !v)}>
                {showDismissed ? "Hide dismissed" : "Show dismissed"}
              </Button>
            </CardHeader>
            <CardContent className="space-y-3">
              {visibleIndicators.length === 0 ? (
                <p className="text-xs text-ink-muted">No active attention indicators for the current filters and threshold.</p>
              ) : (
                visibleIndicators.map((ind) => (
                  <div
                    key={ind.indicator_key}
                    className="flex flex-col gap-2 rounded-2xl border border-line bg-surface-subtle/60 p-3.5 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-ink">{ind.entity_label}</span>
                        <StatusBadge label={ind.rule_code.replace(/_/g, " ")} tone={ind.severity === "high" ? "danger" : ind.severity === "medium" ? "butter" : "brand"} />
                        {ind.status !== "active" && <StatusBadge label={ind.status} tone="neutral" />}
                      </div>
                      <p className="text-xs text-ink">{ind.observation}</p>
                      <p className="text-[11px] text-ink-muted">Evidence: {ind.evidence}</p>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      {ind.status !== "acknowledged" && (
                        <Button
                          size="sm"
                          variant="outline"
                          loading={busyIndicator === ind.indicator_key}
                          onClick={() => { void handleIndicatorAction(ind, "acknowledged"); }}
                          leftIcon={<Check className="h-3.5 w-3.5" />}
                        >
                          Acknowledge
                        </Button>
                      )}
                      {ind.status !== "dismissed" ? (
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={busyIndicator === ind.indicator_key}
                          onClick={() => { void handleIndicatorAction(ind, "dismissed"); }}
                          leftIcon={<X className="h-3.5 w-3.5" />}
                        >
                          Dismiss
                        </Button>
                      ) : (
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={busyIndicator === ind.indicator_key}
                          onClick={() => { void handleIndicatorAction(ind, "active"); }}
                        >
                          Restore
                        </Button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          {/* Question-level analysis when a specific assessment is selected */}
          {assessmentId !== "all" && assessmentDetailQuery.data && (
            <Card>
              <CardHeader>
                <CardTitle>Question difficulty analysis — {assessmentDetailQuery.data.title}</CardTitle>
                <CardDescription>
                  Frequently missed items (below 50% correct across ≥2 evaluated sheets) are highlighted.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <DataTable
                  columns={questionColumns}
                  data={assessmentDetailQuery.data.question_performance}
                  rowKey={(q) => q.question_id}
                  caption="Question-wise response breakdown"
                />
              </CardContent>
            </Card>
          )}

          {/* Student Performance Table */}
          <Card>
            <CardHeader>
              <CardTitle>Student performance summary</CardTitle>
              <CardDescription>Click View to open a student&apos;s individual progress trend and report PDF.</CardDescription>
            </CardHeader>
            <CardContent>
              <DataTable
                columns={studentColumns}
                data={overview.student_summaries}
                rowKey={(r) => r.student_id}
                caption="Student performance summary"
              />
            </CardContent>
          </Card>

          {/* Recent Confirmed Evaluation Activity */}
          <Card>
            <CardHeader>
              <CardTitle>Recent confirmed evaluations</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {overview.recent_activity.map((ev) => (
                <div key={ev.scan_id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-white px-3.5 py-2.5 text-xs">
                  <div>
                    <Link to={`/progress-tracking/${ev.student_id}`} className="font-semibold text-ink hover:text-brand">
                      {ev.student_name} (Roll {ev.roll_number})
                    </Link>{" "}
                    <span className="text-ink-muted">— {ev.assessment_title} ({ev.subject})</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge label={`${ev.total_marks}/${ev.max_marks} (${ev.percentage.toFixed(1)}%)`} tone="sage" />
                    <span className="text-ink-muted">{new Date(ev.confirmed_at).toLocaleDateString()}</span>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
