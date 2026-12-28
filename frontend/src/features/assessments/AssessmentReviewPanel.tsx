import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileText,
  KeyRound,
  Pencil,
  Printer,
  QrCode,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  ConfirmationDialog,
  DataTable,
  EmptyState,
  FormField,
  Input,
  LoadingState,
  StatusBadge,
  useToast,
  type DataTableColumn,
} from "@/components/ui";
import { WORKSPACE_KEYS } from "@/context/workspace-keys";
import { cn } from "@/lib/cn";
import { AssessmentStatusBadge } from "@/features/assessments/AssessmentStatusBadge";
import { QuestionEditorModal } from "@/features/assessments/QuestionEditorModal";
import {
  approveAssessmentApi,
  deleteQuestionApi,
  fetchAiProviderStatus,
  fetchAssessmentQuestions,
  fetchGenerationHistory,
  fetchWorksheetsApi,
  generateQuestionsApi,
  getAnswerKeyPdfUrl,
  getClassOmrSheetsPdfUrl,
  getClassWorksheetsPdfUrl,
  getStudentOmrSheetPdfUrl,
  getStudentWorksheetPdfUrl,
  issueWorksheetsApi,
  regenerateQuestionApi,
  updateQuestionApi,
  validateAssessmentApi,
  verifyWorksheetQrApi,
  type QrVerificationResult,
} from "@/services/api";
import type {
  AssessmentDraft,
  OptionKey,
  PersistedQuestion,
  WorksheetIssuance,
} from "@/types";

type ReviewTab = "questions" | "answer_key" | "worksheets";

const OPTION_KEYS: OptionKey[] = ["A", "B", "C", "D"];

export interface AssessmentReviewPanelProps {
  assessment: AssessmentDraft;
  onStatusChanged: () => void;
}

export function AssessmentReviewPanel({
  assessment,
  onStatusChanged,
}: AssessmentReviewPanelProps) {
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const [tab, setTab] = useState<ReviewTab>("questions");
  const [topicInput, setTopicInput] = useState(assessment.topic ?? "");
  const [generating, setGenerating] = useState(false);
  const [validating, setValidating] = useState(false);
  const [approving, setApproving] = useState(false);
  const [issuing, setIssuing] = useState(false);
  const [regenId, setRegenId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [seedInput, setSeedInput] = useState("");
  const [allowReuse, setAllowReuse] = useState(false);
  const [lastExhaustionNote, setLastExhaustionNote] = useState<string | null>(null);
  const [qrLookupInput, setQrLookupInput] = useState("");
  const [qrLookupBusy, setQrLookupBusy] = useState(false);
  const [qrLookupResult, setQrLookupResult] = useState<QrVerificationResult | null>(null);
  const [qrLookupError, setQrLookupError] = useState<string | null>(null);

  const [editingQuestion, setEditingQuestion] =
    useState<PersistedQuestion | null>(null);
  const [deletingQuestion, setDeletingQuestion] =
    useState<PersistedQuestion | null>(null);
  const [deletingBusy, setDeletingBusy] = useState(false);

  const aiStatusQuery = useQuery({
    queryKey: ["assessments", "ai-status"],
    queryFn: fetchAiProviderStatus,
    staleTime: 60_000,
  });

  const questionsQuery = useQuery({
    queryKey: ["assessments", assessment.id, "questions"],
    queryFn: () => fetchAssessmentQuestions(assessment.id),
  });

  const validationQuery = useQuery({
    queryKey: ["assessments", assessment.id, "validation"],
    queryFn: () => validateAssessmentApi(assessment.id),
    enabled: (questionsQuery.data?.length ?? 0) > 0,
  });

  const worksheetsQuery = useQuery({
    queryKey: ["assessments", assessment.id, "worksheets"],
    queryFn: () => fetchWorksheetsApi(assessment.id),
  });

  const historyQuery = useQuery({
    queryKey: ["assessments", assessment.id, "history"],
    queryFn: () => fetchGenerationHistory(assessment.id),
  });

  const questions = questionsQuery.data ?? [];
  const validation = validationQuery.data;
  const worksheets = worksheetsQuery.data ?? [];
  const aiStatus = aiStatusQuery.data;

  const isApprovedOrPrintable =
    assessment.status === "approved" ||
    assessment.status === "ready_to_print" ||
    assessment.status === "scanning" ||
    assessment.status === "completed";

  const refreshAll = async () => {
    await Promise.all([
      queryClient.invalidateQueries({
        queryKey: ["assessments", assessment.id, "questions"],
      }),
      queryClient.invalidateQueries({
        queryKey: ["assessments", assessment.id, "validation"],
      }),
      queryClient.invalidateQueries({
        queryKey: ["assessments", assessment.id, "worksheets"],
      }),
      queryClient.invalidateQueries({
        queryKey: ["assessments", assessment.id, "history"],
      }),
      queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.assessments }),
    ]);
    onStatusChanged();
  };

  const handleGenerate = async () => {
    setActionError(null);
    setGenerating(true);
    try {
      const parsedSeed = seedInput.trim() && /^\d+$/.test(seedInput.trim()) ? Number(seedInput.trim()) : null;
      const result = await generateQuestionsApi(assessment.id, {
        topic: topicInput.trim() || undefined,
        replaceExisting: true,
        seed: parsedSeed,
        allowReuse,
      });
      setLastExhaustionNote(result.generationStats?.exhaustionNote ?? null);
      await refreshAll();
      showToast({
        variant: result.validation.isValid ? "success" : "warning",
        title: result.validation.isValid
          ? `${result.questions.length} questions generated`
          : "Questions generated — review needed",
        description: result.validation.isValid
          ? "Review each question and approve when you are ready to print."
          : "Please resolve the highlighted checks before approving.",
      });
    } catch (error) {
      setActionError(
        error instanceof Error
          ? error.message
          : "We couldn't generate questions right now. Your settings are safe."
      );
    } finally {
      setGenerating(false);
    }
  };

  const handleValidate = async () => {
    setActionError(null);
    setValidating(true);
    try {
      const report = await validateAssessmentApi(assessment.id);
      await refreshAll();
      showToast({
        variant: report.isValid ? "success" : "warning",
        title: report.isValid ? "All checks passed" : "Issues found",
        description: report.isValid
          ? "This assessment is ready for your approval."
          : "Review the flagged items below and make any edits needed.",
      });
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Could not run validation."
      );
    } finally {
      setValidating(false);
    }
  };

  const handleApprove = async () => {
    setActionError(null);
    setApproving(true);
    try {
      await approveAssessmentApi(assessment.id);
      await refreshAll();
      showToast({
        variant: "success",
        title: "Assessment approved",
        description: "You can now issue QR worksheets and download printable PDFs.",
      });
      setTab("worksheets");
    } catch (error) {
      setActionError(
        error instanceof Error
          ? error.message
          : "Please resolve all validation errors before approving."
      );
    } finally {
      setApproving(false);
    }
  };

  const handleRegenerateSingle = async (questionId: string) => {
    setActionError(null);
    setRegenId(questionId);
    try {
      await regenerateQuestionApi(assessment.id, questionId);
      await refreshAll();
      showToast({
        variant: "success",
        title: "Question regenerated",
        description: "Review the updated question before approving.",
      });
    } catch (error) {
      setActionError(
        error instanceof Error
          ? error.message
          : "Could not regenerate this question right now."
      );
    } finally {
      setRegenId(null);
    }
  };

  const handleSaveQuestionEdit = async (
    questionId: string,
    patch: Parameters<typeof updateQuestionApi>[2]
  ) => {
    await updateQuestionApi(assessment.id, questionId, patch);
    await refreshAll();
    showToast({
      variant: "success",
      title: "Question updated",
      description: "Validation checks have been updated.",
    });
  };

  const handleConfirmDeleteQuestion = async () => {
    if (!deletingQuestion) return;
    setDeletingBusy(true);
    try {
      await deleteQuestionApi(assessment.id, deletingQuestion.id);
      setDeletingQuestion(null);
      await refreshAll();
      showToast({
        variant: "info",
        title: "Question removed",
        description: "Remaining questions were renumbered automatically.",
      });
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Could not remove question."
      );
    } finally {
      setDeletingBusy(false);
    }
  };

  const handleIssueWorksheets = async () => {
    setActionError(null);
    setIssuing(true);
    try {
      const result = await issueWorksheetsApi(assessment.id);
      await refreshAll();
      showToast({
        variant: "success",
        title: "Worksheets ready to print",
        description: `${result.totalWorksheets} student worksheets issued with unique QR codes.`,
      });
    } catch (error) {
      setActionError(
        error instanceof Error
          ? error.message
          : "Could not issue printable worksheets."
      );
    } finally {
      setIssuing(false);
    }
  };

  const handleVerifyQr = async () => {
    const token = qrLookupInput.trim();
    if (!token) {
      setQrLookupError("Paste or type a QR sheet token (starting with ll_).");
      setQrLookupResult(null);
      return;
    }
    setQrLookupBusy(true);
    setQrLookupError(null);
    setQrLookupResult(null);
    try {
      const res = await verifyWorksheetQrApi(token);
      setQrLookupResult(res);
    } catch (error) {
      setQrLookupError(
        error instanceof Error ? error.message : "Could not verify that QR token."
      );
    } finally {
      setQrLookupBusy(false);
    }
  };

  const worksheetColumns: Array<DataTableColumn<WorksheetIssuance>> = [
    {
      key: "roll",
      header: "Roll #",
      render: (row) => (
        <span className="inline-flex h-7 min-w-8 items-center justify-center rounded-lg border border-sage-border bg-sage-subtle px-2 text-xs font-bold tabular-nums text-sage-ink">
          {row.rollNumber}
        </span>
      ),
    },
    {
      key: "student",
      header: "Student",
      render: (row) => <span className="font-medium text-ink">{row.studentName}</span>,
    },
    {
      key: "qr",
      header: "Sheet QR reference",
      render: (row) => (
        <button
          type="button"
          title="Click to verify this QR token"
          onClick={() => setQrLookupInput(row.qrToken)}
          className="inline-flex items-center gap-1.5 font-mono text-xs text-ink-secondary hover:text-brand cursor-pointer"
        >
          <QrCode className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
          {row.qrToken.slice(0, 12)}…
        </button>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: () => <StatusBadge label="Issued" tone="sage" />,
    },
    {
      key: "download",
      header: "PDF",
      align: "right",
      render: (row) => (
        <div className="inline-flex items-center gap-1.5 justify-end">
          <a
            href={getStudentWorksheetPdfUrl(assessment.id, row.studentId)}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 rounded-xl border border-line-strong bg-surface px-2.5 py-1.5 text-xs font-semibold text-ink hover:bg-sage-subtle"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Questions</span>
          </a>
          <a
            href={getStudentOmrSheetPdfUrl(assessment.id, row.studentId)}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 rounded-xl border border-brand-border bg-brand-soft/60 px-2.5 py-1.5 text-xs font-semibold text-brand-dark hover:bg-brand-soft"
          >
            <QrCode className="h-3.5 w-3.5" aria-hidden="true" />
            <span>OMR</span>
          </a>
        </div>
      ),
    },
  ];

  const errorIssues = (validation?.issues ?? []).filter(
    (i) => i.severity === "error"
  );
  const warningIssues = (validation?.issues ?? []).filter(
    (i) => i.severity === "warning"
  );

  return (
    <div className="space-y-5">
      {/* Header summary strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-canvas/80 px-4 py-3.5">
        <div className="space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-semibold text-ink">{assessment.className}</span>
            <AssessmentStatusBadge status={assessment.status} />
          </div>
          <p className="text-xs text-ink-muted">
            {assessment.grade} • {assessment.subject} •{" "}
            {assessment.difficulty} • {assessment.questionCount} questions planned
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {questions.length > 0 && (
            <Button
              variant="outline"
              size="sm"
              loading={validating}
              onClick={() => {
                void handleValidate();
              }}
              leftIcon={<ShieldCheck className="h-3.5 w-3.5" />}
            >
              Validate
            </Button>
          )}
          <Button
            size="sm"
            variant="secondary"
            loading={approving}
            disabled={
              questions.length === 0 ||
              !validation?.isValid ||
              isApprovedOrPrintable
            }
            onClick={() => {
              void handleApprove();
            }}
            leftIcon={<CheckCircle2 className="h-3.5 w-3.5" />}
          >
            {isApprovedOrPrintable ? "Approved" : "Approve assessment"}
          </Button>
        </div>
      </div>

      {/* Tabs */}
      <div
        role="tablist"
        aria-label="Assessment review sections"
        className="inline-flex flex-wrap gap-1 rounded-full border border-line bg-surface-subtle p-1"
      >
        {[
          {
            id: "questions" as const,
            label: `Questions (${questions.length}/${assessment.questionCount})`,
            icon: FileText,
          },
          { id: "answer_key" as const, label: "Answer key", icon: KeyRound },
          {
            id: "worksheets" as const,
            label: `Printable PDFs (${worksheets.length})`,
            icon: Printer,
          },
        ].map((item) => {
          const Icon = item.icon;
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setTab(item.id)}
              className={cn(
                "inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer",
                active
                  ? "bg-ink text-white shadow-card"
                  : "text-ink-secondary hover:bg-surface hover:text-ink"
              )}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>

      {actionError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-2xl border border-danger-border bg-danger-soft/80 px-4 py-3 text-xs text-danger"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{actionError}</span>
        </div>
      )}

      {/* QUESTIONS TAB */}
      {tab === "questions" && (
        <div className="space-y-4">
          {/* Generation controls + honest AI provider status */}
          <Card className="border-lavender-border bg-lavender-soft/35">
            <CardContent className="space-y-4 p-4 sm:p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <p className="text-sm font-semibold text-ink">
                    Question generation
                  </p>
                  <p className="text-xs text-ink-secondary">
                    {aiStatus?.message ?? "Question Generator — Ready"} (offline engine — no external API keys required)
                  </p>
                </div>
                <StatusBadge
                  label="Question Generator — Ready"
                  tone="sage"
                />
              </div>

              <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
                <FormField
                  id="gen-topic"
                  label="Topic focus (optional)"
                  className="flex-1"
                >
                  <Input
                    id="gen-topic"
                    value={topicInput}
                    onChange={(e) => setTopicInput(e.target.value)}
                    placeholder="e.g. Equivalent fractions and comparing halves"
                    disabled={generating}
                  />
                </FormField>
                <FormField
                  id="gen-seed"
                  label="Seed (optional)"
                  className="sm:w-36"
                >
                  <Input
                    id="gen-seed"
                    value={seedInput}
                    onChange={(e) => setSeedInput(e.target.value)}
                    placeholder="Auto fresh"
                    disabled={generating}
                  />
                </FormField>
                <Button
                  onClick={() => {
                    void handleGenerate();
                  }}
                  loading={generating}
                  leftIcon={<Sparkles className="h-4 w-4" />}
                >
                  {questions.length > 0
                    ? "Regenerate all questions"
                    : "Generate questions"}
                </Button>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
                <label className="inline-flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={allowReuse}
                    onChange={(e) => setAllowReuse(e.target.checked)}
                    className="h-3.5 w-3.5 rounded border-line-strong"
                  />
                  Allow reusing previously generated questions (for practice sets)
                </label>
                {historyQuery.data && historyQuery.data.length > 0 && (
                  <span>
                    Last run: seed {historyQuery.data[0].seed} • {historyQuery.data[0].generated_count}/{historyQuery.data[0].requested_count} generated
                  </span>
                )}
              </div>
              {lastExhaustionNote && (
                <div className="rounded-xl border border-butter-border bg-butter-soft px-3.5 py-2.5 text-xs text-butter-ink">
                  {lastExhaustionNote}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Deterministic Validation Summary */}
          {validation && questions.length > 0 && (
            <div
              className={cn(
                "rounded-2xl border px-4 py-3.5 text-xs",
                validation.isValid
                  ? "border-sage-border bg-sage-soft text-sage-ink"
                  : "border-butter-border bg-butter-soft text-butter-ink"
              )}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold">
                  {validation.isValid
                    ? "All required quality checks passed"
                    : `${errorIssues.length} ${errorIssues.length === 1 ? "issue" : "issues"} to fix before approving`}
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries(validation.skillCounts).map(([skill, count]) => (
                    <StatusBadge
                      key={skill}
                      label={`${skill}: ${count}`}
                      tone="lavender"
                    />
                  ))}
                </div>
              </div>
              {(errorIssues.length > 0 || warningIssues.length > 0) && (
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  {errorIssues.map((issue, idx) => (
                    <li key={`err-${idx}`} className="font-medium text-danger">
                      {issue.message}
                    </li>
                  ))}
                  {warningIssues.map((issue, idx) => (
                    <li key={`warn-${idx}`}>{issue.message}</li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {questionsQuery.isLoading ? (
            <LoadingState label="Loading questions..." />
          ) : questions.length === 0 ? (
            <EmptyState
              tone="lavender"
              icon={<Sparkles className="h-6 w-6" />}
              title="No questions generated yet"
              description={
                aiStatus?.configured
                  ? "Click Generate questions above to build grade-appropriate questions mapped to your selected skills."
                  : "Click Generate questions above to build fresh curriculum-aligned questions offline."
              }
            />
          ) : (
            <div className="space-y-3.5">
              {questions.map((q) => (
                <Card key={q.id} className="overflow-hidden">
                  <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3 border-b border-line bg-surface-subtle/60 py-3.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="inline-flex h-7 items-center rounded-lg border border-line-strong bg-white px-2.5 text-xs font-bold tabular-nums text-ink">
                        Q{q.questionOrder}
                      </span>
                      <StatusBadge label={q.skill} tone="lavender" />
                      <StatusBadge label={q.difficulty.replace(/_/g, " ")} tone="neutral" />
                      {q.provenance?.syllabus_verified === true ? (
                        <StatusBadge label="Syllabus verified" tone="sage" />
                      ) : (
                        <StatusBadge label="Practice / Unverified syllabus" tone="butter" />
                      )}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setEditingQuestion(q)}
                        leftIcon={<Pencil className="h-3.5 w-3.5" />}
                      >
                        Edit
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        loading={regenId === q.id}
                        disabled={Boolean(regenId)}
                        onClick={() => {
                          void handleRegenerateSingle(q.id);
                        }}
                        leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
                      >
                        Regenerate
                      </Button>
                      <button
                        type="button"
                        onClick={() => setDeletingQuestion(q)}
                        aria-label={`Remove question ${q.questionOrder}`}
                        className="rounded-lg p-1.5 text-ink-muted hover:bg-danger-soft hover:text-danger cursor-pointer"
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                      </button>
                    </div>
                  </CardHeader>

                  <CardContent className="space-y-3.5 p-4 sm:p-5">
                    <p className="text-sm font-medium leading-relaxed text-ink">
                      {q.questionText}
                    </p>

                    {Object.keys(q.options ?? {}).length > 0 ? (
                      <div className="grid gap-2 sm:grid-cols-2">
                        {OPTION_KEYS.filter((k) => k in q.options).map((key) => {
                          const isCorrect = key === q.correctOption;
                          const misc = q.misconceptionMappings?.[key];
                          return (
                            <div
                              key={key}
                              className={cn(
                                "rounded-xl border px-3.5 py-2.5 text-xs",
                                isCorrect
                                  ? "border-sage-border bg-sage-soft text-sage-ink"
                                  : "border-line bg-canvas/60 text-ink-secondary"
                              )}
                            >
                              <div className="flex items-start gap-2">
                                <span className="font-bold">{key}.</span>
                                <div className="min-w-0 flex-1">
                                  <span className={cn(isCorrect && "font-semibold")}>
                                    {q.options[key]}
                                  </span>
                                  {isCorrect && (
                                    <span className="ml-2 inline-flex rounded-full bg-white/90 px-2 py-0.5 text-[10px] font-bold text-success border border-sage-border">
                                      Correct
                                    </span>
                                  )}
                                  {!isCorrect && misc && (
                                    <p className="mt-1 text-[11px] text-ink-muted">
                                      Possible misconception: {misc}
                                    </p>
                                  )}
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    ) : (
                      <div className="rounded-xl border border-sage-border bg-sage-soft/70 px-3.5 py-2.5 text-xs text-sage-ink">
                        <span className="font-semibold">Expected answer:</span>{" "}
                        {String(q.answerData?.expected_answer ?? q.correctOption)}
                      </div>
                    )}

                    <div className="rounded-xl bg-brand-soft/60 border border-brand-soft-border px-3.5 py-2.5 text-xs text-ink-secondary">
                      <span className="font-semibold text-brand-dark">Explanation:</span>{" "}
                      {q.explanation}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ANSWER KEY TAB */}
      {tab === "answer_key" && (
        <Card>
          <CardHeader className="flex flex-wrap flex-row items-center justify-between gap-3">
            <div>
              <CardTitle>Teacher answer key</CardTitle>
              <CardDescription>
                Correct choices, explanations, and skill mappings for grading and review.
              </CardDescription>
            </div>
            {questions.length > 0 && (
              <a
                href={getAnswerKeyPdfUrl(assessment.id)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-2 rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white hover:bg-brand-dark shadow-card"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Download answer key PDF</span>
              </a>
            )}
          </CardHeader>
          <CardContent>
            <DataTable
              columns={[
                {
                  key: "num",
                  header: "#",
                  render: (q) => (
                    <span className="font-bold tabular-nums text-ink">
                      Q{q.questionOrder}
                    </span>
                  ),
                },
                {
                  key: "ans",
                  header: "Answer",
                  align: "center",
                  render: (q) => (
                    <StatusBadge
                      label={
                        Object.keys(q.options ?? {}).length > 0
                          ? q.correctOption
                          : String(q.answerData?.expected_answer ?? q.correctOption)
                      }
                      tone="sage"
                    />
                  ),
                },
                {
                  key: "skill",
                  header: "Skill",
                  render: (q) => <StatusBadge label={q.skill} tone="lavender" />,
                },
                {
                  key: "explanation",
                  header: "Explanation",
                  render: (q) => (
                    <span className="text-xs leading-relaxed text-ink-secondary">
                      {q.explanation}
                    </span>
                  ),
                },
              ]}
              data={questions}
              rowKey={(q) => q.id}
              caption="Teacher answer key"
              emptyState={
                <EmptyState
                  compact
                  tone="butter"
                  icon={<KeyRound className="h-5 w-5" />}
                  title="No answer key yet"
                  description="Generate questions first to populate the teacher answer key."
                  className="border-none bg-transparent py-6"
                />
              }
            />
          </CardContent>
        </Card>
      )}

      {/* PRINTABLE WORKSHEETS & QR TAB */}
      {tab === "worksheets" && (
        <div className="space-y-4">
          <Card className="border-sage-border bg-grid-sage">
            <CardContent className="flex flex-wrap items-center justify-between gap-4 p-5">
              <div className="space-y-1">
                <p className="text-sm font-semibold text-ink">
                  Printer-friendly student worksheets with unique QR codes
                </p>
                <p className="max-w-xl text-xs leading-relaxed text-ink-secondary">
                  Each QR code holds only an opaque sheet reference—no student names, phone numbers, or emails are stored inside the QR code.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  loading={issuing}
                  disabled={!isApprovedOrPrintable}
                  onClick={() => {
                    void handleIssueWorksheets();
                  }}
                  leftIcon={<QrCode className="h-4 w-4" />}
                >
                  {worksheets.length > 0
                    ? "Refresh class worksheets"
                    : "Issue student worksheets"}
                </Button>
                {isApprovedOrPrintable && worksheets.length > 0 && (
                  <a
                    href={getClassWorksheetsPdfUrl(assessment.id)}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex h-10 items-center gap-2 rounded-xl border border-sage-border bg-white px-4 text-sm font-semibold text-ink hover:bg-sage-soft shadow-card"
                  >
                    <Download className="h-4 w-4" aria-hidden="true" />
                    <span>Class PDF packet</span>
                  </a>
                )}
                {isApprovedOrPrintable && worksheets.length > 0 && (
                  <a
                    href={getClassOmrSheetsPdfUrl(assessment.id)}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex h-10 items-center gap-2 rounded-xl border border-brand-border bg-brand-soft/80 px-4 text-sm font-semibold text-brand-dark hover:bg-brand-soft shadow-card"
                  >
                    <QrCode className="h-4 w-4" aria-hidden="true" />
                    <span>OMR answer sheets</span>
                  </a>
                )}
              </div>
            </CardContent>
          </Card>

          {!isApprovedOrPrintable && (
            <p className="rounded-2xl border border-butter-border bg-butter-soft px-4 py-3 text-xs text-butter-ink">
              Approve this assessment first before issuing and downloading student worksheets.
            </p>
          )}

          {/* Live QR sheet token verifier */}
          <Card className="border-lavender-border bg-lavender-soft/30">
            <CardContent className="space-y-3 p-4 sm:p-5">
              <div className="space-y-0.5">
                <p className="text-sm font-semibold text-ink">Verify a worksheet QR reference</p>
                <p className="text-xs text-ink-secondary">
                  Confirm that an issued QR token resolves cleanly to the right student and assessment without storing personal data inside the code.
                </p>
              </div>
              <div className="flex flex-col gap-2.5 sm:flex-row sm:items-end">
                <FormField id="qr-lookup-input" label="QR token" className="flex-1">
                  <Input
                    id="qr-lookup-input"
                    value={qrLookupInput}
                    onChange={(e) => setQrLookupInput(e.target.value)}
                    placeholder="Paste full token (e.g. ll_...)"
                  />
                </FormField>
                <Button
                  variant="outline"
                  loading={qrLookupBusy}
                  onClick={() => { void handleVerifyQr(); }}
                  leftIcon={<QrCode className="h-4 w-4" />}
                >
                  Verify token
                </Button>
              </div>
              {qrLookupError && (
                <p role="alert" className="rounded-xl border border-danger-border bg-danger-soft/80 px-3 py-2 text-xs font-medium text-danger">
                  {qrLookupError}
                </p>
              )}
              {qrLookupResult && (
                <div className="rounded-xl border border-sage-border bg-sage-soft/75 px-3.5 py-2.5 text-xs text-sage-ink space-y-0.5">
                  <p className="font-semibold">
                    Valid sheet — {qrLookupResult.student_name} (Roll {qrLookupResult.roll_number})
                  </p>
                  <p>
                    {qrLookupResult.assessment_title} • {qrLookupResult.class_name} • {qrLookupResult.question_count} questions • PII inside QR: No
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Issued student worksheets</CardTitle>
              <CardDescription>
                Download the combined class packet or individual sheets as clean black-and-white PDFs.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <DataTable
                columns={worksheetColumns}
                data={worksheets}
                rowKey={(row) => row.id}
                caption="Issued student worksheets"
                emptyState={
                  <EmptyState
                    compact
                    tone="sage"
                    icon={<Printer className="h-5 w-5" />}
                    title="No student worksheets issued yet"
                    description={
                      isApprovedOrPrintable
                        ? "Click Issue student worksheets above to assign unique QR tokens for every student in this class."
                        : "Generate, review, and approve questions first to unlock worksheet printing."
                    }
                    className="border-none bg-transparent py-6"
                  />
                }
              />
            </CardContent>
          </Card>
        </div>
      )}

      <QuestionEditorModal
        open={Boolean(editingQuestion)}
        onClose={() => setEditingQuestion(null)}
        question={editingQuestion}
        allowedSkills={assessment.skills}
        onSave={handleSaveQuestionEdit}
      />

      <ConfirmationDialog
        open={Boolean(deletingQuestion)}
        onClose={() => setDeletingQuestion(null)}
        onConfirm={() => {
          void handleConfirmDeleteQuestion();
        }}
        loading={deletingBusy}
        title="Remove question?"
        description={
          deletingQuestion
            ? `Remove Question ${deletingQuestion.questionOrder}? Remaining questions will be renumbered automatically.`
            : ""
        }
        confirmLabel="Remove question"
      />
    </div>
  );
}