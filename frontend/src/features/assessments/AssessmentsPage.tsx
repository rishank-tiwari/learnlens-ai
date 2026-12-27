import { useMemo, useState } from "react";
import { BookOpen, ClipboardList, Eye, Pencil, Plus, Sparkles, Trash2 } from "lucide-react";
import { Link } from "react-router-dom";
import {
  Button,
  Card,
  CardContent,
  ConfirmationDialog,
  DataTable,
  EmptyState,
  ErrorState,
  LoadingState,
  Modal,
  PageHeader,
  buttonClasses,
  SearchInput,
  Select,
  useToast,
  type DataTableColumn,
} from "@/components/ui";
import {
  useWorkspace,
  type UpdateAssessmentInput,
} from "@/context/WorkspaceContext";
import { AssessmentBuilder } from "@/features/assessments/AssessmentBuilder";
import { AssessmentPreview } from "@/features/assessments/AssessmentPreview";
import { AssessmentReviewPanel } from "@/features/assessments/AssessmentReviewPanel";
import { AssessmentStatusBadge } from "@/features/assessments/AssessmentStatusBadge";
import { EditAssessmentModal } from "@/features/assessments/EditAssessmentModal";
import type { AssessmentDraft } from "@/types";

export function AssessmentsPage() {
  const {
    classes,
    assessments,
    isLoading,
    isError,
    errorMessage,
    retryLoad,
    saveAssessmentDraft,
    updateAssessmentDraft,
    deleteAssessmentDraft,
  } = useWorkspace();
  const { showToast } = useToast();

  const [builderOpen, setBuilderOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [classFilter, setClassFilter] = useState("all");
  const [previewing, setPreviewing] = useState<AssessmentDraft | null>(null);
  const [reviewingId, setReviewingId] = useState<string | null>(null);
  const [editing, setEditing] = useState<AssessmentDraft | null>(null);
  const [deleting, setDeleting] = useState<AssessmentDraft | null>(null);
  const [deletingBusy, setDeletingBusy] = useState(false);

  const reviewing = useMemo(
    () => assessments.find((a) => a.id === reviewingId) ?? null,
    [assessments, reviewingId]
  );

  const filteredAssessments = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return assessments.filter((item) => {
      const matchesClass = classFilter === "all" || item.classId === classFilter;
      const matchesSearch =
        !query ||
        item.title.toLowerCase().includes(query) ||
        item.subject.toLowerCase().includes(query) ||
        (item.topic ?? "").toLowerCase().includes(query) ||
        item.className.toLowerCase().includes(query);
      return matchesClass && matchesSearch;
    });
  }, [assessments, searchQuery, classFilter]);

  const handleSaveDraft = async (
    draftInput: Omit<AssessmentDraft, "id" | "createdAt" | "updatedAt">
  ) => {
    const saved = await saveAssessmentDraft(draftInput);
    setBuilderOpen(false);
    setReviewingId(saved.id);
    showToast({
      variant: "success",
      title: "Assessment draft saved",
      description: `Open "${saved.title}" below to generate and review questions.`,
    });
  };

  const handleUpdateDraft = async (id: string, patch: UpdateAssessmentInput) => {
    const updated = await updateAssessmentDraft(id, patch);
    showToast({
      variant: "success",
      title: "Assessment updated",
      description: `Saved changes for "${updated.title}".`,
    });
  };

  const handleConfirmDelete = async () => {
    if (!deleting) return;
    const title = deleting.title;
    setDeletingBusy(true);
    try {
      await deleteAssessmentDraft(deleting.id);
      if (reviewingId === deleting.id) setReviewingId(null);
      setDeleting(null);
      showToast({
        variant: "info",
        title: "Assessment removed",
        description: `"${title}" has been deleted.`,
      });
    } catch (error) {
      showToast({
        variant: "error",
        title: "Could not delete assessment",
        description:
          error instanceof Error ? error.message : "Please try again in a moment.",
      });
    } finally {
      setDeletingBusy(false);
    }
  };

  const columns: Array<DataTableColumn<AssessmentDraft>> = [
    {
      key: "title",
      header: "Assessment",
      render: (row) => (
        <div>
          <p className="font-semibold text-ink">{row.title}</p>
          <p className="text-xs text-ink-muted">
            {row.subject}
            {row.topic ? ` • ${row.topic}` : ""} • {row.skills.length}{" "}
            {row.skills.length === 1 ? "skill" : "skills"}
          </p>
        </div>
      ),
    },
    {
      key: "class",
      header: "Class",
      render: (row) => <span className="text-ink-secondary">{row.className}</span>,
    },
    {
      key: "questions",
      header: "Questions",
      align: "center",
      render: (row) => (
        <span className="tabular-nums font-medium text-ink">
          {row.generatedQuestionCount ?? 0} / {row.questionCount}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => <AssessmentStatusBadge status={row.status} />,
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (row) => (
        <div className="inline-flex items-center justify-end gap-1.5">
          <Button
            size="sm"
            variant="secondary"
            onClick={() => setReviewingId(row.id)}
            leftIcon={<Sparkles className="h-3.5 w-3.5" />}
          >
            Review & Print
          </Button>
          <button
            type="button"
            onClick={() => setPreviewing(row)}
            aria-label={`Preview layout for ${row.title}`}
            className="rounded-lg p-1.5 text-ink-muted hover:bg-surface-subtle hover:text-ink cursor-pointer"
          >
            <Eye className="h-4 w-4" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => setEditing(row)}
            aria-label={`Edit ${row.title}`}
            className="rounded-lg p-1.5 text-ink-muted hover:bg-sage-soft hover:text-ink cursor-pointer"
          >
            <Pencil className="h-4 w-4" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => setDeleting(row)}
            aria-label={`Delete ${row.title}`}
            className="rounded-lg p-1.5 text-ink-muted hover:bg-danger-soft hover:text-danger cursor-pointer"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Assessments"
        description="Plan skill-based checks, generate and review questions, approve assessments, and download printable student worksheets with unique QR codes."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Assessments" },
        ]}
        actions={
          !builderOpen && (
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to="/curriculum-coverage"
                className={buttonClasses({ variant: "outline", size: "sm" })}
              >
                <BookOpen className="h-4 w-4" aria-hidden="true" />
                <span>Curriculum coverage</span>
              </Link>
              <Button
                onClick={() => setBuilderOpen(true)}
                disabled={isLoading || isError}
                leftIcon={<Plus className="h-4 w-4" />}
              >
                Create Assessment
              </Button>
            </div>
          )
        }
      />

      {isLoading ? (
        <LoadingState label="Loading your assessments..." />
      ) : isError ? (
        <ErrorState
          title="We couldn't load your assessments"
          description={
            errorMessage ?? "Please make sure LearnLens is running and try again."
          }
          onRetry={() => {
            void retryLoad();
          }}
        />
      ) : builderOpen ? (
        <AssessmentBuilder
          classes={classes}
          onCancel={() => setBuilderOpen(false)}
          onSaveDraft={handleSaveDraft}
        />
      ) : (
        <Card>
          <CardContent className="space-y-4 p-5">
            {assessments.length > 0 && (
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <SearchInput
                  value={searchQuery}
                  onChange={setSearchQuery}
                  placeholder="Search assessments..."
                  ariaLabel="Search assessments"
                />
                <div className="w-full sm:w-56">
                  <Select
                    aria-label="Filter assessments by class"
                    value={classFilter}
                    onChange={(e) => setClassFilter(e.target.value)}
                  >
                    <option value="all">All classes</option>
                    {classes.map((cls) => (
                      <option key={cls.id} value={cls.id}>
                        {cls.name}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>
            )}

            <DataTable
              columns={columns}
              data={filteredAssessments}
              rowKey={(row) => row.id}
              caption="Saved assessments"
              emptyState={
                assessments.length > 0 ? (
                  <p className="py-8 text-center text-sm text-ink-muted">
                    No assessments match your current filter.
                  </p>
                ) : (
                  <EmptyState
                    tone="lavender"
                    icon={<ClipboardList className="h-6 w-6" />}
                    title="No assessments planned yet"
                    description="Use the guided four-step builder to choose a class, select skills, generate questions, and prepare printable worksheets."
                    action={
                      <Button
                        onClick={() => setBuilderOpen(true)}
                        leftIcon={<Plus className="h-4 w-4" />}
                      >
                        Create Assessment
                      </Button>
                    }
                    className="border-none bg-transparent py-8"
                  />
                )
              }
            />
          </CardContent>
        </Card>
      )}

      <Modal
        open={Boolean(reviewing)}
        onClose={() => setReviewingId(null)}
        title={reviewing?.title ?? "Review assessment"}
        description="Generate, validate, review, approve, and print student worksheets and answer keys."
        size="xl"
        footer={
          <Button variant="outline" onClick={() => setReviewingId(null)}>
            Close
          </Button>
        }
      >
        {reviewing && (
          <AssessmentReviewPanel
            assessment={reviewing}
            onStatusChanged={() => {
              void retryLoad();
            }}
          />
        )}
      </Modal>

      <Modal
        open={Boolean(previewing)}
        onClose={() => setPreviewing(null)}
        title={previewing?.title ?? "Layout preview"}
        description={
          previewing
            ? `${previewing.className} • ${previewing.grade} • ${previewing.subject}`
            : undefined
        }
        size="xl"
        footer={
          <Button variant="outline" onClick={() => setPreviewing(null)}>
            Close preview
          </Button>
        }
      >
        {previewing && <AssessmentPreview data={previewing} />}
      </Modal>

      <EditAssessmentModal
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        assessment={editing}
        onSave={handleUpdateDraft}
      />

      <ConfirmationDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={() => {
          void handleConfirmDelete();
        }}
        loading={deletingBusy}
        title="Delete assessment?"
        description={
          deleting
            ? `Remove "${deleting.title}" along with its generated questions and issued worksheets?`
            : ""
        }
        confirmLabel="Delete assessment"
      />
    </div>
  );
}