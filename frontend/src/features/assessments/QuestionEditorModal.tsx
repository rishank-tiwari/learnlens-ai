import { useEffect, useState, type FormEvent } from "react";
import { Button, FormField, Input, Modal, Select, Textarea } from "@/components/ui";
import { ALL_DIFFICULTY_OPTIONS } from "@/services/curriculum";
import type { DifficultyLevel, PersistedQuestion } from "@/types";

export interface QuestionEditorModalProps {
  open: boolean;
  onClose: () => void;
  question: PersistedQuestion | null;
  allowedSkills: string[];
  onSave: (
    questionId: string,
    patch: {
      questionText: string;
      options: Record<string, string>;
      correctOption: string;
      explanation: string;
      skill: string;
      difficulty: DifficultyLevel;
      misconceptionMappings: Record<string, string>;
      answerData?: Record<string, unknown>;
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
  const [options, setOptions] = useState<Record<string, string>>({});
  const [correctOption, setCorrectOption] = useState<string>("A");
  const [expectedAnswer, setExpectedAnswer] = useState<string>("");
  const [explanation, setExplanation] = useState("");
  const [skill, setSkill] = useState("");
  const [difficulty, setDifficulty] = useState<DifficultyLevel>("medium");
  const [misconceptions, setMisconceptions] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const qType = (question?.questionType ?? "mcq_single").toLowerCase();
  const isTrueFalse = qType === "true_false";
  const hasOptions = !["numerical", "fill_blank", "short_answer"].includes(qType);
  const activeOptionKeys = isTrueFalse ? ["A", "B"] : ["A", "B", "C", "D"];

  useEffect(() => {
    if (!open || !question) return;
    setQuestionText(question.questionText);
    const qt = (question.questionType ?? "mcq_single").toLowerCase();
    if (qt === "true_false") {
      setOptions({
        A: question.options?.A ?? "True",
        B: question.options?.B ?? "False",
      });
      setCorrectOption(question.correctOption === "B" ? "B" : "A");
    } else if (["numerical", "fill_blank", "short_answer"].includes(qt)) {
      setOptions({});
      setCorrectOption(question.correctOption);
      setExpectedAnswer(
        String(question.answerData?.expected_answer ?? question.correctOption ?? "")
      );
    } else {
      setOptions({
        A: question.options?.A ?? "",
        B: question.options?.B ?? "",
        C: question.options?.C ?? "",
        D: question.options?.D ?? "",
      });
      const c = (question.correctOption || "A").toUpperCase();
      setCorrectOption(["A", "B", "C", "D"].includes(c) ? c : "A");
    }
    setExplanation(question.explanation);
    setSkill(question.skill);
    setDifficulty(question.difficulty);
    setMisconceptions({ ...(question.misconceptionMappings ?? {}) });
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
    if (hasOptions) {
      for (const key of activeOptionKeys) {
        if (!(options[key] ?? "").trim()) {
          setError(`Option ${key} cannot be empty.`);
          return;
        }
      }
    } else if (!expectedAnswer.trim()) {
      setError("Please enter the expected answer.");
      return;
    }
    if (!explanation.trim()) {
      setError("Please explain why the correct answer is right.");
      return;
    }

    const cleanedOptions: Record<string, string> = {};
    const cleanedMisc: Record<string, string> = {};
    if (hasOptions) {
      for (const key of activeOptionKeys) {
        cleanedOptions[key] = (options[key] ?? "").trim();
        cleanedMisc[key] = key === correctOption ? "" : (misconceptions[key] ?? "").trim();
      }
    }

    const nextAnswerData = hasOptions
      ? question.answerData ?? undefined
      : {
          ...(question.answerData ?? {}),
          expected_answer: expectedAnswer.trim(),
        };

    setError(null);
    setSaving(true);
    try {
      await onSave(question.id, {
        questionText: questionText.trim(),
        options: cleanedOptions,
        correctOption: hasOptions ? correctOption : expectedAnswer.trim().slice(0, 16),
        explanation: explanation.trim(),
        skill: skill.trim(),
        difficulty,
        misconceptionMappings: cleanedMisc,
        answerData: nextAnswerData,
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

        {hasOptions ? (
          <div className="grid gap-3 sm:grid-cols-2">
            {activeOptionKeys.map((key) => (
              <FormField key={key} id={`qe-opt-${key}`} label={`Option ${key}`} required>
                <Input
                  id={`qe-opt-${key}`}
                  value={options[key] ?? ""}
                  onChange={(e) =>
                    setOptions((prev) => ({ ...prev, [key]: e.target.value }))
                  }
                  disabled={saving}
                />
              </FormField>
            ))}
          </div>
        ) : (
          <FormField id="qe-expected" label="Expected answer" required>
            <Input
              id="qe-expected"
              value={expectedAnswer}
              onChange={(e) => setExpectedAnswer(e.target.value)}
              disabled={saving}
            />
          </FormField>
        )}

        <div className="grid gap-4 sm:grid-cols-3">
          {hasOptions && (
            <FormField id="qe-correct" label="Correct option" required>
              <Select
                id="qe-correct"
                value={correctOption}
                onChange={(e) => setCorrectOption(e.target.value)}
                disabled={saving}
              >
                {activeOptionKeys.map((k) => (
                  <option key={k} value={k}>
                    Option {k}
                  </option>
                ))}
              </Select>
            </FormField>
          )}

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
              {ALL_DIFFICULTY_OPTIONS.map((opt) => (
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

        {hasOptions && !isTrueFalse && (
          <div className="space-y-2.5 rounded-2xl border border-line bg-canvas/70 p-4">
            <p className="text-xs font-semibold text-ink">
              Possible misconception for each incorrect option
            </p>
            <div className="grid gap-3">
              {activeOptionKeys.filter((key) => key !== correctOption).map((key) => (
                <FormField key={key} id={`qe-misc-${key}`} label={`If student picks ${key}`}>
                  <Input
                    id={`qe-misc-${key}`}
                    value={misconceptions[key] ?? ""}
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
        )}
      </form>
    </Modal>
  );
}
