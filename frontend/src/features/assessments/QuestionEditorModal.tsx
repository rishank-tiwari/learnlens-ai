import { useEffect, useState, type FormEvent } from "react";
import { Button, FormField, Input, Modal, Select, Textarea } from "@/components/ui";
import { DIFFICULTY_OPTIONS } from "@/services/curriculum";
import type { DifficultyLevel, OptionKey, PersistedQuestion } from "@/types";

const OPTION_KEYS: OptionKey[] = ["A", "B", "C", "D"];

export interface QuestionEditorModalProps {
  open: boolean;
  onClose: () => void;
  question: PersistedQuestion | null;
  allowedSkills: string[];
  onSave: (
    questionId: string,
    patch: {
      questionText: string;
      options: Record<OptionKey, string>;
      correctOption: OptionKey;
      explanation: string;
      skill: string;
      difficulty: DifficultyLevel;
      misconceptionMappings: Record<OptionKey, string>;
    }
  ) => Promise<void>;
}

export function QuestionEditorModal({
  open,
  onClose,
  question,
  allowedSkills,
  onSave,
}: QuestionEditorModalProps) {
  const [questionText, setQuestionText] = useState("");
  const [options, setOptions] = useState<Record<OptionKey, string>>({
    A: "",
    B: "",
    C: "",
    D: "",
  });
  const [correctOption, setCorrectOption] = useState<OptionKey>("A");
  const [explanation, setExplanation] = useState("");
  const [skill, setSkill] = useState("");
  const [difficulty, setDifficulty] = useState<DifficultyLevel>("balanced");
  const [misconceptions, setMisconceptions] = useState<Record<OptionKey, string>>({
    A: "",
    B: "",
    C: "",
    D: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open || !question) return;
    setQuestionText(question.questionText);
    setOptions({
      A: question.options?.A ?? "",
      B: question.options?.B ?? "",
      C: question.options?.C ?? "",
      D: question.options?.D ?? "",
    });
    const c = (question.correctOption || "A").toUpperCase();
    setCorrectOption((["A", "B", "C", "D"].includes(c) ? c : "A") as OptionKey);
    setExplanation(question.explanation);
    setSkill(question.skill);
    setDifficulty(question.difficulty);
    setMisconceptions({
      A: question.misconceptionMappings?.A ?? "",
      B: question.misconceptionMappings?.B ?? "",
      C: question.misconceptionMappings?.C ?? "",
      D: question.misconceptionMappings?.D ?? "",
    });
    setError(null);
    setSaving(false);
  }, [open, question]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!question) return;

    if (questionText.trim().length < 5) {
      setError("Please enter a clear question statement.");
      return;
    }
    for (const key of OPTION_KEYS) {
      if (!options[key].trim()) {
        setError(`Option ${key} cannot be empty.`);
        return;
      }
    }
    if (!explanation.trim()) {
      setError("Please explain why the correct answer is right.");
      return;
    }

    const cleanedMisc: Record<OptionKey, string> = { ...misconceptions };
    cleanedMisc[correctOption] = "";

    setError(null);
    setSaving(true);
    try {
      await onSave(question.id, {
        questionText: questionText.trim(),
        options: {
          A: options.A.trim(),
          B: options.B.trim(),
          C: options.C.trim(),
          D: options.D.trim(),
        },
        correctOption,
        explanation: explanation.trim(),
        skill: skill.trim(),
        difficulty,
        misconceptionMappings: cleanedMisc,
      });
      onClose();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "We couldn't save your question changes. Please try again."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={saving ? () => undefined : onClose}
      title={question ? `Edit Question ${question.questionOrder}` : "Edit Question"}
      description="Changes are checked automatically so your worksheet stays ready to print."
      size="lg"
      footer={
        <>
          <Button variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="question-editor-form" loading={saving}>
            Save question
          </Button>
        </>
      }
    >
      <form
        id="question-editor-form"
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

        <FormField id="qe-text" label="Question statement" required>
          <Textarea
            id="qe-text"
            value={questionText}
            onChange={(e) => setQuestionText(e.target.value)}
            disabled={saving}
          />
        </FormField>

        <div className="grid gap-3 sm:grid-cols-2">
          {OPTION_KEYS.map((key) => (
            <FormField key={key} id={`qe-opt-${key}`} label={`Option ${key}`} required>
              <Input
                id={`qe-opt-${key}`}
                value={options[key]}
                onChange={(e) =>
                  setOptions((prev) => ({ ...prev, [key]: e.target.value }))
                }
                disabled={saving}
              />
            </FormField>
          ))}
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <FormField id="qe-correct" label="Correct option" required>
            <Select
              id="qe-correct"
              value={correctOption}
              onChange={(e) => setCorrectOption(e.target.value as OptionKey)}
              disabled={saving}
            >
              {OPTION_KEYS.map((k) => (
                <option key={k} value={k}>
                  Option {k}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField id="qe-skill" label="Skill" required>
            <Select
              id="qe-skill"
              value={skill}
              onChange={(e) => setSkill(e.target.value)}
              disabled={saving}
            >
              {[...new Set([...allowedSkills, skill].filter(Boolean))].map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField id="qe-difficulty" label="Difficulty">
            <Select
              id="qe-difficulty"
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
              disabled={saving}
            >
              {DIFFICULTY_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </Select>
          </FormField>
        </div>

        <FormField id="qe-explanation" label="Explanation of correct answer" required>
          <Textarea
            id="qe-explanation"
            value={explanation}
            onChange={(e) => setExplanation(e.target.value)}
            disabled={saving}
          />
        </FormField>

        <div className="space-y-2.5 rounded-2xl border border-line bg-canvas/70 p-4">
          <p className="text-xs font-semibold text-ink">
            Possible misconception for each incorrect option
          </p>
          <div className="grid gap-3">
            {OPTION_KEYS.filter((key) => key !== correctOption).map((key) => (
              <FormField key={key} id={`qe-misc-${key}`} label={`If student picks ${key}`}>
                <Input
                  id={`qe-misc-${key}`}
                  value={misconceptions[key]}
                  onChange={(e) =>
                    setMisconceptions((prev) => ({ ...prev, [key]: e.target.value }))
                  }
                  placeholder="Describe the likely misunderstanding"
                  disabled={saving}
                />
              </FormField>
            ))}
          </div>
        </div>
      </form>
    </Modal>
  );
}