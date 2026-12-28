import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  CheckCircle2,
  ClipboardCheck,
  Download,
  FilePlus2,
  Lightbulb,
  NotebookPen,
  Pencil,
  Plus,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  ConfirmationDialog,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  LoadingState,
  Modal,
  PageHeader,
  Select,
  StatusBadge,
  Textarea,
  buttonClasses,
  useToast,
} from "@/components/ui";
import { WORKSPACE_KEYS } from "@/context/workspace-keys";
import { useWorkspace } from "@/context/WorkspaceContext";
import {
  createTeachingPlanApi,
  deleteTeachingPlanApi,
  fetchRecommendations,
  fetchTeachingPlans,
  generatePlanWorksheetApi,
  getTeachingPlanPdfUrl,
  updateRecommendationStateApi,
  updateTeachingPlanApi,
  type PlanDifficulty,
  type PlanLanguage,
  type PlanMode,
  type RecommendationItem,
  type TeachingPlan,
} from "@/services/teaching-plans-api";

const SECTION_LABELS: Array<{ key: string; label: string }> = [
  { key: "learning_objective", label: "Learning objective" },
  { key: "identified_learning_gap", label: "Identified learning gap" },
  { key: "prior_knowledge", label: "Required prior knowledge" },
  { key: "teaching_explanation", label: "Teaching explanation" },
  { key: "classroom_activity", label: "Classroom activity" },
  { key: "guided_practice", label: "Guided practice" },
  { key: "independent_practice", label: "Independent practice" },
  { key: "expected_outcome", label: "Expected learning outcome" },
  { key: "follow_up_activity", label: "Follow-up activity" },
];

export function TeachingPlansPage() {
  const queryClient = useQueryClient();
  const { classes } = useWorkspace();
  const { showToast } = useToast();

  const [classFilter, setClassFilter] = useState("all");
  const [showDismissed, setShowDismissed] = useState(false);

  // Create modal state
  const [createOpen, setCreateOpen] = useState(false);
  const [formClassId, setFormClassId] = useState("");
  const [formTopic, setFormTopic] = useState("");
  const [formChapter, setFormChapter] = useState("");
  const [formGap, setFormGap] = useState("");
  const [formRecKey, setFormRecKey] = useState<string | undefined>(undefined);
  const [formLang, setFormLang] = useState<PlanLanguage>("en");
  const [formMode, setFormMode] = useState<PlanMode>("group");
  const [formDifficulty, setFormDifficulty] = useState<PlanDifficulty>("easy");
  const [formDuration, setFormDuration] = useState(40);
  const [formQCount, setFormQCount] = useState(5);
  const [creating, setCreating] = useState(false);

  // Edit modal state
  const [editing, setEditing] = useState<TeachingPlan | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editNotes, setEditNotes] = useState("");
  const [editSections, setEditSections] = useState<Record<string, string>>({});
  const [savingEdit, setSavingEdit] = useState(false);

  const [generatingPlanId, setGeneratingPlanId] = useState<string | null>(null);
  const [deletingPlan, setDeletingPlan] = useState<TeachingPlan | null>(null);
  const [deletingBusy, setDeletingBusy] = useState(false);

  const recsQuery = useQuery({
    queryKey: ["teaching-plans", "recommendations", classFilter],
    queryFn: () => fetchRecommendations({ classId: classFilter }),
  });

  const plansQuery = useQuery({
    queryKey: ["teaching-plans", "list", classFilter],
    queryFn: () => fetchTeachingPlans({ classId: classFilter }),
  });

  const visibleRecs = useMemo(
    () => (recsQuery.data?.recommendations ?? []).filter((r) => showDismissed || r.status !== "dismissed"),
    [recsQuery.data?.recommendations, showDismissed]
  );

  const refreshAll = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["teaching-plans"] }),
      queryClient.invalidateQueries({ queryKey: WORKSPACE_KEYS.assessments }),
    ]);
  };

  const openCreateModal = (rec?: RecommendationItem) => {
    setFormClassId(rec?.class_id || (classFilter !== "all" ? classFilter : classes[0]?.id ?? ""));
    setFormTopic(rec?.topic_name ?? "");
    setFormChapter(rec?.chapter_name ?? "");
    setFormGap(rec?.reason ?? "");
    setFormRecKey(rec?.recommendation_key);
    setFormMode(rec?.category === "individual_support" || rec?.category === "foundational_revision" ? "individual" : "group");
    setFormDifficulty(rec?.category === "difficulty_adjustment" ? "challenging" : "easy");
    setFormDuration(40);
    setFormQCount(5);
    setCreateOpen(true);
  };

  const handleCreate = async () => {
    if (!formClassId || !formTopic.trim()) return;
    setCreating(true);
    try {
      await createTeachingPlanApi({
        class_id: formClassId,
        topic_name: formTopic.trim(),
        chapter_name: formChapter.trim() || undefined,
        language: formLang,
        mode: formMode,
        difficulty: formDifficulty,
        duration_minutes: formDuration,
        practice_question_count: formQCount,
        recommendation_key: formRecKey,
        learning_gap_override: formGap.trim() || undefined,
      });
      setCreateOpen(false);
      await refreshAll();
      showToast({
        variant: "success",
        title: "Teaching plan created",
        description: "Review, edit, export PDF, or generate a linked practice worksheet.",
      });
    } catch (error) {
      showToast({
        variant: "error",
        title: "Could not create teaching plan",
        description: error instanceof Error ? error.message : "Please try again.",
      });
    } finally {
      setCreating(false);
    }
  };

  const openEditModal = (plan: TeachingPlan) => {
    setEditing(plan);
    setEditTitle(plan.title);
    setEditNotes(plan.teacher_notes ?? "");
    setEditSections({ ...(plan.sections ?? {}) });
  };

  const handleSaveEdit = async () => {
    if (!editing || !editTitle.trim()) return;
    setSavingEdit(true);
    try {
      await updateTeachingPlanApi(editing.id, {
        title: editTitle.trim(),
        sections: editSections,
        teacher_notes: editNotes.trim(),
      });
      setEditing(null);
      await refreshAll();
      showToast({ variant: "success", title: "Teaching plan saved" });
    } catch (error) {
      showToast({
        variant: "error",
        title: "Could not save changes",
        description: error instanceof Error ? error.message : "Please try again.",
      });
    } finally {
      setSavingEdit(false);
    }
  };

  const handleToggleStep = async (plan: TeachingPlan, stepOrder: number) => {
    const nextItems = plan.items.map((it) =>
      it.step_order === stepOrder ? { ...it, is_completed: !it.is_completed } : it
    );
    await updateTeachingPlanApi(plan.id, { items: nextItems });
    await refreshAll();
  };

  const handleMarkCompleted = async (plan: TeachingPlan) => {
    await updateTeachingPlanApi(plan.id, { status: "completed" });
    await refreshAll();
    showToast({ variant: "success", title: "Plan marked as completed" });
  };

  const handleGenerateWorksheet = async (plan: TeachingPlan) => {
    setGeneratingPlanId(plan.id);
    try {
      const res = await generatePlanWorksheetApi(plan.id, {
        difficulty: plan.difficulty,
        question_count: plan.practice_question_count,
      });
      await refreshAll();
      showToast({
        variant: res.is_valid ? "success" : "warning",
        title: `${res.generated_count} practice questions generated`,
        description: "Open Assessments to review, edit, approve, and print worksheets & answer key.",
      });
    } catch (error) {
      showToast({
        variant: "error",
        title: "Could not generate worksheet",
        description: error instanceof Error ? error.message : "Please try again.",
      });
    } finally {
      setGeneratingPlanId(null);
    }
  };

  const handleRecStatus = async (rec: RecommendationItem, status: "acknowledged" | "dismissed" | "active") => {
    await updateRecommendationStateApi(rec.recommendation_key, status);
    await refreshAll();
    showToast({ variant: "info", title: `Recommendation ${status}` });
  };

  const handleDeletePlan = async () => {
    if (!deletingPlan) return;
    setDeletingBusy(true);
    try {
      await deleteTeachingPlanApi(deletingPlan.id);
      setDeletingPlan(null);
      await refreshAll();
      showToast({ variant: "info", title: "Teaching plan deleted" });
    } finally {
      setDeletingBusy(false);
    }
  };

  const plans = plansQuery.data ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Teaching Plans & Recommendations"
        description="Turn confirmed OMR evaluation evidence into structured, editable teaching plans in English, Hindi, or Gujarati — linked directly to the local Python question generator."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Teaching Plans" },
        ]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Select
              aria-label="Filter by classroom"
              value={classFilter}
              onChange={(e) => setClassFilter(e.target.value)}
              className="w-48"
            >
              <option value="all">All my classes</option>
              {classes.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </Select>
            <Button
              disabled={classes.length === 0}
              onClick={() => openCreateModal()}
              leftIcon={<Plus className="h-4 w-4" />}
            >
              Create teaching plan
            </Button>
          </div>
        }
      />

      {/* Section 1: Explainable Recommendations */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Lightbulb className="h-5 w-5 text-brand" aria-hidden="true" />
              <span>Evidence-backed recommendations</span>
            </CardTitle>
            <CardDescription>
              Calculated deterministically from confirmed OMR evaluations only. Insufficient samples (&lt;5 responses) are flagged transparently.
            </CardDescription>
          </div>
          <Button variant="ghost" size="sm" onClick={() => setShowDismissed((v) => !v)}>
            {showDismissed ? "Hide dismissed" : "Show dismissed"}
          </Button>
        </CardHeader>
        <CardContent className="space-y-3">
          {recsQuery.isLoading ? (
            <LoadingState label="Analyzing confirmed evaluations..." />
          ) : recsQuery.isError ? (
            <ErrorState
              title="Could not load recommendations"
              description={recsQuery.error instanceof Error ? recsQuery.error.message : "Please try again."}
              onRetry={() => { void recsQuery.refetch(); }}
            />
          ) : visibleRecs.length === 0 ? (
            <EmptyState
              compact
              tone="sage"
              icon={<Lightbulb className="h-5 w-5" />}
              title="No data-backed recommendations yet"
              description={
                recsQuery.data?.insufficient_data_note ||
                "Once completed OMR answer sheets are scanned and confirmed, revision and practice suggestions will appear here automatically."
              }
            />
          ) : (
            visibleRecs.map((rec) => (
              <div
                key={rec.recommendation_key}
                className="flex flex-col gap-3 rounded-2xl border border-line bg-surface-subtle/60 p-4 lg:flex-row lg:items-center lg:justify-between"
              >
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-ink">{rec.title}</span>
                    <StatusBadge
                      label={rec.priority}
                      tone={rec.priority === "high" ? "danger" : rec.priority === "medium" ? "butter" : rec.priority === "low" ? "sage" : "neutral"}
                    />
                    <StatusBadge
                      label={rec.confidence === "insufficient_data" ? "Insufficient data" : `${rec.confidence} confidence`}
                      tone={rec.confidence === "insufficient_data" ? "lavender" : "brand"}
                    />
                    {rec.syllabus_verified ? (
                      <StatusBadge label="Verified syllabus" tone="sage" />
                    ) : (
                      <StatusBadge label="Unverified / draft" tone="neutral" />
                    )}
                    {rec.status !== "active" && <StatusBadge label={rec.status} tone="neutral" />}
                  </div>
                  <p className="text-xs text-ink">{rec.reason}</p>
                  <p className="text-[11px] text-ink-muted">
                    Evidence: {rec.evidence} • Suggested action: {rec.suggested_action}
                  </p>
                </div>
                <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                  <Button
                    size="sm"
                    onClick={() => openCreateModal(rec)}
                    leftIcon={<FilePlus2 className="h-3.5 w-3.5" />}
                  >
                    Create plan
                  </Button>
                  {rec.status === "active" && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => { void handleRecStatus(rec, "acknowledged"); }}
                      leftIcon={<Check className="h-3.5 w-3.5" />}
                    >
                      Acknowledge
                    </Button>
                  )}
                  {rec.status !== "dismissed" ? (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => { void handleRecStatus(rec, "dismissed"); }}
                      leftIcon={<X className="h-3.5 w-3.5" />}
                    >
                      Dismiss
                    </Button>
                  ) : (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => { void handleRecStatus(rec, "active"); }}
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

      {/* Section 2: Saved Teaching Plans */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <NotebookPen className="h-5 w-5 text-brand" aria-hidden="true" />
            <span>My teaching plans</span>
          </CardTitle>
          <CardDescription>
            Edit lesson steps, track progress, generate practice worksheets, or export multilingual PDFs (English, Hindi, Gujarati).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {plansQuery.isLoading ? (
            <LoadingState label="Loading teaching plans..." />
          ) : plans.length === 0 ? (
            <EmptyState
              compact
              tone="lavender"
              icon={<ClipboardCheck className="h-5 w-5" />}
              title="No teaching plans created yet"
              description="Click Create teaching plan above or convert any recommendation card into an editable lesson plan."
            />
          ) : (
            plans.map((plan) => (
              <div key={plan.id} className="space-y-3 rounded-2xl border border-line bg-white p-4 shadow-card">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-bold text-ink">{plan.title}</h3>
                      <StatusBadge
                        label={plan.status.replace("_", " ")}
                        tone={plan.status === "completed" ? "sage" : plan.status === "in_progress" ? "brand" : "neutral"}
                      />
                      <StatusBadge
                        label={plan.syllabus_verified ? "Verified curriculum" : "Draft / unverified"}
                        tone={plan.syllabus_verified ? "sage" : "butter"}
                      />
                      <StatusBadge label={plan.language.toUpperCase()} tone="lavender" />
                    </div>
                    <p className="text-xs text-ink-muted">
                      {plan.class_name} • {plan.subject} • {plan.topic_name} • {plan.duration_minutes} min • {plan.mode} • {plan.difficulty.replace("_", " ")}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => openEditModal(plan)}
                      leftIcon={<Pencil className="h-3.5 w-3.5" />}
                    >
                      Edit
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      loading={generatingPlanId === plan.id}
                      onClick={() => { void handleGenerateWorksheet(plan); }}
                      leftIcon={<Sparkles className="h-3.5 w-3.5" />}
                    >
                      {plan.linked_question_count > 0 ? "Regenerate worksheet" : "Generate worksheet"}
                    </Button>
                    <a
                      href={getTeachingPlanPdfUrl(plan.id)}
                      target="_blank"
                      rel="noreferrer"
                      className={buttonClasses({ variant: "outline", size: "sm" })}
                    >
                      <Download className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>PDF</span>
                    </a>
                    {plan.status !== "completed" && (
                      <Button
                        size="sm"
                        onClick={() => { void handleMarkCompleted(plan); }}
                        leftIcon={<CheckCircle2 className="h-3.5 w-3.5" />}
                      >
                        Complete
                      </Button>
                    )}
                    <button
                      type="button"
                      onClick={() => setDeletingPlan(plan)}
                      aria-label={`Delete plan ${plan.title}`}
                      className="rounded-lg p-1.5 text-ink-muted hover:bg-danger-soft hover:text-danger cursor-pointer"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                </div>

                {plan.sections?.identified_learning_gap && (
                  <p className="rounded-xl border border-line bg-surface-subtle/60 px-3 py-2 text-xs text-ink">
                    <strong>Focus gap:</strong> {plan.sections.identified_learning_gap}
                  </p>
                )}

                {plan.items.length > 0 && (
                  <div className="grid gap-1.5 sm:grid-cols-2">
                    {plan.items.map((it) => (
                      <label
                        key={it.step_order}
                        className="flex cursor-pointer items-start gap-2 rounded-xl border border-line px-3 py-2 text-xs hover:bg-surface-subtle/50"
                      >
                        <input
                          type="checkbox"
                          checked={it.is_completed}
                          onChange={() => { void handleToggleStep(plan, it.step_order); }}
                          className="mt-0.5 accent-brand"
                        />
                        <span className={it.is_completed ? "line-through text-ink-muted" : "text-ink"}>
                          <strong>{it.step_order}. {it.title}</strong> ({it.minutes}m)
                        </span>
                      </label>
                    ))}
                  </div>
                )}

                {plan.assessment_id && (
                  <p className="text-xs text-ink-secondary">
                    Linked practice worksheet: <strong>{plan.linked_question_count} validated question(s)</strong> •{" "}
                    <Link to="/assessments" className="font-semibold text-brand hover:underline">
                      Review & print in Assessments
                    </Link>
                  </p>
                )}
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Create Plan Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create teaching plan"
        description="Build a structured, editable lesson plan tailored to your class, timing, difficulty, and language."
      >
        <div className="space-y-3.5">
          <FormField id="cp-class" label="Classroom" required>
            <Select id="cp-class" value={formClassId} onChange={(e) => setFormClassId(e.target.value)}>
              {classes.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </Select>
          </FormField>
          <div className="grid gap-3 sm:grid-cols-2">
            <FormField id="cp-topic" label="Topic" required>
              <Input id="cp-topic" value={formTopic} onChange={(e) => setFormTopic(e.target.value)} placeholder="e.g. Fractions" />
            </FormField>
            <FormField id="cp-chapter" label="Chapter (optional)">
              <Input id="cp-chapter" value={formChapter} onChange={(e) => setFormChapter(e.target.value)} placeholder="e.g. Parts and Wholes" />
            </FormField>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <FormField id="cp-lang" label="Language">
              <Select id="cp-lang" value={formLang} onChange={(e) => setFormLang(e.target.value as PlanLanguage)}>
                <option value="en">English</option>
                <option value="hi">Hindi (हिन्दी)</option>
                <option value="gu">Gujarati (ગુજરાતી)</option>
              </Select>
            </FormField>
            <FormField id="cp-mode" label="Format">
              <Select id="cp-mode" value={formMode} onChange={(e) => setFormMode(e.target.value as PlanMode)}>
                <option value="group">Group revision</option>
                <option value="individual">Individual support</option>
              </Select>
            </FormField>
            <FormField id="cp-diff" label="Difficulty">
              <Select id="cp-diff" value={formDifficulty} onChange={(e) => setFormDifficulty(e.target.value as PlanDifficulty)}>
                <option value="very_easy">Very easy</option>
                <option value="easy">Easy</option>
                <option value="balanced">Balanced</option>
                <option value="challenging">Challenging</option>
              </Select>
            </FormField>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <FormField id="cp-dur" label="Teaching time (minutes)">
              <Input id="cp-dur" type="number" min={15} max={120} value={formDuration} onChange={(e) => setFormDuration(Math.max(15, Math.min(120, Number(e.target.value) || 40)))} />
            </FormField>
            <FormField id="cp-qcount" label="Practice questions">
              <Input id="cp-qcount" type="number" min={1} max={25} value={formQCount} onChange={(e) => setFormQCount(Math.max(1, Math.min(25, Number(e.target.value) || 5)))} />
            </FormField>
          </div>
          <FormField id="cp-gap" label="Learning gap / reason (optional)">
            <Textarea id="cp-gap" rows={2} value={formGap} onChange={(e) => setFormGap(e.target.value)} placeholder="Describe the focus area observed in class." />
          </FormField>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button loading={creating} disabled={!formClassId || !formTopic.trim()} onClick={() => { void handleCreate(); }}>
              Create plan
            </Button>
          </div>
        </div>
      </Modal>

      {/* Edit Plan Modal */}
      <Modal
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title="Edit teaching plan"
        description="Customize any lesson section and add your teacher notes."
      >
        <div className="max-h-[70vh] space-y-3 overflow-y-auto pr-1">
          <FormField id="ep-title" label="Plan title" required>
            <Input id="ep-title" value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
          </FormField>
          {SECTION_LABELS.map((sec) => (
            <FormField key={sec.key} id={`ep-${sec.key}`} label={sec.label}>
              <Textarea
                id={`ep-${sec.key}`}
                rows={2}
                value={editSections[sec.key] ?? ""}
                onChange={(e) => setEditSections((prev) => ({ ...prev, [sec.key]: e.target.value }))}
              />
            </FormField>
          ))}
          <FormField id="ep-notes" label="Teacher notes">
            <Textarea id="ep-notes" rows={2} value={editNotes} onChange={(e) => setEditNotes(e.target.value)} />
          </FormField>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setEditing(null)}>Cancel</Button>
            <Button loading={savingEdit} onClick={() => { void handleSaveEdit(); }}>Save changes</Button>
          </div>
        </div>
      </Modal>

      <ConfirmationDialog
        open={Boolean(deletingPlan)}
        onClose={() => setDeletingPlan(null)}
        onConfirm={() => { void handleDeletePlan(); }}
        loading={deletingBusy}
        title="Delete teaching plan?"
        description={deletingPlan ? `Remove "${deletingPlan.title}"? Any linked practice worksheet in Assessments is preserved.` : ""}
        confirmLabel="Delete plan"
      />
    </div>
  );
}
