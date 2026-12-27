import type {
  AssessmentDraft,
  AssessmentHistoryEvent,
  Classroom,
  ProgressSummary,
  ScanSheetItem,
  SkillInsight,
  Student,
  StudentSkillRecord,
  TeachingRecommendation,
} from "@/types";

/**
 * Service interfaces defining the future backend API contract.
 * Phase 2 keeps classroom/student/draft operations cleanly structured in local
 * teacher workspace state while AI, QR/OMR, analytics, and recommendation calls
 * return empty results until Phase 3 connects the FastAPI endpoints.
 */

export interface ClassService {
  listClasses(): Promise<Classroom[]>;
  createClass(input: Omit<Classroom, "id" | "createdAt">): Promise<Classroom>;
  updateClass(id: string, patch: Partial<Omit<Classroom, "id" | "createdAt">>): Promise<Classroom>;
  deleteClass(id: string): Promise<void>;
  listStudents(classId: string): Promise<Student[]>;
  addStudent(input: Omit<Student, "id" | "createdAt">): Promise<Student>;
  updateStudent(id: string, patch: Partial<Omit<Student, "id" | "classId" | "createdAt">>): Promise<Student>;
  deleteStudent(id: string): Promise<void>;
}

export interface AssessmentService {
  listAssessments(classId?: string): Promise<AssessmentDraft[]>;
  saveDraft(input: Omit<AssessmentDraft, "id" | "createdAt" | "updatedAt">): Promise<AssessmentDraft>;
  deleteDraft(id: string): Promise<void>;
}

export interface ScanService {
  listQueuedSheets(assessmentId?: string): Promise<ScanSheetItem[]>;
  enqueueSheet(item: ScanSheetItem): Promise<ScanSheetItem>;
  assignStudentManually(sheetId: string, studentId: string): Promise<ScanSheetItem>;
}

export interface InsightService {
  getClassSkillInsights(classId?: string): Promise<SkillInsight[]>;
  getStudentSkillRecords(studentId: string): Promise<StudentSkillRecord[]>;
}

export interface TeachingPlanService {
  listRecommendations(classId?: string): Promise<TeachingRecommendation[]>;
  updateRecommendation(
    id: string,
    patch: Pick<TeachingRecommendation, "title" | "summary" | "teacherNote" | "status">
  ): Promise<TeachingRecommendation>;
}

export interface ProgressService {
  listClassProgress(classId?: string): Promise<ProgressSummary[]>;
  getStudentHistory(studentId: string): Promise<AssessmentHistoryEvent[]>;
}