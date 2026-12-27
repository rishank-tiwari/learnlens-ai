import { useEffect, useState, type FormEvent } from "react";
import { Button, FormField, Input, Modal, Select } from "@/components/ui";
import {
  GRADE_OPTIONS,
  SUBJECT_OPTIONS,
  getAcademicYearOptions,
  getDefaultAcademicYear,
} from "@/services/curriculum";
import type { Classroom } from "@/types";

export interface ClassFormValues {
  name: string;
  grade: string;
  subject: string;
  section: string;
  academicYear: string;
}

export interface ClassFormModalProps {
  open: boolean;
  onClose: () => void;
  editingClass?: Classroom | null;
  onSave: (values: ClassFormValues) => Promise<void>;
}

export function ClassFormModal({
  open,
  onClose,
  editingClass,
  onSave,
}: ClassFormModalProps) {
  const yearOptions = getAcademicYearOptions();

  const [grade, setGrade] = useState<string>(GRADE_OPTIONS[4]);
  const [subject, setSubject] = useState<string>(SUBJECT_OPTIONS[0]);
  const [section, setSection] = useState<string>("A");
  const [academicYear, setAcademicYear] = useState<string>(getDefaultAcademicYear());
  const [customName, setCustomName] = useState<string>("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    if (editingClass) {
      setGrade(editingClass.grade);
      setSubject(editingClass.subject);
      setSection(editingClass.section);
      setAcademicYear(editingClass.academicYear);
      setCustomName(editingClass.optionalLabel ?? editingClass.name);
    } else {
      setGrade(GRADE_OPTIONS[4]);
      setSubject(SUBJECT_OPTIONS[0]);
      setSection("A");
      setAcademicYear(getDefaultAcademicYear());
      setCustomName("");
    }
    setErrors({});
    setSubmitError(null);
    setSaving(false);
  }, [open, editingClass]);

  const suggestedName = `${grade} ${subject}${section.trim() ? ` — Section ${section.trim()}` : ""}`;

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const nextErrors: Record<string, string> = {};

    if (!grade.trim()) nextErrors.grade = "Please choose a grade level.";
    if (!subject.trim()) nextErrors.subject = "Please choose a subject.";
    if (!section.trim()) {
      nextErrors.section = "Please enter a section name (for example, A or Morning).";
    } else if (section.trim().length > 24) {
      nextErrors.section = "Keep the section name under 24 characters.";
    }
    if (!academicYear.trim()) {
      nextErrors.academicYear = "Please select an academic year.";
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setSubmitError(null);
    setSaving(true);
    try {
      await onSave({
        name: customName.trim() || suggestedName,
        grade: grade.trim(),
        subject: subject.trim(),
        section: section.trim(),
        academicYear: academicYear.trim(),
      });
      onClose();
    } catch (error) {
      setSubmitError(
        error instanceof Error
          ? error.message
          : "We couldn't save your changes. Your information has not been lost. Please try again."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={saving ? () => undefined : onClose}
      title={editingClass ? "Edit class details" : "Create a new class"}
      description="Enter the basic details below so worksheets and student lists stay organized."
      size="md"
      footer={
        <>
          <Button variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="class-form" loading={saving}>
            {editingClass ? "Save changes" : "Create class"}
          </Button>
        </>
      }
    >
      <form id="class-form" onSubmit={(e) => { void handleSubmit(e); }} className="space-y-4" noValidate>
        {submitError && (
          <p
            role="alert"
            className="rounded-xl border border-danger-border bg-danger-soft/80 px-3.5 py-2.5 text-xs font-medium text-danger"
          >
            {submitError}
          </p>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id="class-grade" label="Grade level" required error={errors.grade}>
            <Select id="class-grade" value={grade} onChange={(e) => setGrade(e.target.value)} disabled={saving}>
              {GRADE_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField id="class-subject" label="Subject" required error={errors.subject}>
            <Select id="class-subject" value={subject} onChange={(e) => setSubject(e.target.value)} disabled={saving}>
              {SUBJECT_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </Select>
          </FormField>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField
            id="class-section"
            label="Section name"
            required
            hint="For example: A, B, Red, or Period 2"
            error={errors.section}
          >
            <Input
              id="class-section"
              value={section}
              onChange={(e) => setSection(e.target.value)}
              placeholder="e.g. A"
              disabled={saving}
            />
          </FormField>

          <FormField
            id="class-year"
            label="Academic year"
            required
            error={errors.academicYear}
          >
            <Select
              id="class-year"
              value={academicYear}
              onChange={(e) => setAcademicYear(e.target.value)}
              disabled={saving}
            >
              {yearOptions.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </Select>
          </FormField>
        </div>

        <FormField
          id="class-display-name"
          label="Class label (optional)"
          hint={`Leave blank to use "${suggestedName}".`}
        >
          <Input
            id="class-display-name"
            value={customName}
            onChange={(e) => setCustomName(e.target.value)}
            placeholder={suggestedName}
            disabled={saving}
          />
        </FormField>
      </form>
    </Modal>
  );
}