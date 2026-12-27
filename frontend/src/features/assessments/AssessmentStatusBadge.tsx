import { StatusBadge, type StatusTone } from "@/components/ui";
import type { AssessmentStatus } from "@/types";

const STATUS_META: Record<AssessmentStatus, { label: string; tone: StatusTone }> = {
  draft_blueprint: { label: "Draft", tone: "neutral" },
  generating_questions: { label: "Generating questions", tone: "brand" },
  questions_ready: { label: "Questions ready", tone: "sage" },
  needs_review: { label: "Needs review", tone: "butter" },
  approved: { label: "Approved", tone: "success" },
  ready_to_print: { label: "Ready to print", tone: "lavender" },
  scanning: { label: "Scanning", tone: "brand" },
  completed: { label: "Completed", tone: "success" },
};

export function AssessmentStatusBadge({ status }: { status: string }) {
  const meta =
    STATUS_META[status as AssessmentStatus] ?? {
      label: status.replace(/_/g, " "),
      tone: "neutral" as StatusTone,
    };
  return <StatusBadge label={meta.label} tone={meta.tone} />;
}