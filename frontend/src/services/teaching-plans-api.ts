import { API_V1_BASE, apiRequest } from "@/lib/api-client";

export type PlanLanguage = "en" | "hi" | "gu";
export type PlanMode = "group" | "individual";
export type PlanDifficulty = "very_easy" | "easy" | "balanced" | "challenging";
export type PlanStatus = "draft" | "acknowledged" | "in_progress" | "completed";
export type RecStatus = "active" | "acknowledged" | "dismissed" | "planned";

export interface RecommendationItem {
  recommendation_key: string;
  category: string;
  title: string;
  reason: string;
  evidence: string;
  relevant_students: string[];
  class_id: string;
  class_name: string;
  subject: string;
  chapter_name: string | null;
  topic_name: string;
  syllabus_verified: boolean;
  suggested_action: string;
  priority: "high" | "medium" | "low" | "info";
  confidence: "high" | "medium" | "insufficient_data";
  sample_count: number;
  status: RecStatus;
  linked_plan_id: string | null;
}

export interface RecommendationsResponse {
  recommendations: RecommendationItem[];
  confirmed_evaluations_used: number;
  pending_scans_excluded: number;
  insufficient_data_note: string | null;
}

export interface TeachingPlanItem {
  id?: string | null;
  step_order: number;
  phase: string;
  title: string;
  description: string;
  minutes: number;
  is_completed: boolean;
}

export interface TeachingPlan {
  id: string;
  class_id: string;
  class_name: string;
  assessment_id: string | null;
  chapter_id: string | null;
  topic_id: string | null;
  recommendation_key: string | null;
  title: string;
  subject: string;
  grade: string;
  chapter_name: string | null;
  topic_name: string;
  language: PlanLanguage;
  mode: PlanMode;
  difficulty: PlanDifficulty;
  duration_minutes: number;
  practice_question_count: number;
  syllabus_verified: boolean;
  status: PlanStatus;
  sections: Record<string, string>;
  items: TeachingPlanItem[];
  teacher_notes: string | null;
  linked_question_count: number;
  acknowledged_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface GeneratePlanWorksheetResponse {
  plan: TeachingPlan;
  assessment_id: string;
  assessment_title: string;
  generated_count: number;
  is_valid: boolean;
  syllabus_verified: boolean;
}

export function fetchRecommendations(params?: { classId?: string; subject?: string }): Promise<RecommendationsResponse> {
  const qs = new URLSearchParams();
  if (params?.classId && params.classId !== "all") qs.set("class_id", params.classId);
  if (params?.subject && params.subject !== "all") qs.set("subject", params.subject);
  const s = qs.toString();
  return apiRequest<RecommendationsResponse>(`/teaching-plans/recommendations${s ? `?${s}` : ""}`);
}

export function updateRecommendationStateApi(key: string, status: RecStatus): Promise<{ recommendation_key: string; status: RecStatus }> {
  return apiRequest(`/teaching-plans/recommendations/${encodeURIComponent(key)}/state`, {
    method: "POST",
    body: JSON.stringify({ status }),
  });
}

export function fetchTeachingPlans(params?: { classId?: string; status?: string }): Promise<TeachingPlan[]> {
  const qs = new URLSearchParams();
  if (params?.classId && params.classId !== "all") qs.set("class_id", params.classId);
  if (params?.status && params.status !== "all") qs.set("status", params.status);
  const s = qs.toString();
  return apiRequest<TeachingPlan[]>(`/teaching-plans${s ? `?${s}` : ""}`);
}

export function createTeachingPlanApi(payload: {
  class_id: string;
  topic_name: string;
  chapter_name?: string;
  subject?: string;
  title?: string;
  language: PlanLanguage;
  mode: PlanMode;
  difficulty: PlanDifficulty;
  duration_minutes: number;
  practice_question_count: number;
  recommendation_key?: string;
  learning_gap_override?: string;
  teacher_notes?: string;
}): Promise<TeachingPlan> {
  return apiRequest<TeachingPlan>("/teaching-plans", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateTeachingPlanApi(
  planId: string,
  payload: Partial<{
    title: string;
    status: PlanStatus;
    difficulty: PlanDifficulty;
    duration_minutes: number;
    practice_question_count: number;
    sections: Record<string, string>;
    items: TeachingPlanItem[];
    teacher_notes: string;
  }>
): Promise<TeachingPlan> {
  return apiRequest<TeachingPlan>(`/teaching-plans/${encodeURIComponent(planId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function generatePlanWorksheetApi(
  planId: string,
  payload?: { difficulty?: PlanDifficulty; question_count?: number }
): Promise<GeneratePlanWorksheetResponse> {
  return apiRequest<GeneratePlanWorksheetResponse>(`/teaching-plans/${encodeURIComponent(planId)}/generate-worksheet`, {
    method: "POST",
    body: JSON.stringify(payload ?? {}),
  });
}

export function deleteTeachingPlanApi(planId: string): Promise<void> {
  return apiRequest<void>(`/teaching-plans/${encodeURIComponent(planId)}`, {
    method: "DELETE",
  });
}

export function getTeachingPlanPdfUrl(planId: string): string {
  return `${API_V1_BASE}/teaching-plans/${encodeURIComponent(planId)}/pdf`;
}
