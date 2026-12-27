import { useEffect, useState, type FormEvent } from "react";
import { Button, FormField, Input, Modal, Textarea } from "@/components/ui";
import type { Student } from "@/types";

export interface StudentFormValues {
  rollNumber: string;
  fullName: string;
  notes?: string;
}

export interface StudentFormModalProps {
  open: boolean;
  onClose: () => void;
  existingStudents: Student[];
  editingStudent?: Student | null;
  onSave: (values: StudentFormValues) => Promise<void>;
}

export function StudentFormModal({
  open,
  onClose,
  existingStudents,
  editingStudent,
  onSave,
}: StudentFormModalProps) {
  const [rollNumber, setRollNumber] = useState("");
  const [fullName, setFullName] = useState("");
  const [notes, setNotes] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    if (editingStudent) {
      setRollNumber(editingStudent.rollNumber);
      setFullName(editingStudent.fullName);
      setNotes(editingStudent.notes ?? "");
    } else {
      setRollNumber("");
      setFullName("");
      setNotes("");
    }
    setErrors({});
    setSubmitError(null);
    setSaving(false);
  }, [open, editingStudent]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const nextErrors: Record<string, string> = {};
    const trimmedRoll = rollNumber.trim();
    const trimmedName = fullName.trim();

    if (!trimmedRoll) {
      nextErrors.rollNumber = "Please enter a roll number or student ID.";
    } else {
      const duplicate = existingStudents.some(
        (s) =>
          s.id !== editingStudent?.id &&
          s.rollNumber.trim().toLowerCase() === trimmedRoll.toLowerCase()
      );
      if (duplicate) {
        nextErrors.rollNumber =
          "This roll number is already used in this class. Please choose another.";
      }
    }

    if (!trimmedName) {
      nextErrors.fullName = "Please enter the student's full name.";
    } else if (trimmedName.length < 2) {
      nextErrors.fullName = "Please enter at least 2 characters for the name.";
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setSubmitError(null);
    setSaving(true);
    try {
      await onSave({
        rollNumber: trimmedRoll,
        fullName: trimmedName,
        notes: notes.trim() || undefined,
      });
      onClose();
    } catch (error) {
      setSubmitError(
        error instanceof Error
          ? error.message
          : "We couldn't save this student. Your information has not been lost. Please try again."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={saving ? () => undefined : onClose}
      title={editingStudent ? "Edit student" : "Add student"}
      description="Students appear on printed answer sheets and do not need an app or account."
      size="md"
      footer={
        <>
          <Button variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="student-form" loading={saving}>
            {editingStudent ? "Save changes" : "Add student"}
          </Button>
        </>
      }
    >
      <form id="student-form" onSubmit={(e) => { void handleSubmit(e); }} className="space-y-4" noValidate>
        {submitError && (
          <p
            role="alert"
            className="rounded-xl border border-danger-border bg-danger-soft/80 px-3.5 py-2.5 text-xs font-medium text-danger"
          >
            {submitError}
          </p>
        )}

        <FormField
          id="student-roll"
          label="Roll number / ID"
          required
          hint="Used to keep printed answer sheets sorted correctly."
          error={errors.rollNumber}
        >
          <Input
            id="student-roll"
            value={rollNumber}
            onChange={(e) => setRollNumber(e.target.value)}
            placeholder="e.g. 01"
            disabled={saving}
          />
        </FormField>

        <FormField
          id="student-name"
          label="Full name"
          required
          error={errors.fullName}
        >
          <Input
            id="student-name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Enter student name"
            disabled={saving}
          />
        </FormField>

        <FormField
          id="student-notes"
          label="Teacher note (optional)"
          hint="For example, seating reminder or learning preference."
        >
          <Textarea
            id="student-notes"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Optional note visible only to you"
            disabled={saving}
          />
        </FormField>
      </form>
    </Modal>
  );
}