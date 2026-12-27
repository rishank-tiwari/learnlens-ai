import { useEffect, useState, type FormEvent } from "react";
import { Button, FormField, Input, Modal, Select, Textarea } from "@/components/ui";
import type { UpdateAssessmentInput } from "@/context/WorkspaceContext";
import { ALL_DIFFICULTY_OPTIONS, SUBJECT_OPTIONS } from "@/services/curriculum";
import type { AssessmentDraft, AssessmentFormat, DifficultyLevel } from "@/types";

export interface EditAssessmentModalProps {
  open: boolean;
  onClose: () => void;
  assessment: AssessmentDraft | null;
  onSave: (id: string, patch: UpdateAssessmentInput) => Promise<void>;
}

export function EditAssessmentModal({
  open,
  onClose,
  assessment,
  onSave,
}: EditAssessmentModalProps) {
  const [title, setTitle] = useState("");
  const [subject, setSubject] = useState<string>(SUBJECT_OPTIONS[0]);
  const [topic, setTopic] = useState("");
  const [difficulty, setDifficulty] = useState<DifficultyLevel>("balanced");
  const [questionCount, setQuestionCount] = useState(10);
  const [format, setFormat] = useState<AssessmentFormat>("multiple_choice");
  const [instructions, setInstructions] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open || !assessment) return;
    setTitle(assessment.title);
    setSubject(assessment.subject);
    setTopic(assessment.topic ?? "");
    setDifficulty(assessment.difficulty);
    setQuestionCount(assessment.questionCount);
    setFormat(assessment.format);
    setInstructions(assessment.instructions ?? "");
    setError(null);
    setSaving(false);
  }, [open, assessment]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!assessment) return;
    if (!title.trim()) {
      setError("Please enter a title for this assessment.");
      return;
    }
    if (!Number.isFinite(questionCount) || questionCount < 5 || questionCount > 30) {
      setError("Please choose between 5 and 30 questions.");
      return;
    }

    setError(null);
    setSaving(true);
    try {
      await onSave(assessment.id, {
        title: title.trim(),
        subject,
        topic: topic.trim() || null,
        difficulty,
        questionCount,
        format,
        instructions: instructions.trim() || undefined,
      });
      onClose();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "We couldn't update this assessment. Your changes were not lost. Please try again."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={saving ? () => undefined : onClose}
      title="Edit assessment details"
      description={
        assessment ? `Updating draft for ${assessment.className}.` : undefined
      }
      size="md"
      footer={
        <>
          <Button variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="edit-assessment-form" loading={saving}>
            Save changes
          </Button>
        </>
      }
    >
      <form
        id="edit-assessment-form"
        onSubmit={(e) => {
          void handleSubmit(e);
        }}
        className="space-y-4"
        noValidate
      >
        {error && (
          <p
            role="alert"
            className="rounded-xl border border-danger-border bg-danger-soft/80 px-3.5 py-2.5 text-xs font-medium text-danger"
          >
            {error}
          </p>
        )}

        <FormField id="edit-asm-title" label="Assessment title" required>
          <Input
            id="edit-asm-title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            disabled={saving}
          />
        </FormField>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id="edit-asm-subject" label="Subject">
            <Select
              id="edit-asm-subject"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              disabled={saving}
            >
              {SUBJECT_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField id="edit-asm-difficulty" label="Difficulty">
            <Select
              id="edit-asm-difficulty"
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
              disabled={saving}
            >
              {ALL_DIFFICULTY_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </Select>
          </FormField>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id="edit-asm-count" label="Number of questions" hint="5 to 30">
            <Input
              id="edit-asm-count"
              type="number"
              min={5}
              max={30}
              value={questionCount}
              onChange={(e) => setQuestionCount(Number(e.target.value))}
              disabled={saving}
            />
          </FormField>

          <FormField id="edit-asm-format" label="Worksheet format">
            <Select
              id="edit-asm-format"
              value={format}
              onChange={(e) => setFormat(e.target.value as AssessmentFormat)}
              disabled={saving}
            >
              <option value="multiple_choice">Multiple choice bubble sheet</option>
              <option value="mixed">Mixed (bubbles + short written work)</option>
            </Select>
          </FormField>
        </div>

        <FormField id="edit-asm-topic" label="Topic focus (optional)">
          <Input
            id="edit-asm-topic"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="e.g. Equivalent fractions"
            disabled={saving}
          />
        </FormField>

        <FormField id="edit-asm-instructions" label="Instructions (optional)">
          <Textarea
            id="edit-asm-instructions"
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
            disabled={saving}
          />
        </FormField>
      </form>
    </Modal>
  );
}