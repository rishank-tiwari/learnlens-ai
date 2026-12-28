import { API_V1_BASE, apiRequest } from "@/lib/api-client";
import type {
  AssessmentDraft,
  AssessmentFormat,
  AssessmentStatus,
  Classroom,
  AIProviderStatus,
  DifficultyLevel,
  PersistedQuestion,
  ValidationReport,
  WorksheetIssuance,
  SkillAllocation,
  CoverageRow,
  CurriculumBoard,
  CurriculumChapter,
  CurriculumGrade,
  CurriculumSubject,
  CurriculumTopic,
  GenerationRun,
  QuestionTypeSpec,
  Student,
} from "@/types";

export interface PaginatedResult<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

interface RawClassroom {
  id: string;
  name: string;
  grade: string;
  subject: string;
  section: string;
  academic_year: string;
  optional_label: string | null;
  student_count: number;
  created_at: string;
  updated_at: string;
}

interface RawStudent {
  id: string;
  class_id: string;
  name: string;
  roll_number: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

interface RawAssessment {
  id: string;
  class_id: string;
  class_name: string;
  grade: string;
  title: string;
  subject: string;
  topic?: string | null;
  selected_skills: string[];
  difficulty: DifficultyLevel;
  question_count: number;
  format: AssessmentFormat;
  instructions: string | null;
  skill_allocations: Array<{ skill: string; question_count: number }>;
  status: AssessmentStatus;
  board_id?: string | null;
  curriculum_version_id?: string | null;
  grade_id?: string | null;
  stream_id?: string | null;
  subject_id?: string | null;
  chapter_id?: string | null;
  topic_id?: string | null;
  question_types?: string[];
  bloom_distribution?: Record<string, number>;
  generation_seed?: number | null;
  generated_question_count?: number;
  issued_worksheet_count?: number;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceImportResult {
  classes_imported: number;
  classes_skipped: number;
  students_imported: number;
  students_skipped: number;
  assessments_imported: number;
  assessments_skipped: number;
  warnings: string[];
}

function mapClassroom(raw: RawClassroom): Classroom {
  return {
    id: raw.id,
    name: raw.name,
    grade: raw.grade,
    subject: raw.subject,
    section: raw.section,
    academicYear: raw.academic_year,
    optionalLabel: raw.optional_label ?? undefined,
    studentCount: raw.student_count,
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
  };
}

function mapStudent(raw: RawStudent): Student {
  return {
    id: raw.id,
    classId: raw.class_id,
    rollNumber: raw.roll_number,
    fullName: raw.name,
    notes: raw.notes ?? undefined,
    createdAt: raw.created_at,
  };
}

function mapAssessment(raw: RawAssessment): AssessmentDraft {
  return {
    id: raw.id,
    title: raw.title,
    classId: raw.class_id,
    className: raw.class_name,
    grade: raw.grade,
    subject: raw.subject,
    topic: raw.topic ?? undefined,
    skills: raw.selected_skills,
    difficulty: raw.difficulty,
    questionCount: raw.question_count,
    format: raw.format,
    instructions: raw.instructions ?? undefined,
    skillAllocations: raw.skill_allocations.map((entry) => ({
      skill: entry.skill,
      questionCount: entry.question_count,
    })),
    status: raw.status,
    boardId: raw.board_id ?? null,
    curriculumVersionId: raw.curriculum_version_id ?? null,
    gradeId: raw.grade_id ?? null,
    streamId: raw.stream_id ?? null,
    subjectId: raw.subject_id ?? null,
    chapterId: raw.chapter_id ?? null,
    topicId: raw.topic_id ?? null,
    questionTypes: raw.question_types ?? ["mcq_single"],
    bloomDistribution: raw.bloom_distribution ?? {},
    generationSeed: raw.generation_seed ?? null,
    generatedQuestionCount: raw.generated_question_count ?? 0,
    issuedWorksheetCount: raw.issued_worksheet_count ?? 0,
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
  };
}

// --- Classes ---
export async function fetchClasses(): Promise<Classroom[]> {
  const result = await apiRequest<PaginatedResult<RawClassroom>>(
    "/classes?limit=200"
  );
  return result.items.map(mapClassroom);
}

export async function createClassApi(input: {
  grade: string;
  subject: string;
  section: string;
  academicYear: string;
  optionalLabel?: string;
}): Promise<Classroom> {
  const raw = await apiRequest<RawClassroom>("/classes", {
    method: "POST",
    body: JSON.stringify({
      grade: input.grade,
      subject: input.subject,
      section: input.section,
      academic_year: input.academicYear,
      optional_label: input.optionalLabel ?? null,
    }),
  });
  return mapClassroom(raw);
}

export async function updateClassApi(
  id: string,
  patch: Partial<{
    grade: string;
    subject: string;
  topic?: string | null;
    section: string;
    academicYear: string;
    optionalLabel?: string;
  }>
): Promise<Classroom> {
  const body: Record<string, unknown> = {};
  if (patch.grade !== undefined) body.grade = patch.grade;
  if (patch.subject !== undefined) body.subject = patch.subject;
  if (patch.topic !== undefined) body.topic = patch.topic || null;
  if (patch.section !== undefined) body.section = patch.section;
  if (patch.academicYear !== undefined) body.academic_year = patch.academicYear;
  if (patch.optionalLabel !== undefined) {
    body.optional_label = patch.optionalLabel || null;
  }

  const raw = await apiRequest<RawClassroom>(`/classes/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  return mapClassroom(raw);
}

export async function deleteClassApi(id: string): Promise<void> {
  await apiRequest<void>(`/classes/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

// --- Students ---
export async function fetchClassStudents(classId: string): Promise<Student[]> {
  const result = await apiRequest<PaginatedResult<RawStudent>>(
    `/classes/${encodeURIComponent(classId)}/students?limit=500`
  );
  return result.items.map(mapStudent);
}

export async function fetchAllStudents(classes: Classroom[]): Promise<Student[]> {
  if (classes.length === 0) return [];
  const lists = await Promise.all(classes.map((cls) => fetchClassStudents(cls.id)));
  return lists.flat();
}

export async function createStudentApi(input: {
  classId: string;
  rollNumber: string;
  fullName: string;
  notes?: string;
}): Promise<Student> {
  const raw = await apiRequest<RawStudent>(
    `/classes/${encodeURIComponent(input.classId)}/students`,
    {
      method: "POST",
      body: JSON.stringify({
        name: input.fullName,
        roll_number: input.rollNumber,
        notes: input.notes ?? null,
      }),
    }
  );
  return mapStudent(raw);
}

export async function updateStudentApi(
  id: string,
  patch: Partial<{ rollNumber: string; fullName: string; notes?: string }>
): Promise<Student> {
  const body: Record<string, unknown> = {};
  if (patch.fullName !== undefined) body.name = patch.fullName;
  if (patch.rollNumber !== undefined) body.roll_number = patch.rollNumber;
  if (patch.notes !== undefined) body.notes = patch.notes || null;

  const raw = await apiRequest<RawStudent>(`/students/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  return mapStudent(raw);
}

export async function deleteStudentApi(id: string): Promise<void> {
  await apiRequest<void>(`/students/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

export async function bulkImportStudentsApi(
  classId: string,
  rows: Array<{ rollNumber: string; fullName: string; notes?: string }>
): Promise<{ importedCount: number; items: Student[] }> {
  const raw = await apiRequest<{
    imported_count: number;
    items: RawStudent[];
  }>(`/classes/${encodeURIComponent(classId)}/students/bulk`, {
    method: "POST",
    body: JSON.stringify({
      students: rows.map((row) => ({
        name: row.fullName,
        roll_number: row.rollNumber,
        notes: row.notes ?? null,
      })),
    }),
  });
  return {
    importedCount: raw.imported_count,
    items: raw.items.map(mapStudent),
  };
}

// --- Assessments ---
export async function fetchAssessments(classId?: string): Promise<AssessmentDraft[]> {
  const params = new URLSearchParams({ limit: "200" });
  if (classId && classId !== "all") params.set("class_id", classId);
  const result = await apiRequest<PaginatedResult<RawAssessment>>(
    `/assessments?${params.toString()}`
  );
  return result.items.map(mapAssessment);
}

export async function createAssessmentApi(input: {
  classId: string;
  title: string;
  subject: string;
  skills: string[];
  difficulty: DifficultyLevel;
  questionCount: number;
  format: AssessmentFormat;
  instructions?: string;
  skillAllocations: SkillAllocation[];
  topic?: string;
  status?: AssessmentStatus;
  boardId?: string | null;
  curriculumVersionId?: string | null;
  gradeId?: string | null;
  streamId?: string | null;
  subjectId?: string | null;
  chapterId?: string | null;
  topicId?: string | null;
  questionTypes?: string[];
  generationSeed?: number | null;
}): Promise<AssessmentDraft> {
  const raw = await apiRequest<RawAssessment>("/assessments", {
    method: "POST",
    body: JSON.stringify({
      class_id: input.classId,
      title: input.title,
      subject: input.subject,
      topic: input.topic ?? null,
      selected_skills: input.skills,
      difficulty: input.difficulty,
      question_count: input.questionCount,
      format: input.format,
      instructions: input.instructions ?? null,
      skill_allocations: input.skillAllocations.map((alloc) => ({
        skill: alloc.skill,
        question_count: alloc.questionCount,
      })),
      status: input.status ?? "draft_blueprint",
      board_id: input.boardId ?? null,
      curriculum_version_id: input.curriculumVersionId ?? null,
      grade_id: input.gradeId ?? null,
      stream_id: input.streamId ?? null,
      subject_id: input.subjectId ?? null,
      chapter_id: input.chapterId ?? null,
      topic_id: input.topicId ?? null,
      question_types: input.questionTypes ?? ["mcq_single"],
      generation_seed: input.generationSeed ?? null,
    }),
  });
  return mapAssessment(raw);
}

export async function updateAssessmentApi(
  id: string,
  patch: Partial<{
    title: string;
    subject: string;
  topic?: string | null;
    skills: string[];
    difficulty: DifficultyLevel;
    questionCount: number;
    format: AssessmentFormat;
    instructions?: string;
    skillAllocations: SkillAllocation[];
    status: AssessmentStatus;
  generated_question_count?: number;
  issued_worksheet_count?: number;
  }>
): Promise<AssessmentDraft> {
  const body: Record<string, unknown> = {};
  if (patch.title !== undefined) body.title = patch.title;
  if (patch.subject !== undefined) body.subject = patch.subject;
  if (patch.skills !== undefined) body.selected_skills = patch.skills;
  if (patch.difficulty !== undefined) body.difficulty = patch.difficulty;
  if (patch.questionCount !== undefined) body.question_count = patch.questionCount;
  if (patch.format !== undefined) body.format = patch.format;
  if (patch.instructions !== undefined) body.instructions = patch.instructions || null;
  if (patch.skillAllocations !== undefined) {
    body.skill_allocations = patch.skillAllocations.map((alloc) => ({
      skill: alloc.skill,
      question_count: alloc.questionCount,
    }));
  }
  if (patch.status !== undefined) body.status = patch.status;

  const raw = await apiRequest<RawAssessment>(
    `/assessments/${encodeURIComponent(id)}`,
    {
      method: "PATCH",
      body: JSON.stringify(body),
    }
  );
  return mapAssessment(raw);
}

export async function deleteAssessmentApi(id: string): Promise<void> {
  await apiRequest<void>(`/assessments/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

// --- Safe idempotent localStorage migration ---
export async function importWorkspaceApi(payload: {
  classes: unknown[];
  students: unknown[];
  assessments: unknown[];
}): Promise<WorkspaceImportResult> {
  return apiRequest<WorkspaceImportResult>("/workspace/import", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
// --- Phase 4: AI Question Generation, Validation, Approval & Printable PDFs ---
interface RawQuestion {
  id: string;
  assessment_id: string;
  question_order: number;
  question_type?: string;
  question_text: string;
  options: Record<string, string>;
  correct_option: string;
  explanation: string;
  skill: string;
  difficulty: DifficultyLevel;
  cognitive_level?: string;
  misconception_mappings: Record<string, string>;
  answer_data?: Record<string, unknown> | null;
  provenance?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

interface RawValidationReport {
  is_valid: boolean;
  total_questions: number;
  expected_count: number;
  skill_counts: Record<string, number>;
  issues: Array<{
    code: string;
    severity: "error" | "warning";
    message: string;
    question_order?: number | null;
    question_id?: string | null;
  }>;
}

interface RawWorksheetIssuance {
  id: string;
  assessment_id: string;
  student_id: string;
  student_name: string;
  roll_number: string;
  qr_token: string;
  status: string;
  issued_at: string;
}

function mapQuestion(raw: RawQuestion): PersistedQuestion {
  return {
    id: raw.id,
    assessmentId: raw.assessment_id,
    questionOrder: raw.question_order,
    questionType: raw.question_type ?? "mcq_single",
    questionText: raw.question_text,
    options: raw.options,
    correctOption: raw.correct_option,
    explanation: raw.explanation,
    skill: raw.skill,
    difficulty: raw.difficulty,
    cognitiveLevel: raw.cognitive_level ?? "understanding",
    misconceptionMappings: raw.misconception_mappings,
    answerData: raw.answer_data ?? null,
    provenance: raw.provenance ?? null,
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
  };
}

function mapValidation(raw: RawValidationReport): ValidationReport {
  return {
    isValid: raw.is_valid,
    totalQuestions: raw.total_questions,
    expectedCount: raw.expected_count,
    skillCounts: raw.skill_counts,
    issues: raw.issues.map((issue) => ({
      code: issue.code,
      severity: issue.severity,
      message: issue.message,
      questionOrder: issue.question_order,
      questionId: issue.question_id,
    })),
  };
}

function mapIssuance(raw: RawWorksheetIssuance): WorksheetIssuance {
  return {
    id: raw.id,
    assessmentId: raw.assessment_id,
    studentId: raw.student_id,
    studentName: raw.student_name,
    rollNumber: raw.roll_number,
    qrToken: raw.qr_token,
    status: raw.status,
    issuedAt: raw.issued_at,
  };
}

export async function fetchAiProviderStatus(): Promise<AIProviderStatus> {
  const raw = await apiRequest<{
    configured: boolean;
    provider: string | null;
    model: string | null;
    required_env_vars: string[];
    message: string;
  }>("/assessments/generator-status");
  return {
    configured: raw.configured,
    provider: raw.provider,
    model: raw.model,
    requiredEnvVars: raw.required_env_vars,
    message: raw.message,
  };
}

export async function fetchAssessmentQuestions(
  assessmentId: string
): Promise<PersistedQuestion[]> {
  const rows = await apiRequest<RawQuestion[]>(
    `/assessments/${encodeURIComponent(assessmentId)}/questions`
  );
  return rows.map(mapQuestion);
}

export async function generateQuestionsApi(
  assessmentId: string,
  payload?: {
    topic?: string;
    replaceExisting?: boolean;
    seed?: number | null;
    allowReuse?: boolean;
    questionTypes?: string[];
  }
): Promise<{
  status: AssessmentStatus;
  questions: PersistedQuestion[];
  validation: ValidationReport;
  generationStats?: {
    seed: number;
    requestedCount: number;
    generatedCount: number;
    rejectedCount: number;
    duplicatesSkipped: number;
    exhausted: boolean;
    exhaustionNote?: string | null;
  } | null;
}> {
  const raw = await apiRequest<{
    assessment_id: string;
    status: AssessmentStatus;
    questions: RawQuestion[];
    validation: RawValidationReport;
    generation_stats?: {
      seed: number;
      requested_count: number;
      generated_count: number;
      rejected_count: number;
      duplicates_skipped: number;
      exhausted: boolean;
      exhaustion_note?: string | null;
    } | null;
  }>(`/assessments/${encodeURIComponent(assessmentId)}/generate-questions`, {
    method: "POST",
    timeoutMs: 30_000,
    body: JSON.stringify({
      topic: payload?.topic ?? null,
      replace_existing: payload?.replaceExisting ?? true,
      seed: payload?.seed ?? null,
      allow_reuse: payload?.allowReuse ?? false,
      question_types: payload?.questionTypes ?? null,
    }),
  });
  const gs = raw.generation_stats;
  return {
    status: raw.status,
    questions: raw.questions.map(mapQuestion),
    validation: mapValidation(raw.validation),
    generationStats: gs
      ? {
          seed: gs.seed,
          requestedCount: gs.requested_count,
          generatedCount: gs.generated_count,
          rejectedCount: gs.rejected_count,
          duplicatesSkipped: gs.duplicates_skipped,
          exhausted: gs.exhausted,
          exhaustionNote: gs.exhaustion_note ?? null,
        }
      : null,
  };
}

export async function updateQuestionApi(
  assessmentId: string,
  questionId: string,
  patch: Partial<{
    questionText: string;
    options: Record<string, string>;
    correctOption: string;
    explanation: string;
    skill: string;
    difficulty: DifficultyLevel;
    misconceptionMappings: Record<string, string>;
    answerData?: Record<string, unknown>;
  }>
): Promise<{ question: PersistedQuestion; validation: ValidationReport }> {
  const body: Record<string, unknown> = {};
  if (patch.questionText !== undefined) body.question_text = patch.questionText;
  if (patch.options !== undefined) body.options = patch.options;
  if (patch.correctOption !== undefined) body.correct_option = patch.correctOption;
  if (patch.explanation !== undefined) body.explanation = patch.explanation;
  if (patch.skill !== undefined) body.skill = patch.skill;
  if (patch.difficulty !== undefined) body.difficulty = patch.difficulty;
  if (patch.misconceptionMappings !== undefined) {
    body.misconception_mappings = patch.misconceptionMappings;
  }
  if (patch.answerData !== undefined) {
    body.answer_data = patch.answerData;
  }
  const raw = await apiRequest<{
    question: RawQuestion;
    validation: RawValidationReport;
  }>(
    `/assessments/${encodeURIComponent(assessmentId)}/questions/${encodeURIComponent(questionId)}`,
    { method: "PATCH", body: JSON.stringify(body) }
  );
  return {
    question: mapQuestion(raw.question),
    validation: mapValidation(raw.validation),
  };
}

export async function regenerateQuestionApi(
  assessmentId: string,
  questionId: string
): Promise<{ question: PersistedQuestion; validation: ValidationReport }> {
  const raw = await apiRequest<{
    question: RawQuestion;
    validation: RawValidationReport;
  }>(
    `/assessments/${encodeURIComponent(assessmentId)}/questions/${encodeURIComponent(questionId)}/regenerate`,
    { method: "POST", timeoutMs: 65_000 }
  );
  return {
    question: mapQuestion(raw.question),
    validation: mapValidation(raw.validation),
  };
}

export async function deleteQuestionApi(
  assessmentId: string,
  questionId: string
): Promise<ValidationReport> {
  const raw = await apiRequest<RawValidationReport>(
    `/assessments/${encodeURIComponent(assessmentId)}/questions/${encodeURIComponent(questionId)}`,
    { method: "DELETE" }
  );
  return mapValidation(raw);
}

export async function validateAssessmentApi(
  assessmentId: string
): Promise<ValidationReport> {
  const raw = await apiRequest<RawValidationReport>(
    `/assessments/${encodeURIComponent(assessmentId)}/validate`,
    { method: "POST" }
  );
  return mapValidation(raw);
}

export async function approveAssessmentApi(
  assessmentId: string
): Promise<AssessmentDraft> {
  const raw = await apiRequest<RawAssessment>(
    `/assessments/${encodeURIComponent(assessmentId)}/approve`,
    { method: "POST" }
  );
  return mapAssessment(raw);
}

export async function fetchWorksheetsApi(
  assessmentId: string
): Promise<WorksheetIssuance[]> {
  const rows = await apiRequest<RawWorksheetIssuance[]>(
    `/assessments/${encodeURIComponent(assessmentId)}/worksheets`
  );
  return rows.map(mapIssuance);
}

export async function issueWorksheetsApi(
  assessmentId: string
): Promise<{
  status: AssessmentStatus;
  issuedNewCount: number;
  totalWorksheets: number;
  worksheets: WorksheetIssuance[];
}> {
  const raw = await apiRequest<{
    assessment_id: string;
    status: AssessmentStatus;
    issued_new_count: number;
    total_worksheets: number;
    worksheets: RawWorksheetIssuance[];
  }>(`/assessments/${encodeURIComponent(assessmentId)}/worksheets/issue`, {
    method: "POST",
  });
  return {
    status: raw.status,
    issuedNewCount: raw.issued_new_count,
    totalWorksheets: raw.total_worksheets,
    worksheets: raw.worksheets.map(mapIssuance),
  };
}

export function getClassWorksheetsPdfUrl(assessmentId: string): string {
  return `${API_V1_BASE}/assessments/${encodeURIComponent(assessmentId)}/worksheets/pdf`;
}

export function getStudentWorksheetPdfUrl(
  assessmentId: string,
  studentId: string
): string {
  return `${API_V1_BASE}/assessments/${encodeURIComponent(assessmentId)}/worksheets/${encodeURIComponent(studentId)}/pdf`;
}

export function getAnswerKeyPdfUrl(assessmentId: string): string {
  return `${API_V1_BASE}/assessments/${encodeURIComponent(assessmentId)}/answer-key/pdf`;
}

// --- Multi-Board Curriculum & Generation History APIs ---
export async function fetchCurriculumBoards(): Promise<CurriculumBoard[]> {
  return apiRequest<CurriculumBoard[]>("/curriculum/boards");
}

export async function fetchBoardGrades(boardId: string): Promise<CurriculumGrade[]> {
  return apiRequest<CurriculumGrade[]>(`/curriculum/boards/${encodeURIComponent(boardId)}/grades`);
}

export async function fetchBoardGradeSubjects(
  boardId: string,
  gradeId: string,
  params?: { streamId?: string | null; academicYear?: string | null }
): Promise<CurriculumSubject[]> {
  const qs = new URLSearchParams();
  if (params?.streamId) qs.set("stream_id", params.streamId);
  if (params?.academicYear) qs.set("academic_year", params.academicYear);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<CurriculumSubject[]>(
    `/curriculum/boards/${encodeURIComponent(boardId)}/grades/${encodeURIComponent(gradeId)}/subjects${suffix}`
  );
}

export async function fetchSubjectChapters(
  subjectId: string,
  params?: { boardId?: string | null; gradeId?: string | null; streamId?: string | null }
): Promise<CurriculumChapter[]> {
  const qs = new URLSearchParams();
  if (params?.boardId) qs.set("board_id", params.boardId);
  if (params?.gradeId) qs.set("grade_id", params.gradeId);
  if (params?.streamId) qs.set("stream_id", params.streamId);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<CurriculumChapter[]>(
    `/curriculum/subjects/${encodeURIComponent(subjectId)}/chapters${suffix}`
  );
}

export async function fetchChapterTopics(chapterId: string): Promise<CurriculumTopic[]> {
  return apiRequest<CurriculumTopic[]>(`/curriculum/chapters/${encodeURIComponent(chapterId)}/topics`);
}

export async function fetchCurriculumCoverage(params?: {
  boardCode?: string;
  gradeNumber?: number;
}): Promise<CoverageRow[]> {
  const qs = new URLSearchParams();
  if (params?.boardCode) qs.set("board_code", params.boardCode);
  if (params?.gradeNumber !== undefined) qs.set("grade_number", String(params.gradeNumber));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<CoverageRow[]>(`/curriculum/coverage${suffix}`);
}

export async function fetchQuestionTypes(): Promise<QuestionTypeSpec[]> {
  return apiRequest<QuestionTypeSpec[]>("/curriculum/question-types");
}

export async function fetchGenerationHistory(assessmentId: string): Promise<GenerationRun[]> {
  return apiRequest<GenerationRun[]>(
    `/assessments/${encodeURIComponent(assessmentId)}/generation-history`
  );
}

export interface OfficialSourceRecord {
  id: string;
  board_code: string;
  institution: string;
  document_title: string;
  source_url: string;
  academic_year: string;
  grade_range: string;
  subject_code: string | null;
  document_type: string;
  local_file_path: string | null;
  sha256_checksum: string | null;
  verification_status: string;
  verified_by: string | null;
  verified_at: string | null;
  publication_year?: string | null;
  curriculum_version?: string | null;
  language?: string | null;
  last_checked_at?: string | null;
  notes: string | null;
}

export interface VerificationBreakdown {
  board_code: string;
  grade_number: number | null;
  chapters: Record<string, number>;
  topics: Record<string, number>;
  learning_outcomes: Record<string, number>;
  pending_human_reviews: number;
}

export async function fetchOfficialSources(boardCode?: string): Promise<OfficialSourceRecord[]> {
  const qs = boardCode ? `?board_code=${encodeURIComponent(boardCode)}` : "";
  return apiRequest<OfficialSourceRecord[]>(`/curriculum/sources${qs}`);
}

export async function fetchVerificationBreakdown(params?: {
  boardCode?: string;
  gradeNumber?: number;
}): Promise<VerificationBreakdown> {
  const qs = new URLSearchParams();
  if (params?.boardCode) qs.set("board_code", params.boardCode);
  if (params?.gradeNumber !== undefined) qs.set("grade_number", String(params.gradeNumber));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<VerificationBreakdown>(`/curriculum/verification-breakdown${suffix}`);
}

export interface QrVerificationResult {
  valid: boolean;
  qr_token: string;
  issuance_id: string;
  status: string;
  issued_at: string;
  assessment_id: string;
  assessment_title: string;
  assessment_status: string;
  subject: string;
  question_count: number;
  class_id: string;
  class_name: string;
  grade: string;
  academic_year: string;
  student_id: string;
  student_name: string;
  roll_number: string;
  pii_in_qr_token: boolean;
}

export async function verifyWorksheetQrApi(qrToken: string): Promise<QrVerificationResult> {
  return apiRequest<QrVerificationResult>(
    `/worksheets/verify-qr/${encodeURIComponent(qrToken.trim())}`
  );
}

// --- OMR Answer Sheet PDFs & Scan / Evaluate APIs ---
export function getClassOmrSheetsPdfUrl(assessmentId: string): string {
  return `${API_V1_BASE}/assessments/${encodeURIComponent(assessmentId)}/omr-sheet/pdf`;
}

export function getStudentOmrSheetPdfUrl(assessmentId: string, studentId: string): string {
  return `${API_V1_BASE}/assessments/${encodeURIComponent(assessmentId)}/omr-sheet/${encodeURIComponent(studentId)}/pdf`;
}

export function getScanReportPdfUrl(scanId: string): string {
  return `${API_V1_BASE}/worksheets/scans/${encodeURIComponent(scanId)}/report/pdf`;
}

export interface OmrDetectionItem {
  question_id: string;
  question_order: number;
  skill: string;
  detected_option: string | null;
  final_option: string | null;
  status: "marked" | "blank" | "multiple_marked" | "low_confidence";
  confidence: number;
  needs_review: boolean;
  bubble_scores: Record<string, number>;
  marked_options: string[];
  teacher_corrected: boolean;
  corrected_at: string | null;
}

export interface OmrQuestionResult {
  question_id: string;
  question_order: number;
  skill: string;
  final_option: string | null;
  correct_option: string;
  outcome: "correct" | "incorrect" | "blank" | "needs_review";
  marks_awarded: number;
}

export interface OmrEvaluationSummary {
  eligible_mcq_count: number;
  skipped_non_mcq_count: number;
  correct_count: number;
  incorrect_count: number;
  blank_count: number;
  review_pending_count: number;
  total_marks: number;
  max_marks: number;
  percentage: number;
  question_results: OmrQuestionResult[];
}

export interface OmrScanRecord {
  id: string;
  issuance_id: string;
  qr_token_preview: string;
  assessment_id: string;
  assessment_title: string;
  class_id: string;
  class_name: string;
  student_id: string;
  student_name: string;
  roll_number: string;
  image_sha256: string;
  status: "needs_review" | "ready_to_confirm" | "confirmed" | "failed";
  alignment_status: string;
  quality_metrics: {
    format?: string;
    original_width?: number;
    original_height?: number;
    brightness?: number;
    contrast?: number;
    blur_score?: number;
    rotation_applied_deg?: number;
    elapsed_ms?: number;
    warnings?: string[];
  };
  detections: OmrDetectionItem[];
  evaluation: OmrEvaluationSummary;
  review_required_count: number;
  confirmed_at: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export async function uploadOmrScanApi(file: File): Promise<OmrScanRecord> {
  const form = new FormData();
  form.append("file", file, file.name);
  return apiRequest<OmrScanRecord>("/worksheets/scan-omr", {
    method: "POST",
    body: form,
    timeoutMs: 45_000,
  });
}

export async function fetchOmrScansApi(assessmentId?: string): Promise<OmrScanRecord[]> {
  const qs = assessmentId ? `?assessment_id=${encodeURIComponent(assessmentId)}` : "";
  return apiRequest<OmrScanRecord[]>(`/worksheets/scans${qs}`);
}

export async function applyOmrCorrectionsApi(
  scanId: string,
  corrections: Array<{ question_id: string; selected_option: "A" | "B" | "C" | "D" | null }>,
  notes?: string
): Promise<OmrScanRecord> {
  return apiRequest<OmrScanRecord>(`/worksheets/scans/${encodeURIComponent(scanId)}/corrections`, {
    method: "PATCH",
    body: JSON.stringify({ corrections, notes: notes ?? null }),
  });
}

export async function confirmOmrScanApi(scanId: string, notes?: string): Promise<OmrScanRecord> {
  return apiRequest<OmrScanRecord>(`/worksheets/scans/${encodeURIComponent(scanId)}/confirm`, {
    method: "POST",
    body: JSON.stringify({ notes: notes ?? null }),
  });
}

export async function deleteOmrScanApi(scanId: string): Promise<void> {
  return apiRequest<void>(`/worksheets/scans/${encodeURIComponent(scanId)}`, {
    method: "DELETE",
  });
}

export interface BoardCoverageSummary {
  board_id: string;
  board_code: string;
  board_name: string;
  board_type: string;
  total_chapters: number;
  verified_chapters: number;
  imported_chapters: number;
  in_progress_chapters: number;
  outdated_chapters: number;
  not_available_chapters: number;
  verified_pct: number;
  verified_topics: number;
  verified_learning_outcomes: number;
  official_source_count: number;
  verified_source_count: number;
  missing_verified_sources: boolean;
  curriculum_versions: Array<{
    academic_year: string;
    version: string;
    verification_status: string;
  }>;
}

export async function fetchBoardCoverageSummary(): Promise<BoardCoverageSummary[]> {
  return apiRequest<BoardCoverageSummary[]>("/curriculum/board-summary");
}
