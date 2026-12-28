import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type Context,
  type ReactNode,
} from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { WORKSPACE_KEYS } from "@/context/workspace-keys";
import { runSafeWorkspaceMigration } from "@/lib/workspace-migration";
import {
  bulkImportStudentsApi,
  createAssessmentApi,
  createClassApi,
  createStudentApi,
  deleteAssessmentApi,
  deleteClassApi,
  deleteStudentApi,
  fetchAllStudents,
  fetchAssessments,
  fetchClasses,
  updateAssessmentApi,
  updateClassApi,
  updateStudentApi,
} from "@/services/api";
import type {
  AssessmentDraft,
  AssessmentFormat,
  AssessmentHistoryEvent,
  Classroom,
  DifficultyLevel,
  ProgressSummary,
  ScanSheetItem,
  SkillAllocation,
  SkillInsight,
  Student,
  StudentSkillRecord,
  TeachingRecommendation,
} from "@/types";

export interface CreateClassInput {
  name: string;
  grade: string;
  subject: string;
  section: string;
  academicYear: string;
}

export interface CreateStudentInput {
  classId: string;
  rollNumber: string;
  fullName: string;
  notes?: string;
}

export interface UpdateAssessmentInput {
  title?: string;
  subject?: string;
  topic?: string | null;
  skills?: string[];
  difficulty?: DifficultyLevel;
  questionCount?: number;
  format?: AssessmentFormat;
  instructions?: string;
  skillAllocations?: SkillAllocation[];
}

export interface WorkspaceContextValue {
  // Primary server-backed state
  classes: Classroom[];
  students: Student[];
  assessments: AssessmentDraft[];
  isLoading: boolean;
  isError: boolean;
  errorMessage: string | null;
  retryLoad: () => Promise<void>;

  // Client session scan queue (QR/OMR integration belongs to a later phase)
  scanQueue: ScanSheetItem[];

  // Future backend-populated analytics & recommendations (honest empty arrays)
  skillInsights: SkillInsight[];
  studentSkillRecords: StudentSkillRecord[];
  recommendations: TeachingRecommendation[];
  progressSummaries: ProgressSummary[];
  assessmentHistory: AssessmentHistoryEvent[];

  // Classroom async mutations
  createClass: (input: CreateClassInput) => Promise<Classroom>;
  updateClass: (id: string, patch: Partial<CreateClassInput>) => Promise<Classroom>;
  deleteClass: (id: string) => Promise<void>;

  // Student async mutations
  addStudent: (input: CreateStudentInput) => Promise<Student>;
  bulkAddStudents: (
    classId: string,
    rows: Array<Omit<CreateStudentInput, "classId">>
  ) => Promise<number>;
  updateStudent: (
    id: string,
    patch: Partial<Omit<CreateStudentInput, "classId">>
  ) => Promise<Student>;
  deleteStudent: (id: string) => Promise<void>;

  // Assessment async mutations
  saveAssessmentDraft: (
    input: Omit<AssessmentDraft, "id" | "createdAt" | "updatedAt">
  ) => Promise<AssessmentDraft>;
  updateAssessmentDraft: (
    id: string,
    patch: UpdateAssessmentInput
  ) => Promise<AssessmentDraft>;
  deleteAssessmentDraft: (id: string) => Promise<void>;

  // Scan queue actions (file metadata only — no fake QR/OMR execution)
  addScanSheets: (items: Array<Omit<ScanSheetItem, "id" | "uploadedAt">>) => void;
  assignScanStudentManually: (sheetId: string, studentId: string | null) => void;
  removeScanSheet: (sheetId: string) => void;
  clearScanQueue: () => void;

  // Recommendation actions (ready for future backend items)
  updateRecommendation: (
    id: string,
    patch: Partial<
      Pick<TeachingRecommendation, "title" | "summary" | "teacherNote" | "status">
    >
  ) => void;
}

// Keep a single Context identity across Vite HMR module reloads in development.
const globalScope = globalThis as typeof globalThis & {
  __LEARNLENS_WORKSPACE_CONTEXT__?: Context<WorkspaceContextValue | null>;
};

const WorkspaceContext: Context<WorkspaceContextValue | null> =
  import.meta.hot
    ? (globalScope.__LEARNLENS_WORKSPACE_CONTEXT__ ??=
        createContext<WorkspaceContextValue | null>(null))
    : createContext<WorkspaceContextValue | null>(null);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const { isAuthenticated, user } = useAuth();
  const migrationStartedRef = useRef(false);
  const [migrationReady, setMigrationReady] = useState(false);

  // Reset workspace migration flag when signing out or switching accounts
  useEffect(() => {
    if (!isAuthenticated) {
      migrationStartedRef.current = false;
      setMigrationReady(false);
    }
  }, [isAuthenticated, user?.id]);

  // Run safe, idempotent localStorage -> backend migration once signed in
  useEffect(() => {
    if (!isAuthenticated || migrationStartedRef.current) return;
    migrationStartedRef.current = true;

    void (async () => {
      const outcome = await runSafeWorkspaceMigration();
      if (outcome.status === "migrated" && outcome.message) {
        const importedAny =
          (outcome.summary?.classes_imported ?? 0) +
            (outcome.summary?.students_imported ?? 0) +
            (outcome.summary?.assessments_imported ?? 0) >
          0;
        if (importedAny) {
          showToast({
            variant: "success",
            title: "Your records are safely saved",
            description: outcome.message,
          });
        }
      } else if (outcome.status === "error" && outcome.message) {
        showToast({
          variant: "warning",
          title: "Browser backup preserved",
          description: outcome.message,
          durationMs: 7000,
        });
      }
      setMigrationReady(true);
    })();
  }, [isAuthenticated, showToast]);

  const classesQuery = useQuery({
    queryKey: WORKSPACE_KEYS.classes,
    queryFn: fetchClasses,
    enabled: isAuthenticated && migrationReady,
  });

  const classes = classesQuery.data ?? [];
  const classIdsSignature = classes.map((c) => c.id).join("|");

  const studentsQuery = useQuery({
    queryKey: [...WORKSPACE_KEYS.students, classIdsSignature],
    queryFn: () => fetchAllStudents(classes),
    enabled: isAuthenticated && migrationReady && !classesQuery.isLoading && !classesQuery.isError,
  });

  const assessmentsQuery = useQuery({
    queryKey: WORKSPACE_KEYS.assessments,
    queryFn: () => fetchAssessments(),
    enabled: isAuthenticated && migrationReady,
  });

  const students = studentsQuery.data ?? [];
  const assessments = assessmentsQuery.data ?? [];

  const [scanQueue, setScanQueue] = useState<ScanSheetItem[]>([]);
  const [skillInsights] = useState<SkillInsight[]>([]);
  const [studentSkillRecords] = useState<StudentSkillRecord[]>([]);
  const [recommendations, setRecommendations] = useState<TeachingRecommendation[]>([]);
  const [progressSummaries] = useState<ProgressSummary[]>([]);
  const [assessmentHistory] = useState<AssessmentHistoryEvent[]>([]);

  const invalidateAll = useCallback(async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.classes }),
      queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.students }),
      queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.assessments }),
    ]);
  }, [queryClient]);

  const retryLoad = useCallback(async () => {
    await invalidateAll();
  }, [invalidateAll]);

  const createClassMut = useMutation({
    mutationFn: (input: CreateClassInput) =>
      createClassApi({
        grade: input.grade,
        subject: input.subject,
        section: input.section,
        academicYear: input.academicYear,
        optionalLabel: input.name,
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.classes });
    },
  });

  const updateClassMut = useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: Partial<CreateClassInput> }) =>
      updateClassApi(id, {
        grade: patch.grade,
        subject: patch.subject,
        section: patch.section,
        academicYear: patch.academicYear,
        optionalLabel: patch.name,
      }),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.classes }),
        queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.assessments }),
      ]);
    },
  });

  const deleteClassMut = useMutation({
    mutationFn: (id: string) => deleteClassApi(id),
    onSuccess: async () => {
      await invalidateAll();
    },
  });

  const addStudentMut = useMutation({
    mutationFn: (input: CreateStudentInput) => createStudentApi(input),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.students }),
        queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.classes }),
      ]);
    },
  });

  const bulkStudentsMut = useMutation({
    mutationFn: ({
      classId,
      rows,
    }: {
      classId: string;
      rows: Array<Omit<CreateStudentInput, "classId">>;
    }) => bulkImportStudentsApi(classId, rows),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.students }),
        queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.classes }),
      ]);
    },
  });

  const updateStudentMut = useMutation({
    mutationFn: ({
      id,
      patch,
    }: {
      id: string;
      patch: Partial<Omit<CreateStudentInput, "classId">>;
    }) => updateStudentApi(id, patch),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.students });
    },
  });

  const deleteStudentMut = useMutation({
    mutationFn: (id: string) => deleteStudentApi(id),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.students }),
        queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.classes }),
      ]);
    },
  });

  const createAssessmentMut = useMutation({
    mutationFn: (input: Omit<AssessmentDraft, "id" | "createdAt" | "updatedAt">) =>
      createAssessmentApi({
        classId: input.classId,
        title: input.title,
        subject: input.subject,
        topic: input.topic,
        skills: input.skills,
        difficulty: input.difficulty,
        questionCount: input.questionCount,
        format: input.format,
        instructions: input.instructions,
        skillAllocations: input.skillAllocations,
        status: input.status,
        boardId: input.boardId ?? null,
        curriculumVersionId: input.curriculumVersionId ?? null,
        gradeId: input.gradeId ?? null,
        streamId: input.streamId ?? null,
        subjectId: input.subjectId ?? null,
        chapterId: input.chapterId ?? null,
        topicId: input.topicId ?? null,
        questionTypes: input.questionTypes ?? ["mcq_single"],
        generationSeed: input.generationSeed ?? null,
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.assessments });
    },
  });

  const updateAssessmentMut = useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: UpdateAssessmentInput }) =>
      updateAssessmentApi(id, patch),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.assessments });
    },
  });

  const deleteAssessmentMut = useMutation({
    mutationFn: (id: string) => deleteAssessmentApi(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.assessments });
    },
  });

  const createClass = useCallback(
    (input: CreateClassInput) => createClassMut.mutateAsync(input),
    [createClassMut]
  );

  const updateClass = useCallback(
    (id: string, patch: Partial<CreateClassInput>) =>
      updateClassMut.mutateAsync({ id, patch }),
    [updateClassMut]
  );

  const deleteClass = useCallback(
    (id: string) => deleteClassMut.mutateAsync(id),
    [deleteClassMut]
  );

  const addStudent = useCallback(
    (input: CreateStudentInput) => addStudentMut.mutateAsync(input),
    [addStudentMut]
  );

  const bulkAddStudents = useCallback(
    async (classId: string, rows: Array<Omit<CreateStudentInput, "classId">>) => {
      const result = await bulkStudentsMut.mutateAsync({ classId, rows });
      return result.importedCount;
    },
    [bulkStudentsMut]
  );

  const updateStudent = useCallback(
    (id: string, patch: Partial<Omit<CreateStudentInput, "classId">>) =>
      updateStudentMut.mutateAsync({ id, patch }),
    [updateStudentMut]
  );

  const deleteStudent = useCallback(
    (id: string) => deleteStudentMut.mutateAsync(id),
    [deleteStudentMut]
  );

  const saveAssessmentDraft = useCallback(
    (input: Omit<AssessmentDraft, "id" | "createdAt" | "updatedAt">) =>
      createAssessmentMut.mutateAsync(input),
    [createAssessmentMut]
  );

  const updateAssessmentDraft = useCallback(
    (id: string, patch: UpdateAssessmentInput) =>
      updateAssessmentMut.mutateAsync({ id, patch }),
    [updateAssessmentMut]
  );

  const deleteAssessmentDraft = useCallback(
    (id: string) => deleteAssessmentMut.mutateAsync(id),
    [deleteAssessmentMut]
  );

  const addScanSheets = useCallback(
    (items: Array<Omit<ScanSheetItem, "id" | "uploadedAt">>) => {
      const now = new Date().toISOString();
      const created: ScanSheetItem[] = items.map((item) => ({
        ...item,
        id: `scn-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        uploadedAt: now,
      }));
      setScanQueue((prev) => [...created, ...prev]);
    },
    []
  );

  const assignScanStudentManually = useCallback(
    (sheetId: string, studentId: string | null) => {
      setScanQueue((prev) =>
        prev.map((item) =>
          item.id === sheetId
            ? {
                ...item,
                matchedStudentId: studentId,
                qrStatus: studentId ? "manual" : "pending",
              }
            : item
        )
      );
    },
    []
  );

  const removeScanSheet = useCallback((sheetId: string) => {
    setScanQueue((prev) => {
      const target = prev.find((i) => i.id === sheetId);
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((i) => i.id !== sheetId);
    });
  }, []);

  const clearScanQueue = useCallback(() => {
    setScanQueue((prev) => {
      prev.forEach((item) => {
        if (item.previewUrl) URL.revokeObjectURL(item.previewUrl);
      });
      return [];
    });
  }, []);

  const updateRecommendation = useCallback(
    (
      id: string,
      patch: Partial<
        Pick<TeachingRecommendation, "title" | "summary" | "teacherNote" | "status">
      >
    ) => {
      const now = new Date().toISOString();
      setRecommendations((prev) =>
        prev.map((rec) =>
          rec.id === id ? { ...rec, ...patch, updatedAt: now } : rec
        )
      );
    },
    []
  );

  const isLoading =
    !migrationReady ||
    classesQuery.isLoading ||
    studentsQuery.isLoading ||
    assessmentsQuery.isLoading;

  const isError =
    classesQuery.isError || studentsQuery.isError || assessmentsQuery.isError;

  const rawError =
    classesQuery.error ?? studentsQuery.error ?? assessmentsQuery.error;
  const errorMessage =
    rawError instanceof Error
      ? rawError.message
      : isError
        ? "We couldn't load your workspace right now. Please try again."
        : null;

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      classes,
      students,
      assessments,
      isLoading,
      isError,
      errorMessage,
      retryLoad,
      scanQueue,
      skillInsights,
      studentSkillRecords,
      recommendations,
      progressSummaries,
      assessmentHistory,
      createClass,
      updateClass,
      deleteClass,
      addStudent,
      bulkAddStudents,
      updateStudent,
      deleteStudent,
      saveAssessmentDraft,
      updateAssessmentDraft,
      deleteAssessmentDraft,
      addScanSheets,
      assignScanStudentManually,
      removeScanSheet,
      clearScanQueue,
      updateRecommendation,
    }),
    [
      classes,
      students,
      assessments,
      isLoading,
      isError,
      errorMessage,
      retryLoad,
      scanQueue,
      skillInsights,
      studentSkillRecords,
      recommendations,
      progressSummaries,
      assessmentHistory,
      createClass,
      updateClass,
      deleteClass,
      addStudent,
      bulkAddStudents,
      updateStudent,
      deleteStudent,
      saveAssessmentDraft,
      updateAssessmentDraft,
      deleteAssessmentDraft,
      addScanSheets,
      assignScanStudentManually,
      removeScanSheet,
      clearScanQueue,
      updateRecommendation,
    ]
  );

  return (
    <WorkspaceContext.Provider value={value}>
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace(): WorkspaceContextValue {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) {
    throw new Error("useWorkspace must be used within a WorkspaceProvider.");
  }
  return ctx;
}