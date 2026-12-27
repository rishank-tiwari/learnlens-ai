export interface Student {
  id: string;
  classId: string;
  rollNumber: string;
  fullName: string;
  notes?: string;
  createdAt: string;
}

export interface Classroom {
  id: string;
  name: string;
  grade: string;
  subject: string;
  section: string;
  academicYear: string;
  optionalLabel?: string;
  studentCount?: number;
  createdAt: string;
  updatedAt?: string;
}

export type DifficultyLevel =
  | "foundational"
  | "balanced"
  | "challenging"
  | "very_easy"
  | "easy"
  | "medium"
  | "hard"
  | "very_hard";

export type AssessmentFormat = "multiple_choice" | "mixed";

export type AssessmentStatus =
  | "draft_blueprint"
  | "generating_questions"
  | "questions_ready"
  | "needs_review"
  | "approved"
  | "ready_to_print"
  | "scanning"
  | "completed";

export interface SkillAllocation {
  skill: string;
  questionCount: number;
}

export interface AssessmentQuestion {
  id: string;
  number: number;
  skill: string;
  prompt: string;
  options?: string[];
  correctAnswer?: string;
}

export interface AssessmentDraft {
  id: string;
  title: string;
  classId: string;
  className: string;
  grade: string;
  subject: string;
  topic?: string;
  skills: string[];
  difficulty: DifficultyLevel;
  questionCount: number;
  format: AssessmentFormat;
  instructions?: string;
  skillAllocations: SkillAllocation[];
  status: AssessmentStatus;
  boardId?: string | null;
  curriculumVersionId?: string | null;
  gradeId?: string | null;
  streamId?: string | null;
  subjectId?: string | null;
  chapterId?: string | null;
  topicId?: string | null;
  questionTypes?: string[];
  bloomDistribution?: Record<string, number>;
  generationSeed?: number | null;
  generatedQuestionCount?: number;
  issuedWorksheetCount?: number;
  createdAt: string;
  updatedAt: string;
}

export type OptionKey = "A" | "B" | "C" | "D";

export interface PersistedQuestion {
  id: string;
  assessmentId: string;
  questionOrder: number;
  questionType?: string;
  questionText: string;
  options: Record<string, string>;
  correctOption: string;
  explanation: string;
  skill: string;
  difficulty: DifficultyLevel;
  cognitiveLevel?: string;
  misconceptionMappings: Record<string, string>;
  answerData?: Record<string, unknown> | null;
  provenance?: Record<string, unknown> | null;
  createdAt: string;
  updatedAt: string;
}

export interface ValidationIssue {
  code: string;
  severity: "error" | "warning";
  message: string;
  questionOrder?: number | null;
  questionId?: string | null;
}

export interface ValidationReport {
  isValid: boolean;
  totalQuestions: number;
  expectedCount: number;
  skillCounts: Record<string, number>;
  issues: ValidationIssue[];
}

export interface AIProviderStatus {
  configured: boolean;
  provider: string | null;
  model: string | null;
  requiredEnvVars: string[];
  message: string;
}

export interface WorksheetIssuance {
  id: string;
  assessmentId: string;
  studentId: string;
  studentName: string;
  rollNumber: string;
  qrToken: string;
  status: string;
  issuedAt: string;
}

export type ScanItemStatus =
  | "queued"
  | "processing"
  | "needs_review"
  | "confirmed"
  | "error";

export type QrMatchStatus = "pending" | "matched" | "unrecognized" | "manual";

export type OmrEvaluationStatus = "pending" | "evaluated" | "uncertain" | "error";

export interface ScanSheetItem {
  id: string;
  assessmentId: string | null;
  fileName: string;
  fileSizeBytes: number;
  mimeType: string;
  source: "upload" | "camera";
  previewUrl?: string;
  uploadedAt: string;
  status: ScanItemStatus;
  qrStatus: QrMatchStatus;
  omrStatus: OmrEvaluationStatus;
  matchedStudentId: string | null;
  uncertainQuestionNumbers: number[];
}

export type MasteryLevel = "needs_support" | "developing" | "proficient";

export type ConfidenceLevel = "high" | "moderate" | "low";

export interface SkillInsight {
  id: string;
  classId: string;
  skill: string;
  assessedStudents: number;
  masteryPercent: number | null;
  masteryLevel: MasteryLevel | null;
  gapFlag: boolean;
  possibleMisconception?: string;
  confidence: ConfidenceLevel | null;
}

export interface StudentSkillRecord {
  id: string;
  studentId: string;
  skill: string;
  previousScore: number | null;
  currentScore: number | null;
  masteryLevel: MasteryLevel | null;
  confidence: ConfidenceLevel | null;
}

export type RecommendationCategory =
  | "activity"
  | "learning_group"
  | "lesson_plan"
  | "practice";

export type RecommendationStatus =
  | "pending_review"
  | "reviewed"
  | "approved"
  | "edited";

export interface TeachingRecommendation {
  id: string;
  classId: string;
  skill: string;
  category: RecommendationCategory;
  title: string;
  summary: string;
  durationMinutes?: number;
  targetGroupSize?: number;
  steps: string[];
  status: RecommendationStatus;
  teacherNote?: string;
  updatedAt: string;
}

export type ReassessmentStatus =
  | "not_started"
  | "scheduled"
  | "pending_scan"
  | "improved"
  | "needs_follow_up";

export interface AssessmentHistoryEvent {
  id: string;
  assessmentId: string;
  assessmentTitle: string;
  date: string;
  scorePercent: number | null;
  skillsCovered: string[];
  reassessmentStatus: ReassessmentStatus;
}

export interface ProgressSummary {
  studentId: string;
  assessmentsCompleted: number;
  previousScore: number | null;
  currentScore: number | null;
  reassessmentStatus: ReassessmentStatus;
}

export interface CsvStudentRow {
  rowNumber: number;
  rollNumber: string;
  fullName: string;
  notes?: string;
  error?: string;
}

export interface CurriculumVersionSummary {
  id: string;
  academic_year: string;
  version: string;
  source_institution: string | null;
  verification_status: string;
}

export interface CurriculumBoard {
  id: string;
  code: string;
  name: string;
  board_type: string;
  country: string;
  state: string | null;
  notes: string | null;
  curriculum_versions: CurriculumVersionSummary[];
}

export interface CurriculumStream {
  id: string;
  code: string;
  name: string;
}

export interface CurriculumGrade {
  id: string;
  grade_number: number;
  name: string;
  requires_stream: boolean;
  available_streams: CurriculumStream[];
}

export interface CurriculumSubject {
  board_subject_id: string;
  subject_id: string;
  code: string;
  name: string;
  name_local: string | null;
  subject_category: string;
  engine_key: string;
  stream_id: string | null;
  stream_name: string | null;
  curriculum_version_id: string;
  academic_year: string;
  coverage_status: string;
  supported_question_types: string[];
}

export interface CurriculumChapter {
  id: string;
  board_subject_id: string;
  chapter_number: number;
  name: string;
  name_local: string | null;
  source_reference: string | null;
  verification_status: string;
}

export interface CurriculumTopic {
  id: string;
  chapter_id: string;
  name: string;
  name_local: string | null;
  verification_status: string;
  skills: string[];
}

export interface CoverageRow {
  board_subject_id: string;
  board_code: string;
  board_name: string;
  academic_year: string;
  grade_number: number;
  grade_name: string;
  stream_name: string | null;
  subject_code: string;
  subject_name: string;
  engine_key: string;
  chapter_count: number;
  topic_count: number;
  verified_learning_outcomes: number;
  template_count: number;
  supported_question_types: string[];
  coverage_status: string;
  source_reference: string | null;
}

export interface GenerationRun {
  id: string;
  assessment_id: string;
  generator_version: string;
  seed: number;
  status: string;
  requested_count: number;
  generated_count: number;
  rejected_count: number;
  stats: Record<string, unknown>;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface QuestionTypeSpec {
  code: string;
  label: string;
  description: string;
  objective: boolean;
  supports_pdf_bubbles: boolean;
  default_options_count: number;
}
