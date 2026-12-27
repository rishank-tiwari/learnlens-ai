import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Check, Plus, Save } from "lucide-react";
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
  GuidedStepper,
  Input,
  Select,
  StatusBadge,
  Textarea,
  buttonClasses,
  type StepDefinition,
} from "@/components/ui";
import { cn } from "@/lib/cn";
import { AssessmentPreview } from "@/features/assessments/AssessmentPreview";
import {
  fetchBoardGrades,
  fetchBoardGradeSubjects,
  fetchChapterTopics,
  fetchCurriculumBoards,
  fetchQuestionTypes,
  fetchSubjectChapters,
} from "@/services/api";
import {
  SKILLS_BY_SUBJECT,
  SUBJECT_OPTIONS,
  buildSkillAllocations,
} from "@/services/curriculum";
import type {
  AssessmentDraft,
  AssessmentFormat,
  Classroom,
  DifficultyLevel,
} from "@/types";

const BUILDER_STEPS: StepDefinition[] = [
  { id: 1, title: "Select curriculum", description: "Classroom, board, class & stream" },
  { id: 2, title: "Subject & content", description: "Chapter, topic & skills to check" },
  { id: 3, title: "Configure assessment", description: "Difficulty, count & question types" },
  { id: 4, title: "Review & save", description: "Inspect the worksheet layout" },
];

const FIVE_TIER_DIFFICULTIES: Array<{
  value: DifficultyLevel;
  label: string;
  description: string;
}> = [
  { value: "very_easy", label: "Very Easy", description: "Direct recall and warm-up checks." },
  { value: "easy", label: "Easy", description: "Core understanding and basic steps." },
  { value: "medium", label: "Medium", description: "Balanced grade-level application." },
  { value: "hard", label: "Hard", description: "Multi-step reasoning and analysis." },
  { value: "very_hard", label: "Very Hard", description: "Higher-order challenge problems." },
];

export interface AssessmentBuilderProps {
  classes: Classroom[];
  onCancel: () => void;
  onSaveDraft: (
    draft: Omit<AssessmentDraft, "id" | "createdAt" | "updatedAt">
  ) => Promise<void>;
}

export function AssessmentBuilder({
  classes,
  onCancel,
  onSaveDraft,
}: AssessmentBuilderProps) {
  const [step, setStep] = useState(1);
  const [classId, setClassId] = useState<string>(classes[0]?.id ?? "");
  const selectedClass = classes.find((c) => c.id === classId) ?? null;

  const [boardId, setBoardId] = useState<string>("");
  const [gradeId, setGradeId] = useState<string>("");
  const [streamId, setStreamId] = useState<string>("");
  const [academicYear, setAcademicYear] = useState<string>("2026-2027");
  const [subjectId, setSubjectId] = useState<string>("");
  const [subject, setSubject] = useState<string>(classes[0]?.subject ?? SUBJECT_OPTIONS[0]);
  const [chapterId, setChapterId] = useState<string>("");
  const [topicId, setTopicId] = useState<string>("");
  const [topic, setTopic] = useState("");
  const [selectedSkills, setSelectedSkills] = useState<string[]>([]);
  const [customSkill, setCustomSkill] = useState("");

  const [title, setTitle] = useState("");
  const [difficulty, setDifficulty] = useState<DifficultyLevel>("medium");
  const [questionCount, setQuestionCount] = useState<number>(10);
  const [selectedQuestionTypes, setSelectedQuestionTypes] = useState<string[]>(["mcq_single"]);
  const [format, setFormat] = useState<AssessmentFormat>("multiple_choice");
  const [instructions, setInstructions] = useState(
    "Shade one circle clearly for each question using a dark pencil or pen."
  );
  const [stepError, setStepError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const boardsQuery = useQuery({ queryKey: ["curriculum", "boards"], queryFn: fetchCurriculumBoards });
  const boards = boardsQuery.data ?? [];
  const selectedBoard = boards.find((b) => b.id === boardId) ?? null;

  useEffect(() => {
    if (!boardId && boards.length > 0) {
      const cbse = boards.find((b) => b.code === "CBSE") ?? boards[0];
      setBoardId(cbse.id);
      if (cbse.curriculum_versions[0]) {
        setAcademicYear(cbse.curriculum_versions[0].academic_year);
      }
    }
  }, [boards, boardId]);

  const gradesQuery = useQuery({
    queryKey: ["curriculum", "grades", boardId],
    queryFn: () => fetchBoardGrades(boardId),
    enabled: Boolean(boardId),
  });
  const grades = gradesQuery.data ?? [];
  const selectedGrade = grades.find((g) => g.id === gradeId) ?? null;

  useEffect(() => {
    if (!grades.length) return;
    const matchNum = selectedClass?.grade.match(/\b(1[0-2]|[1-9])\b/);
    const wantedNum = matchNum ? Number(matchNum[1]) : 5;
    const matched = grades.find((g) => g.grade_number === wantedNum) ?? grades[0];
    if (!gradeId || !grades.some((g) => g.id === gradeId)) {
      setGradeId(matched.id);
      setStreamId(matched.requires_stream ? (matched.available_streams[0]?.id ?? "") : "");
    }
  }, [grades, gradeId, selectedClass]);

  const subjectsQuery = useQuery({
    queryKey: ["curriculum", "subjects", boardId, gradeId, streamId, academicYear],
    queryFn: () =>
      fetchBoardGradeSubjects(boardId, gradeId, {
        streamId: selectedGrade?.requires_stream ? streamId || null : null,
        academicYear,
      }),
    enabled: Boolean(boardId && gradeId && (!selectedGrade?.requires_stream || streamId)),
  });
  const curriculumSubjects = subjectsQuery.data ?? [];
  const selectedCurriculumSubject = curriculumSubjects.find((s) => s.subject_id === subjectId) ?? null;

  useEffect(() => {
    if (!curriculumSubjects.length) return;
    if (!subjectId || !curriculumSubjects.some((s) => s.subject_id === subjectId)) {
      const match =
        curriculumSubjects.find((s) => s.name.toLowerCase() === (selectedClass?.subject ?? "").toLowerCase()) ??
        curriculumSubjects[0];
      setSubjectId(match.subject_id);
      setSubject(match.name);
      setChapterId("");
      setTopicId("");
    }
  }, [curriculumSubjects, subjectId, selectedClass]);

  const chaptersQuery = useQuery({
    queryKey: ["curriculum", "chapters", subjectId, boardId, gradeId, streamId],
    queryFn: () =>
      fetchSubjectChapters(subjectId, {
        boardId,
        gradeId,
        streamId: selectedGrade?.requires_stream ? streamId || null : null,
      }),
    enabled: Boolean(subjectId && boardId && gradeId),
  });
  const chapters = chaptersQuery.data ?? [];

  const topicsQuery = useQuery({
    queryKey: ["curriculum", "topics", chapterId],
    queryFn: () => fetchChapterTopics(chapterId),
    enabled: Boolean(chapterId),
  });
  const topics = topicsQuery.data ?? [];
  const selectedTopic = topics.find((t) => t.id === topicId) ?? null;

  const qTypesQuery = useQuery({
    queryKey: ["curriculum", "question-types"],
    queryFn: fetchQuestionTypes,
    staleTime: 300_000,
  });
  const supportedTypeCodes = selectedCurriculumSubject?.supported_question_types ?? ["mcq_single", "true_false", "fill_blank", "short_answer"];
  const availableQuestionTypes = (qTypesQuery.data ?? []).filter((qt) =>
    supportedTypeCodes.includes(qt.code)
  );

  const availableSkills = useMemo(() => {
    const topicSkills = selectedTopic?.skills ?? [];
    const preset = SKILLS_BY_SUBJECT[subject] ?? [];
    const combined = Array.from(new Set([...topicSkills, ...preset, ...selectedSkills]));
    return combined;
  }, [selectedTopic, subject, selectedSkills]);

  const skillAllocations = useMemo(
    () => buildSkillAllocations(selectedSkills, questionCount),
    [selectedSkills, questionCount]
  );

  const defaultTitle = `${subject} Skill Check`;

  const handleSelectClass = (nextClassId: string) => {
    setClassId(nextClassId);
    const match = classes.find((c) => c.id === nextClassId);
    if (match) {
      setSubject(match.subject);
      const gradeMatch = match.grade.match(/\b(1[0-2]|[1-9])\b/);
      if (gradeMatch && grades.length > 0) {
        const gObj = grades.find((g) => g.grade_number === Number(gradeMatch[1]));
        if (gObj) {
          setGradeId(gObj.id);
          setStreamId(gObj.requires_stream ? (gObj.available_streams[0]?.id ?? "") : "");
        }
      }
      setSelectedSkills([]);
    }
    setStepError(null);
  };

  const toggleSkill = (skill: string) => {
    setSelectedSkills((prev) =>
      prev.includes(skill) ? prev.filter((item) => item !== skill) : [...prev, skill]
    );
    setStepError(null);
  };

  const toggleQuestionType = (code: string) => {
    setSelectedQuestionTypes((prev) => {
      if (prev.includes(code)) {
        return prev.length > 1 ? prev.filter((item) => item !== code) : prev;
      }
      return [...prev, code];
    });
  };

  const handleAddCustomSkill = () => {
    const trimmed = customSkill.trim();
    if (!trimmed) return;
    if (!selectedSkills.includes(trimmed)) {
      setSelectedSkills((prev) => [...prev, trimmed]);
    }
    setCustomSkill("");
    setStepError(null);
  };

  const handleNext = () => {
    if (step === 1 && !selectedClass) {
      setStepError("Please choose a classroom before continuing.");
      return;
    }
    if (step === 2 && selectedSkills.length === 0) {
      setStepError("Select at least one skill so we can map your worksheet questions.");
      return;
    }
    if (step === 3 && (!Number.isFinite(questionCount) || questionCount < 5 || questionCount > 30)) {
      setStepError("Please choose between 5 and 30 questions.");
      return;
    }
    setStepError(null);
    setStep((prev) => Math.min(4, prev + 1));
  };

  const handleSave = async () => {
    if (!selectedClass) return;
    setStepError(null);
    setSaving(true);
    try {
      await onSaveDraft({
        title: title.trim() || defaultTitle,
        classId: selectedClass.id,
        className: selectedClass.name,
        grade: selectedGrade?.name ?? selectedClass.grade,
        subject,
        topic: (selectedTopic?.name ?? topic.trim()) || undefined,
        skills: selectedSkills,
        difficulty,
        questionCount,
        format: selectedQuestionTypes.every((t) => t === "mcq_single") ? "multiple_choice" : format,
        instructions: instructions.trim() || undefined,
        skillAllocations,
        status: "draft_blueprint",
        boardId: boardId || null,
        curriculumVersionId: selectedCurriculumSubject?.curriculum_version_id ?? null,
        gradeId: gradeId || null,
        streamId: selectedGrade?.requires_stream ? streamId || null : null,
        subjectId: subjectId || null,
        chapterId: chapterId || null,
        topicId: topicId || null,
        questionTypes: selectedQuestionTypes.length ? selectedQuestionTypes : ["mcq_single"],
      });
    } catch (error) {
      setStepError(
        error instanceof Error
          ? error.message
          : "We couldn't save this assessment draft. Your settings are still here. Please try again."
      );
    } finally {
      setSaving(false);
    }
  };

  if (classes.length === 0) {
    return (
      <Card>
        <CardContent className="p-6">
          <EmptyState
            icon={<Plus className="h-6 w-6" />}
            title="Create a classroom first"
            description="Every assessment belongs to a class so printed worksheets match your students."
            nextStep="Go to My Classes to create your first class, then return here."
            action={
              <>
                <Link to="/classes" className={buttonClasses({ variant: "primary", size: "sm" })}>
                  Go to My Classes
                </Link>
                <Button variant="outline" size="sm" onClick={onCancel}>
                  Back
                </Button>
              </>
            }
          />
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <GuidedStepper
        steps={BUILDER_STEPS}
        currentStep={step}
        onSelectStep={(target) => {
          setStepError(null);
          setStep(target);
        }}
      />

      <Card>
        <CardHeader>
          <CardTitle>Step {step} of 4: {BUILDER_STEPS[step - 1].title}</CardTitle>
          <CardDescription>{BUILDER_STEPS[step - 1].description}</CardDescription>
        </CardHeader>

        <CardContent className="space-y-5">
          {step === 1 && (
            <div className="space-y-5">
              <div className="grid gap-3 sm:grid-cols-2">
                {classes.map((cls) => {
                  const isSelected = cls.id === classId;
                  return (
                    <button
                      key={cls.id}
                      type="button"
                      onClick={() => handleSelectClass(cls.id)}
                      className={cn(
                        "flex items-start justify-between gap-3 rounded-2xl border p-4 text-left transition-all cursor-pointer",
                        isSelected
                          ? "border-sky bg-brand-soft/80 ring-2 ring-sky/15"
                          : "border-line bg-surface hover:border-sage-border hover:bg-sage-subtle/55"
                      )}
                    >
                      <div>
                        <p className="text-sm font-semibold text-ink">{cls.name}</p>
                        <p className="mt-0.5 text-xs text-ink-secondary">
                          {cls.grade} • {cls.subject} • Section {cls.section}
                        </p>
                      </div>
                      <span
                        className={cn(
                          "flex h-6 w-6 shrink-0 items-center justify-center rounded-full border",
                          isSelected ? "border-brand bg-brand text-white" : "border-line-strong bg-surface"
                        )}
                        aria-hidden="true"
                      >
                        {isSelected && <Check className="h-3.5 w-3.5" />}
                      </span>
                    </button>
                  );
                })}
              </div>

              <div className="grid gap-4 rounded-2xl border border-line bg-canvas/70 p-4 sm:grid-cols-2">
                <FormField id="cur-board" label="Education board">
                  <Select
                    id="cur-board"
                    value={boardId}
                    onChange={(e) => {
                      setBoardId(e.target.value);
                      setGradeId("");
                      setStreamId("");
                      setSubjectId("");
                      setChapterId("");
                      setTopicId("");
                    }}
                  >
                    {boards.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.code} — {b.state ? b.state : b.board_type === "national" ? "National" : "ICSE / ISC"}
                      </option>
                    ))}
                  </Select>
                </FormField>

                <FormField id="cur-grade" label="Class (1–12)">
                  <Select
                    id="cur-grade"
                    value={gradeId}
                    onChange={(e) => {
                      const nextId = e.target.value;
                      setGradeId(nextId);
                      const g = grades.find((x) => x.id === nextId);
                      setStreamId(g?.requires_stream ? (g.available_streams[0]?.id ?? "") : "");
                      setSubjectId("");
                      setChapterId("");
                      setTopicId("");
                    }}
                  >
                    {grades.map((g) => (
                      <option key={g.id} value={g.id}>{g.name}</option>
                    ))}
                  </Select>
                </FormField>

                {selectedGrade?.requires_stream && (
                  <FormField id="cur-stream" label="Academic stream (Classes 11–12)">
                    <Select
                      id="cur-stream"
                      value={streamId}
                      onChange={(e) => {
                        setStreamId(e.target.value);
                        setSubjectId("");
                        setChapterId("");
                        setTopicId("");
                      }}
                    >
                      {selectedGrade.available_streams.map((st) => (
                        <option key={st.id} value={st.id}>{st.name}</option>
                      ))}
                    </Select>
                  </FormField>
                )}

                <FormField id="cur-year" label="Academic year">
                  <Select
                    id="cur-year"
                    value={academicYear}
                    onChange={(e) => setAcademicYear(e.target.value)}
                  >
                    {(selectedBoard?.curriculum_versions ?? []).length > 0 ? (
                      selectedBoard!.curriculum_versions.map((cv) => (
                        <option key={cv.id} value={cv.academic_year}>
                          {cv.academic_year} (v{cv.version})
                        </option>
                      ))
                    ) : (
                      <option value="2026-2027">2026-2027</option>
                    )}
                  </Select>
                </FormField>
              </div>

              {selectedBoard?.notes && (
                <p className="rounded-xl border border-sage-border bg-sage-soft/50 px-3.5 py-2 text-xs text-sage-ink">
                  {selectedBoard.notes}
                </p>
              )}
            </div>
          )}

          {step === 2 && (
            <div className="space-y-5">
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField id="assessment-subject" label="Subject">
                  <Select
                    id="assessment-subject"
                    value={subjectId || subject}
                    onChange={(e) => {
                      const val = e.target.value;
                      const match = curriculumSubjects.find((s) => s.subject_id === val);
                      if (match) {
                        setSubjectId(match.subject_id);
                        setSubject(match.name);
                        setSelectedQuestionTypes(
                          match.supported_question_types.includes("mcq_single")
                            ? ["mcq_single"]
                            : [match.supported_question_types[0]]
                        );
                      } else {
                        setSubjectId("");
                        setSubject(val);
                      }
                      setChapterId("");
                      setTopicId("");
                      setSelectedSkills([]);
                    }}
                  >
                    {curriculumSubjects.length > 0
                      ? curriculumSubjects.map((s) => (
                          <option key={s.subject_id} value={s.subject_id}>
                            {s.name}{s.name_local ? ` (${s.name_local})` : ""}
                          </option>
                        ))
                      : SUBJECT_OPTIONS.map((opt) => (
                          <option key={opt} value={opt}>{opt}</option>
                        ))}
                  </Select>
                </FormField>

                {selectedCurriculumSubject && (
                  <div className="flex flex-col justify-end pb-1">
                    <div className="flex items-center gap-2 text-xs text-ink-secondary">
                      <span>Curriculum status:</span>
                      <StatusBadge
                        label={selectedCurriculumSubject.coverage_status}
                        tone={selectedCurriculumSubject.coverage_status === "VERIFIED" ? "sage" : "butter"}
                      />
                    </div>
                    {selectedCurriculumSubject.coverage_status !== "VERIFIED" && (
                      <p className="mt-1 text-[11px] text-ink-muted">
                        Imported foundational outline; official board page verification is in progress.
                      </p>
                    )}
                  </div>
                )}
              </div>

              {chapters.length > 0 && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <FormField id="cur-chapter" label="Chapter (optional)">
                    <Select
                      id="cur-chapter"
                      value={chapterId}
                      onChange={(e) => {
                        setChapterId(e.target.value);
                        setTopicId("");
                      }}
                    >
                      <option value="">All available chapters</option>
                      {chapters.map((ch) => (
                        <option key={ch.id} value={ch.id}>
                          Ch. {ch.chapter_number}: {ch.name}
                        </option>
                      ))}
                    </Select>
                  </FormField>

                  <FormField id="cur-topic" label="Topic (optional)">
                    <Select
                      id="cur-topic"
                      value={topicId}
                      onChange={(e) => {
                        const tid = e.target.value;
                        setTopicId(tid);
                        const tp = topics.find((t) => t.id === tid);
                        if (tp) {
                          setTopic(tp.name);
                          if (tp.skills.length > 0) {
                            setSelectedSkills((prev) => Array.from(new Set([...prev, ...tp.skills])));
                          }
                        }
                      }}
                      disabled={!chapterId || topics.length === 0}
                    >
                      <option value="">Any topic in chapter</option>
                      {topics.map((tp) => (
                        <option key={tp.id} value={tp.id}>{tp.name}</option>
                      ))}
                    </Select>
                  </FormField>
                </div>
              )}

              <FormField id="assessment-topic" label="Specific topic focus (optional)">
                <Input
                  id="assessment-topic"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="e.g. Equivalent fractions with unlike denominators"
                />
              </FormField>

              <div className="space-y-2.5">
                <p className="text-sm font-medium text-ink">
                  Select skills to check{" "}
                  <span className="text-xs font-normal text-ink-muted">({selectedSkills.length} selected)</span>
                </p>
                <div className="flex flex-wrap gap-2">
                  {availableSkills.map((skill) => {
                    const checked = selectedSkills.includes(skill);
                    return (
                      <button
                        key={skill}
                        type="button"
                        aria-pressed={checked}
                        onClick={() => toggleSkill(skill)}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors cursor-pointer",
                          checked
                            ? "border-brand bg-brand text-white shadow-card"
                            : "border-line-strong bg-surface text-ink-secondary hover:border-sky/60 hover:bg-brand-soft/40 hover:text-ink"
                        )}
                      >
                        {checked && <Check className="h-3.5 w-3.5" aria-hidden="true" />}
                        <span>{skill}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                <FormField id="custom-skill" label="Add another skill (optional)" className="flex-1">
                  <Input
                    id="custom-skill"
                    value={customSkill}
                    onChange={(e) => setCustomSkill(e.target.value)}
                    placeholder="e.g. Subtracting across zeros"
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        handleAddCustomSkill();
                      }
                    }}
                  />
                </FormField>
                <Button variant="outline" onClick={handleAddCustomSkill}>Add skill</Button>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-5">
              <FormField
                id="assessment-title"
                label="Assessment title"
                hint={`Leave blank to use "${defaultTitle}".`}
              >
                <Input
                  id="assessment-title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder={defaultTitle}
                />
              </FormField>

              <div className="space-y-2">
                <p className="text-sm font-medium text-ink">Difficulty level</p>
                <div className="grid gap-2.5 sm:grid-cols-5">
                  {FIVE_TIER_DIFFICULTIES.map((option) => {
                    const active = difficulty === option.value;
                    return (
                      <button
                        key={option.value}
                        type="button"
                        onClick={() => setDifficulty(option.value)}
                        className={cn(
                          "rounded-2xl border p-3 text-left transition-all cursor-pointer",
                          active
                            ? "border-sky bg-brand-soft/80 ring-2 ring-sky/15"
                            : "border-line bg-surface hover:border-lavender-border hover:bg-lavender-soft/35"
                        )}
                      >
                        <p className="text-xs font-semibold text-ink">{option.label}</p>
                        <p className="mt-1 text-[11px] leading-snug text-ink-secondary">
                          {option.description}
                        </p>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="space-y-2">
                <p className="text-sm font-medium text-ink">Question types (supported for {subject})</p>
                <div className="flex flex-wrap gap-2">
                  {availableQuestionTypes.map((qt) => {
                    const active = selectedQuestionTypes.includes(qt.code);
                    return (
                      <button
                        key={qt.code}
                        type="button"
                        aria-pressed={active}
                        onClick={() => toggleQuestionType(qt.code)}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors cursor-pointer",
                          active
                            ? "border-brand bg-brand text-white"
                            : "border-line-strong bg-surface text-ink-secondary hover:bg-sage-subtle/60"
                        )}
                      >
                        {active && <Check className="h-3.5 w-3.5" aria-hidden="true" />}
                        <span>{qt.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <FormField id="question-count" label="Number of questions" hint="5 to 30 questions.">
                  <Input
                    id="question-count"
                    type="number"
                    min={5}
                    max={30}
                    value={questionCount}
                    onChange={(e) => setQuestionCount(Number(e.target.value))}
                  />
                </FormField>

                <FormField id="assessment-format" label="Worksheet format">
                  <Select
                    id="assessment-format"
                    value={format}
                    onChange={(e) => setFormat(e.target.value as AssessmentFormat)}
                  >
                    <option value="multiple_choice">Multiple choice bubble sheet</option>
                    <option value="mixed">Mixed (bubbles + written lines)</option>
                  </Select>
                </FormField>
              </div>

              <FormField id="print-instructions" label="Instructions printed at the top (optional)">
                <Textarea
                  id="print-instructions"
                  value={instructions}
                  onChange={(e) => setInstructions(e.target.value)}
                />
              </FormField>
            </div>
          )}

          {step === 4 && selectedClass && (
            <AssessmentPreview
              data={{
                title: title.trim() || defaultTitle,
                className: selectedClass.name,
                grade: selectedGrade?.name ?? selectedClass.grade,
                subject,
                topic: topic.trim() || undefined,
                difficulty,
                questionCount,
                format,
                instructions: instructions.trim() || undefined,
                skillAllocations,
              }}
            />
          )}

          {stepError && (
            <p
              role="alert"
              className="rounded-lg border border-danger-border bg-danger-soft/70 px-3.5 py-2.5 text-xs font-medium text-danger"
            >
              {stepError}
            </p>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <Button
              variant="outline"
              disabled={saving}
              onClick={step === 1 ? onCancel : () => setStep((prev) => prev - 1)}
              leftIcon={<ArrowLeft className="h-4 w-4" />}
            >
              {step === 1 ? "Cancel" : "Previous step"}
            </Button>

            {step < 4 ? (
              <Button onClick={handleNext} rightIcon={<ArrowRight className="h-4 w-4" />}>
                Continue
              </Button>
            ) : (
              <Button
                onClick={() => { void handleSave(); }}
                loading={saving}
                leftIcon={<Save className="h-4 w-4" />}
              >
                Save draft layout
              </Button>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
