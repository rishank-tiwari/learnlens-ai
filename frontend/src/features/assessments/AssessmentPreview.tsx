import { useState } from "react";
import { FileText, KeyRound, Layers, QrCode } from "lucide-react";
import {
  Card,
  CardContent,
  DataTable,
  StatusBadge,
  type DataTableColumn,
} from "@/components/ui";
import { cn } from "@/lib/cn";
import type { AssessmentFormat, DifficultyLevel, SkillAllocation } from "@/types";

export interface AssessmentPreviewData {
  title: string;
  className: string;
  grade: string;
  subject: string;
  topic?: string;
  difficulty: DifficultyLevel;
  questionCount: number;
  format: AssessmentFormat;
  instructions?: string;
  skillAllocations: SkillAllocation[];
}

type PreviewTab = "worksheet" | "answer_key" | "skills";

const DIFFICULTY_LABEL: Record<DifficultyLevel, string> = {
  foundational: "Foundational",
  balanced: "Balanced",
  challenging: "Challenging",
  very_easy: "Very Easy",
  easy: "Easy",
  medium: "Medium",
  hard: "Hard",
  very_hard: "Very Hard",
};

export function AssessmentPreview({ data }: { data: AssessmentPreviewData }) {
  const [activeTab, setActiveTab] = useState<PreviewTab>("worksheet");

  const questionSlots = data.skillAllocations.flatMap((allocation) =>
    Array.from({ length: allocation.questionCount }, () => allocation.skill)
  );

  const skillColumns: Array<DataTableColumn<SkillAllocation>> = [
    {
      key: "skill",
      header: "Skill",
      render: (row) => <span className="font-medium text-ink">{row.skill}</span>,
    },
    {
      key: "questions",
      header: "Planned questions",
      align: "center",
      render: (row) => (
        <span className="font-semibold tabular-nums text-ink">{row.questionCount}</span>
      ),
    },
    {
      key: "share",
      header: "Share of check",
      align: "right",
      render: (row) => {
        const pct =
          data.questionCount > 0
            ? Math.round((row.questionCount / data.questionCount) * 100)
            : 0;
        return <span className="tabular-nums text-ink-secondary">{pct}%</span>;
      },
    },
  ];

  const tabs: Array<{ id: PreviewTab; label: string; icon: typeof FileText }> = [
    { id: "worksheet", label: "Printable worksheet preview", icon: FileText },
    { id: "answer_key", label: "Answer-key preview", icon: KeyRound },
    { id: "skills", label: "Skill mapping", icon: Layers },
  ];

  return (
    <div className="space-y-4">
      <div
        role="tablist"
        aria-label="Assessment preview tabs"
        className="inline-flex flex-wrap gap-1 rounded-full border border-line bg-surface-subtle p-1"
      >
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isSelected = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={isSelected}
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                "inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer",
                isSelected
                  ? "bg-ink text-white shadow-card"
                  : "text-ink-secondary hover:bg-surface hover:text-ink"
              )}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      <div className="rounded-2xl border border-butter-border bg-butter-soft px-4 py-3 text-xs leading-relaxed text-butter-ink">
        <span className="font-semibold">Preview layout only:</span>{" "}
        Question writing and automatic answer keys will be filled in when the question service is connected. No generated questions are shown yet.
      </div>

      {activeTab === "worksheet" && (
        <div className="mx-auto max-w-2xl rounded-2xl border border-line-strong bg-white p-6 shadow-card sm:p-8">
          <div className="flex flex-col gap-4 border-b-2 border-ink/85 pb-5 sm:flex-row sm:items-start sm:justify-between">
            <div className="space-y-1">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                LearnLens AI • Printable Worksheet Layout
              </p>
              <h3 className="text-xl font-bold text-ink">{data.title}</h3>
              <p className="text-xs text-ink-secondary">
                {data.className} • {data.grade} • {data.subject} •{" "}
                {DIFFICULTY_LABEL[data.difficulty]} • {data.questionCount} questions
              </p>
            </div>

            <div className="flex h-18 w-18 shrink-0 flex-col items-center justify-center rounded-xl border border-dashed border-ink-muted/60 bg-canvas text-ink-muted">
              <QrCode className="h-8 w-8" aria-hidden="true" />
              <span className="mt-0.5 text-[9px] font-medium uppercase">Sheet ID</span>
            </div>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-line px-3 py-2">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">
                Student Name
              </p>
              <div className="mt-3 border-b border-line-strong" />
            </div>
            <div className="rounded-xl border border-line px-3 py-2">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">
                Roll Number
              </p>
              <div className="mt-3 border-b border-line-strong" />
            </div>
          </div>

          {data.instructions && (
            <div className="mt-4 rounded-xl bg-canvas px-3.5 py-2.5 text-xs text-ink-secondary">
              <span className="font-semibold text-ink">Instructions:</span>{" "}
              {data.instructions}
            </div>
          )}

          <div className="mt-5 space-y-3">
            {questionSlots.slice(0, 6).map((skill, idx) => (
              <div
                key={`slot-${idx}`}
                className="rounded-xl border border-dashed border-line-strong p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold text-ink tabular-nums">
                    Question {idx + 1}
                  </span>
                  <StatusBadge label={skill} tone="lavender" />
                </div>
                <p className="mt-2 text-xs italic text-ink-muted">
                  Question prompt will appear here once ready to print.
                </p>
                <div className="mt-3 flex flex-wrap gap-3 text-[11px] font-medium text-ink-secondary">
                  {["A", "B", "C", "D"].map((choice) => (
                    <span key={choice} className="inline-flex items-center gap-1.5">
                      <span className="inline-block h-4 w-4 rounded-full border border-ink-muted/70" />
                      {choice}
                    </span>
                  ))}
                </div>
              </div>
            ))}

            {questionSlots.length > 6 && (
              <p className="pt-1 text-center text-xs text-ink-muted">
                + {questionSlots.length - 6} additional question slots configured for this sheet.
              </p>
            )}
          </div>
        </div>
      )}

      {activeTab === "answer_key" && (
        <Card>
          <CardContent className="p-5">
            <DataTable
              columns={[
                {
                  key: "num",
                  header: "Question",
                  render: (row) => (
                    <span className="font-semibold tabular-nums text-ink">
                      Q{row.number}
                    </span>
                  ),
                },
                {
                  key: "skill",
                  header: "Skill assessed",
                  render: (row) => (
                    <span className="text-ink-secondary">{row.skill}</span>
                  ),
                },
                {
                  key: "answer",
                  header: "Answer key",
                  align: "center",
                  render: () => <StatusBadge label="Pending" tone="neutral" />,
                },
              ]}
              data={questionSlots.map((skill, idx) => ({
                id: `ak-${idx}`,
                number: idx + 1,
                skill,
              }))}
              rowKey={(row) => row.id}
              caption="Answer-key preview slots"
            />
          </CardContent>
        </Card>
      )}

      {activeTab === "skills" && (
        <DataTable
          columns={skillColumns}
          data={data.skillAllocations}
          rowKey={(row) => row.skill}
          caption="Skill mapping breakdown"
        />
      )}
    </div>
  );
}