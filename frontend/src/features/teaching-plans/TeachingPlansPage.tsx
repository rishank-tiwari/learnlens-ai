import { useMemo, useState } from "react";
import {
  BookOpenCheck,
  CheckCircle2,
  ClipboardCheck,
  Eye,
  NotebookPen,
  Pencil,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  FormField,
  Input,
  Modal,
  PageHeader,
  Select,
  StatusBadge,
  Textarea,
  buttonClasses,
  useToast,
} from "@/components/ui";
import { useWorkspace } from "@/context/WorkspaceContext";
import { cn } from "@/lib/cn";
import type { RecommendationCategory, TeachingRecommendation } from "@/types";

const CATEGORIES: Array<{
  id: RecommendationCategory;
  label: string;
  description: string;
  icon: typeof NotebookPen;
}> = [
  {
    id: "activity",
    label: "Teaching activities",
    description: "Short classroom routines tailored to skills needing extra support.",
    icon: BookOpenCheck,
  },
  {
    id: "learning_group",
    label: "Learning groups",
    description: "Small-group suggestions based on shared learning gaps.",
    icon: Users,
  },
  {
    id: "lesson_plan",
    label: "Lesson plans",
    description: "Focused, step-by-step mini-lessons for re-teaching tricky skills.",
    icon: NotebookPen,
  },
  {
    id: "practice",
    label: "Practice exercises",
    description: "Follow-up paper practice ideas to strengthen mastery.",
    icon: ClipboardCheck,
  },
];

export function TeachingPlansPage() {
  const { classes, recommendations, updateRecommendation } = useWorkspace();
  const { showToast } = useToast();

  const [selectedCategory, setSelectedCategory] =
    useState<RecommendationCategory>("activity");
  const [selectedClassId, setSelectedClassId] = useState("all");

  const [reviewing, setReviewing] = useState<TeachingRecommendation | null>(null);
  const [editing, setEditing] = useState<TeachingRecommendation | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editSummary, setEditSummary] = useState("");
  const [editNote, setEditNote] = useState("");

  const filteredRecommendations = useMemo(() => {
    return recommendations.filter((item) => {
      const matchesCat = item.category === selectedCategory;
      const matchesClass =
        selectedClassId === "all" || item.classId === selectedClassId;
      return matchesCat && matchesClass;
    });
  }, [recommendations, selectedCategory, selectedClassId]);

  const activeCategoryMeta = CATEGORIES.find((c) => c.id === selectedCategory)!;

  const openEditModal = (item: TeachingRecommendation) => {
    setEditing(item);
    setEditTitle(item.title);
    setEditSummary(item.summary);
    setEditNote(item.teacherNote ?? "");
  };

  const handleSaveEdit = () => {
    if (!editing || !editTitle.trim() || !editSummary.trim()) return;
    updateRecommendation(editing.id, {
      title: editTitle.trim(),
      summary: editSummary.trim(),
      teacherNote: editNote.trim() || undefined,
      status: "edited",
    });
    setEditing(null);
    showToast({
      variant: "success",
      title: "Teaching plan updated",
      description: "Your changes have been saved.",
    });
  };

  const handleApprove = (item: TeachingRecommendation) => {
    updateRecommendation(item.id, { status: "approved" });
    showToast({
      variant: "success",
      title: "Recommendation approved",
      description: `"${item.title}" is marked ready for class.`,
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Teaching Plans"
        description="Review, customize, and approve practical lesson ideas tailored to your class's real learning needs."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Teaching Plans" },
        ]}
        actions={
          <div className="w-full sm:w-56">
            <Select
              aria-label="Filter teaching plans by class"
              value={selectedClassId}
              onChange={(e) => setSelectedClassId(e.target.value)}
            >
              <option value="all">All classes</option>
              {classes.map((cls) => (
                <option key={cls.id} value={cls.id}>
                  {cls.name}
                </option>
              ))}
            </Select>
          </div>
        }
      />

      {/* Category tabs */}
      <div
        role="tablist"
        aria-label="Teaching plan categories"
        className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"
      >
        {CATEGORIES.map((category) => {
          const Icon = category.icon;
          const isSelected = category.id === selectedCategory;
          const count = recommendations.filter(
            (r) =>
              r.category === category.id &&
              (selectedClassId === "all" || r.classId === selectedClassId)
          ).length;

          return (
            <button
              key={category.id}
              type="button"
              role="tab"
              aria-selected={isSelected}
              onClick={() => setSelectedCategory(category.id)}
              className={cn(
                "flex flex-col items-start gap-2 rounded-2xl border p-4 text-left transition-all cursor-pointer",
                isSelected
                  ? "border-lavender-border bg-lavender-soft shadow-card ring-2 ring-lavender/50"
                  : "border-line bg-surface hover:border-lavender-border hover:bg-lavender-soft/35"
              )}
            >
              <div className="flex w-full items-center justify-between gap-2">
                <div
                  className={cn(
                    "flex h-9 w-9 items-center justify-center rounded-lg",
                    isSelected
                      ? "bg-ink text-white"
                      : "bg-lavender-soft text-lavender-ink"
                  )}
                >
                  <Icon className="h-4.5 w-4.5" aria-hidden="true" />
                </div>
                <span className="text-xs font-semibold tabular-nums text-ink-muted">
                  {count}
                </span>
              </div>
              <div>
                <p className="text-sm font-semibold text-ink">{category.label}</p>
                <p className="mt-0.5 text-xs leading-relaxed text-ink-muted">
                  {category.description}
                </p>
              </div>
            </button>
          );
        })}
      </div>

      {/* Recommendations content */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <CardTitle>{activeCategoryMeta.label}</CardTitle>
              <CardDescription>{activeCategoryMeta.description}</CardDescription>
            </div>
            <StatusBadge label="Teacher review required" tone="neutral" />
          </div>
        </CardHeader>

        <CardContent>
          {filteredRecommendations.length === 0 ? (
            <EmptyState
              icon={<activeCategoryMeta.icon className="h-6 w-6" />}
              tone="lavender" title={`No ${activeCategoryMeta.label.toLowerCase()} yet`}
              description="Suggested teaching plans are created only after real student worksheets are scanned and analyzed. Once available, you will be able to review, edit, and approve every suggestion here."
              nextStep="Start by planning an assessment and scanning completed worksheets."
              action={
                <Link
                  to="/learning-insights"
                  className={buttonClasses({ variant: "secondary", size: "sm" })}
                >
                  Go to Learning Insights
                </Link>
              }
              className="border-none bg-transparent py-8"
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {filteredRecommendations.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-col justify-between gap-4 rounded-2xl border border-line bg-canvas/70 p-4.5"
                >
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <StatusBadge label={item.skill} tone="lavender" />
                      <StatusBadge
                        label={
                          item.status === "approved"
                            ? "Approved"
                            : item.status === "edited"
                              ? "Edited"
                              : item.status === "reviewed"
                                ? "Reviewed"
                                : "Pending review"
                        }
                        tone={item.status === "approved" ? "sage" : "butter"}
                      />
                    </div>
                    <h3 className="text-sm font-semibold text-ink">{item.title}</h3>
                    <p className="text-xs leading-relaxed text-ink-secondary">
                      {item.summary}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setReviewing(item)}
                      leftIcon={<Eye className="h-3.5 w-3.5" />}
                    >
                      Review
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => openEditModal(item)}
                      leftIcon={<Pencil className="h-3.5 w-3.5" />}
                    >
                      Edit
                    </Button>
                    <Button
                      size="sm"
                      disabled={item.status === "approved"}
                      onClick={() => handleApprove(item)}
                      leftIcon={<CheckCircle2 className="h-3.5 w-3.5" />}
                    >
                      {item.status === "approved" ? "Approved" : "Approve"}
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Review workflow legend */}
      <Card className="bg-grid-lavender border-lavender-border">
        <CardContent className="p-5">
          <h2 className="text-sm font-semibold text-ink">
            How teacher review works
          </h2>
          <div className="mt-3 grid gap-4 text-xs leading-relaxed text-ink-secondary sm:grid-cols-3">
            <div className="flex items-start gap-2.5">
              <Eye className="mt-0.5 h-4 w-4 text-brand shrink-0" aria-hidden="true" />
              <div>
                <p className="font-semibold text-ink">1. Review</p>
                <p>Read the suggested steps and see which classroom skill they support.</p>
              </div>
            </div>
            <div className="flex items-start gap-2.5">
              <Pencil className="mt-0.5 h-4 w-4 text-brand shrink-0" aria-hidden="true" />
              <div>
                <p className="font-semibold text-ink">2. Edit</p>
                <p>Adjust wording, timing, or add your own teaching notes.</p>
              </div>
            </div>
            <div className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-4 w-4 text-brand shrink-0" aria-hidden="true" />
              <div>
                <p className="font-semibold text-ink">3. Approve</p>
                <p>Mark the plan ready so you stay in full control of every lesson.</p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Review modal */}
      <Modal
        open={Boolean(reviewing)}
        onClose={() => setReviewing(null)}
        title={reviewing?.title ?? "Review plan"}
        description={reviewing ? `Skill focus: ${reviewing.skill}` : undefined}
        footer={
          reviewing && (
            <>
              <Button variant="outline" onClick={() => setReviewing(null)}>
                Close
              </Button>
              <Button
                variant="secondary"
                onClick={() => {
                  const target = reviewing;
                  setReviewing(null);
                  openEditModal(target);
                }}
              >
                Edit plan
              </Button>
              <Button
                onClick={() => {
                  handleApprove(reviewing);
                  setReviewing(null);
                }}
              >
                Approve
              </Button>
            </>
          )
        }
      >
        {reviewing && (
          <div className="space-y-4 text-sm text-ink-secondary">
            <p>{reviewing.summary}</p>
            {reviewing.steps.length > 0 && (
              <ol className="list-decimal space-y-1.5 pl-5">
                {reviewing.steps.map((step, index) => (
                  <li key={index}>{step}</li>
                ))}
              </ol>
            )}
          </div>
        )}
      </Modal>

      {/* Edit modal */}
      <Modal
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title="Edit teaching plan"
        footer={
          <>
            <Button variant="outline" onClick={() => setEditing(null)}>
              Cancel
            </Button>
            <Button onClick={handleSaveEdit}>Save changes</Button>
          </>
        }
      >
        <div className="space-y-4">
          <FormField id="edit-plan-title" label="Title" required>
            <Input
              id="edit-plan-title"
              value={editTitle}
              onChange={(e) => setEditTitle(e.target.value)}
            />
          </FormField>
          <FormField id="edit-plan-summary" label="Summary" required>
            <Textarea
              id="edit-plan-summary"
              value={editSummary}
              onChange={(e) => setEditSummary(e.target.value)}
            />
          </FormField>
          <FormField id="edit-plan-note" label="Your note (optional)">
            <Textarea
              id="edit-plan-note"
              value={editNote}
              onChange={(e) => setEditNote(e.target.value)}
            />
          </FormField>
        </div>
      </Modal>
    </div>
  );
}