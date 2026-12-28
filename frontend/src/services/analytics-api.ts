import { API_V1_BASE, apiRequest } from "@/lib/api-client";

export type IndicatorStatus = "active" | "acknowledged" | "dismissed";

export interface ScoreBucket {
  label: string;
  min_pct: number;
  max_pct: number;
  count: number;
}

export interface ResponseDistribution {
  correct_count: number;
  incorrect_count: number;
  blank_count: number;
  skipped_non_mcq_count: number;
  total_evaluated_mcqs: number;
}

export interface TopicPerformanceItem {
  topic_name: string;
  source_type: string;
  syllabus_verified: boolean;
  evaluated_responses: number;
  correct_count: number;
  incorrect_count: number;
  blank_count: number;
  accuracy_pct: number | null;
  sufficient_sample: boolean;
  needs_practice: boolean;
  sample_note: string;
}

export interface QuestionPerformanceItem {
  question_id: string;
  question_order: number;
  skill: string;
  question_text_preview: string;
  correct_option: string;
  evaluated_responses: number;
  correct_count: number;
  incorrect_count: number;
  blank_count: number;
  correct_pct: number;
  incorrect_pct: number;
  blank_pct: number;
  frequently_missed: boolean;
}

export interface StudentSummaryRow {
  student_id: string;
  student_name: string;
  roll_number: string;
  class_id: string;
  class_name: string;
  confirmed_assessments: number;
  pending_scans: number;
  average_pct: number | null;
  previous_pct: number | null;
  latest_pct: number | null;
  delta_pct: number | null;
  comparable_delta: boolean;
  correct_count: number;
  incorrect_count: number;
  blank_count: number;
  skipped_non_mcq_count: number;
  trend_status: "improving" | "steady" | "declining" | "needs_support" | "no_data";
}

export interface AttentionIndicator {
  indicator_key: string;
  rule_code: string;
  severity: "high" | "medium" | "info";
  entity_type: "student" | "topic";
  entity_id: string;
  entity_label: string;
  class_id: string;
  class_name: string;
  observation: string;
  evidence: string;
  status: IndicatorStatus;
}

export interface RecentEvaluationActivity {
  scan_id: string;
  student_id: string;
  student_name: string;
  roll_number: string;
  assessment_id: string;
  assessment_title: string;
  subject: string;
  class_name: string;
  total_marks: number;
  max_marks: number;
  percentage: number;
  confirmed_at: string;
}

export interface AssessmentSummaryCard {
  assessment_id: string;
  title: string;
  subject: string;
  class_id: string;
  class_name: string;
  status: string;
  confirmed_count: number;
  pending_scans: number;
  average_pct: number | null;
  latest_evaluated_at: string | null;
}

export interface AnalyticsOverview {
  total_classes: number;
  total_students: number;
  participating_students: number;
  confirmed_evaluations: number;
  pending_scans: number;
  average_pct: number | null;
  highest_pct: number | null;
  lowest_pct: number | null;
  completion_pct: number;
  low_score_threshold: number;
  subjects_available: string[];
  response_distribution: ResponseDistribution;
  score_distribution: ScoreBucket[];
  topic_performance: TopicPerformanceItem[];
  student_summaries: StudentSummaryRow[];
  assessments: AssessmentSummaryCard[];
  indicators: AttentionIndicator[];
  recent_activity: RecentEvaluationActivity[];
}

export interface AssessmentAnalytics {
  assessment_id: string;
  title: string;
  subject: string;
  class_id: string;
  class_name: string;
  total_students: number;
  participating_students: number;
  confirmed_evaluations: number;
  pending_scans: number;
  eligible_mcq_count: number;
  skipped_non_mcq_count: number;
  average_pct: number | null;
  highest_pct: number | null;
  lowest_pct: number | null;
  completion_pct: number;
  response_distribution: ResponseDistribution;
  score_distribution: ScoreBucket[];
  question_performance: QuestionPerformanceItem[];
  topic_performance: TopicPerformanceItem[];
}

export interface StudentAssessmentHistoryItem {
  scan_id: string;
  assessment_id: string;
  assessment_title: string;
  subject: string;
  topic_label: string | null;
  total_marks: number;
  max_marks: number;
  percentage: number;
  correct_count: number;
  incorrect_count: number;
  blank_count: number;
  skipped_non_mcq_count: number;
  confirmed_at: string;
  comparable_group: string;
}

export interface StudentProgress {
  student_id: string;
  student_name: string;
  roll_number: string;
  class_id: string;
  class_name: string;
  grade: string;
  confirmed_assessments: number;
  pending_scans: number;
  average_pct: number | null;
  highest_pct: number | null;
  lowest_pct: number | null;
  response_distribution: ResponseDistribution;
  history: StudentAssessmentHistoryItem[];
  topic_performance: TopicPerformanceItem[];
  strengths: TopicPerformanceItem[];
  needs_practice: TopicPerformanceItem[];
  indicators: AttentionIndicator[];
  sample_note: string;
}

export interface AnalyticsFilterParams {
  classId?: string;
  subject?: string;
  assessmentId?: string;
  startDate?: string;
  endDate?: string;
  lowScoreThreshold?: number;
}

function buildQs(params?: AnalyticsFilterParams): string {
  if (!params) return "";
  const qs = new URLSearchParams();
  if (params.classId && params.classId !== "all") qs.set("class_id", params.classId);
  if (params.subject && params.subject !== "all") qs.set("subject", params.subject);
  if (params.assessmentId && params.assessmentId !== "all") qs.set("assessment_id", params.assessmentId);
  if (params.startDate) qs.set("start_date", params.startDate);
  if (params.endDate) qs.set("end_date", params.endDate);
  if (params.lowScoreThreshold !== undefined) qs.set("low_score_threshold", String(params.lowScoreThreshold));
  const s = qs.toString();
  return s ? `?${s}` : "";
}

export function fetchAnalyticsOverview(params?: AnalyticsFilterParams): Promise<AnalyticsOverview> {
  return apiRequest<AnalyticsOverview>(`/analytics/overview${buildQs(params)}`);
}

export function fetchAssessmentAnalytics(assessmentId: string): Promise<AssessmentAnalytics> {
  return apiRequest<AssessmentAnalytics>(`/analytics/assessments/${encodeURIComponent(assessmentId)}`);
}

export function fetchStudentProgress(studentId: string, params?: AnalyticsFilterParams): Promise<StudentProgress> {
  return apiRequest<StudentProgress>(`/analytics/students/${encodeURIComponent(studentId)}${buildQs({ ...params, classId: undefined, assessmentId: undefined })}`);
}

export function updateIndicatorStateApi(
  indicatorKey: string,
  status: IndicatorStatus,
  notes?: string
): Promise<{ indicator_key: string; status: IndicatorStatus }> {
  return apiRequest(`/analytics/indicators/${encodeURIComponent(indicatorKey)}/state`, {
    method: "POST",
    body: JSON.stringify({ status, notes: notes ?? null }),
  });
}

export function getClassReportPdfUrl(classId: string, params?: AnalyticsFilterParams): string {
  return `${API_V1_BASE}/analytics/classes/${encodeURIComponent(classId)}/report/pdf${buildQs({ ...params, classId: undefined })}`;
}

export function getStudentReportPdfUrl(studentId: string, params?: AnalyticsFilterParams): string {
  return `${API_V1_BASE}/analytics/students/${encodeURIComponent(studentId)}/report/pdf${buildQs({ ...params, classId: undefined, assessmentId: undefined })}`;
}

export function getAssessmentReportPdfUrl(assessmentId: string): string {
  return `${API_V1_BASE}/analytics/assessments/${encodeURIComponent(assessmentId)}/report/pdf`;
}
