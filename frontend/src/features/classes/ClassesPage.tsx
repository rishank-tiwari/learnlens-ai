import { useMemo, useState } from "react";
import {
  ArrowRight,
  Pencil,
  Plus,
  Trash2,
  Upload,
  UserPlus,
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
  ConfirmationDialog,
  DataTable,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SearchInput,
  StatusBadge,
  useToast,
  type DataTableColumn,
} from "@/components/ui";
import { useWorkspace } from "@/context/WorkspaceContext";
import { cn } from "@/lib/cn";
import { BulkCsvImportModal } from "@/features/classes/BulkCsvImportModal";
import {
  ClassFormModal,
  type ClassFormValues,
} from "@/features/classes/ClassFormModal";
import {
  StudentFormModal,
  type StudentFormValues,
} from "@/features/classes/StudentFormModal";
import type { Classroom, Student } from "@/types";

export function ClassesPage() {
  const {
    classes,
    students,
    isLoading,
    isError,
    errorMessage,
    retryLoad,
    createClass,
    updateClass,
    deleteClass,
    addStudent,
    bulkAddStudents,
    updateStudent,
    deleteStudent,
  } = useWorkspace();
  const { showToast } = useToast();

  const [selectedClassId, setSelectedClassId] = useState<string | null>(null);
  const [classSearch, setClassSearch] = useState("");
  const [studentSearch, setStudentSearch] = useState("");

  const [classModalOpen, setClassModalOpen] = useState(false);
  const [editingClass, setEditingClass] = useState<Classroom | null>(null);
  const [deletingClass, setDeletingClass] = useState<Classroom | null>(null);
  const [deletingClassBusy, setDeletingClassBusy] = useState(false);

  const [studentModalOpen, setStudentModalOpen] = useState(false);
  const [editingStudent, setEditingStudent] = useState<Student | null>(null);
  const [deletingStudent, setDeletingStudent] = useState<Student | null>(null);
  const [deletingStudentBusy, setDeletingStudentBusy] = useState(false);

  const [csvModalOpen, setCsvModalOpen] = useState(false);

  const filteredClasses = useMemo(() => {
    const query = classSearch.trim().toLowerCase();
    if (!query) return classes;
    return classes.filter(
      (cls) =>
        cls.name.toLowerCase().includes(query) ||
        cls.subject.toLowerCase().includes(query) ||
        cls.grade.toLowerCase().includes(query) ||
        cls.section.toLowerCase().includes(query)
    );
  }, [classes, classSearch]);

  const activeClass = useMemo(() => {
    if (classes.length === 0) return null;
    if (selectedClassId) {
      const match = classes.find((cls) => cls.id === selectedClassId);
      if (match) return match;
    }
    return classes[0];
  }, [classes, selectedClassId]);

  const activeClassStudents = useMemo(() => {
    if (!activeClass) return [];
    return students
      .filter((s) => s.classId === activeClass.id)
      .sort((a, b) =>
        a.rollNumber.localeCompare(b.rollNumber, undefined, { numeric: true })
      );
  }, [activeClass, students]);

  const filteredStudents = useMemo(() => {
    const query = studentSearch.trim().toLowerCase();
    if (!query) return activeClassStudents;
    return activeClassStudents.filter(
      (s) =>
        s.fullName.toLowerCase().includes(query) ||
        s.rollNumber.toLowerCase().includes(query) ||
        (s.notes ?? "").toLowerCase().includes(query)
    );
  }, [activeClassStudents, studentSearch]);

  const handleSaveClass = async (values: ClassFormValues) => {
    if (editingClass) {
      await updateClass(editingClass.id, values);
      showToast({
        variant: "success",
        title: "Class updated",
        description: `Saved changes for ${values.name}.`,
      });
    } else {
      const created = await createClass(values);
      setSelectedClassId(created.id);
      showToast({
        variant: "success",
        title: "Class created",
        description: `${created.name} is saved. You can now add students.`,
      });
    }
    setEditingClass(null);
  };

  const handleConfirmDeleteClass = async () => {
    if (!deletingClass) return;
    const removedName = deletingClass.name;
    setDeletingClassBusy(true);
    try {
      await deleteClass(deletingClass.id);
      if (selectedClassId === deletingClass.id) setSelectedClassId(null);
      setDeletingClass(null);
      showToast({
        variant: "info",
        title: "Class removed",
        description: `${removedName} and its roster have been removed.`,
      });
    } catch (error) {
      showToast({
        variant: "error",
        title: "Could not delete class",
        description:
          error instanceof Error
            ? error.message
            : "Please try again in a moment.",
      });
    } finally {
      setDeletingClassBusy(false);
    }
  };

  const handleSaveStudent = async (values: StudentFormValues) => {
    if (!activeClass) return;
    if (editingStudent) {
      await updateStudent(editingStudent.id, values);
      showToast({
        variant: "success",
        title: "Student updated",
        description: `Updated details for ${values.fullName}.`,
      });
    } else {
      await addStudent({ classId: activeClass.id, ...values });
      showToast({
        variant: "success",
        title: "Student added",
        description: `${values.fullName} was saved to ${activeClass.name}.`,
      });
    }
    setEditingStudent(null);
  };

  const handleConfirmDeleteStudent = async () => {
    if (!deletingStudent) return;
    const name = deletingStudent.fullName;
    setDeletingStudentBusy(true);
    try {
      await deleteStudent(deletingStudent.id);
      setDeletingStudent(null);
      showToast({
        variant: "info",
        title: "Student removed",
        description: `${name} was removed from the class roster.`,
      });
    } catch (error) {
      showToast({
        variant: "error",
        title: "Could not remove student",
        description:
          error instanceof Error
            ? error.message
            : "Please try again in a moment.",
      });
    } finally {
      setDeletingStudentBusy(false);
    }
  };

  const handleBulkImport = async (
    rows: Array<{ rollNumber: string; fullName: string; notes?: string }>
  ) => {
    if (!activeClass) return;
    const count = await bulkAddStudents(activeClass.id, rows);
    showToast({
      variant: "success",
      title: "Roster uploaded",
      description: `Added ${count} ${count === 1 ? "student" : "students"} to ${activeClass.name}.`,
    });
  };

  const studentColumns: Array<DataTableColumn<Student>> = [
    {
      key: "roll",
      header: "Roll #",
      render: (student) => (
        <span className="inline-flex h-7 min-w-8 items-center justify-center rounded-lg border border-sage-border bg-sage-subtle px-2 text-xs font-bold tabular-nums text-sage-ink">
          {student.rollNumber}
        </span>
      ),
    },
    {
      key: "name",
      header: "Student name",
      render: (student) => (
        <div>
          <p className="font-medium text-ink">{student.fullName}</p>
          {student.notes && (
            <p className="text-xs text-ink-muted">{student.notes}</p>
          )}
        </div>
      ),
    },
    {
      key: "status",
      header: "Worksheet status",
      render: () => <StatusBadge label="No sheets yet" tone="neutral" />,
    },
    {
      key: "progress",
      header: "Progress",
      render: (student) => (
        <Link
          to={`/progress-tracking/${student.id}`}
          className="inline-flex items-center gap-1 text-xs font-semibold text-brand hover:text-brand-dark"
        >
          <span>View progress</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (student) => (
        <div className="inline-flex items-center justify-end gap-1">
          <button
            type="button"
            onClick={() => {
              setEditingStudent(student);
              setStudentModalOpen(true);
            }}
            aria-label={`Edit ${student.fullName}`}
            className="rounded-lg p-1.5 text-ink-muted hover:bg-sage-soft hover:text-ink cursor-pointer"
          >
            <Pencil className="h-4 w-4" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => setDeletingStudent(student)}
            aria-label={`Remove ${student.fullName}`}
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
        title="My Classes"
        description="Create your classes and manage student lists. Students do not need an app or account—they complete printed paper worksheets."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "My Classes" },
        ]}
        actions={
          <Button
            onClick={() => {
              setEditingClass(null);
              setClassModalOpen(true);
            }}
            disabled={isLoading || isError}
            leftIcon={<Plus className="h-4 w-4" />}
          >
            Create Class
          </Button>
        }
      />

      {isLoading ? (
        <LoadingState label="Loading your classes and student lists..." />
      ) : isError ? (
        <ErrorState
          title="We couldn't load your classes"
          description={
            errorMessage ??
            "Please make sure LearnLens is running and try again."
          }
          onRetry={() => {
            void retryLoad();
          }}
        />
      ) : classes.length === 0 ? (
        <Card>
          <CardContent className="p-6">
            <EmptyState
              tone="sage"
              icon={<Users className="h-6 w-6" />}
              title="Create your first class to get started"
              description="Group students by grade, subject, and section so printed worksheets and results stay organized automatically."
              nextStep="After creating a class, you can add students one by one or upload a CSV list."
              action={
                <Button
                  onClick={() => {
                    setEditingClass(null);
                    setClassModalOpen(true);
                  }}
                  leftIcon={<Plus className="h-4 w-4" />}
                >
                  Create Your First Class
                </Button>
              }
            />
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <section aria-label="Class list" className="space-y-3 lg:col-span-4">
            <SearchInput
              value={classSearch}
              onChange={setClassSearch}
              placeholder="Filter classes..."
              ariaLabel="Filter classes"
              className="sm:max-w-none"
            />

            <div className="space-y-2.5">
              {filteredClasses.length === 0 ? (
                <Card>
                  <CardContent className="p-5 text-center text-sm text-ink-muted">
                    No classes match "{classSearch}".
                  </CardContent>
                </Card>
              ) : (
                filteredClasses.map((cls) => {
                  const isActive = activeClass?.id === cls.id;
                  const count =
                    cls.studentCount ??
                    students.filter((s) => s.classId === cls.id).length;

                  return (
                    <button
                      key={cls.id}
                      type="button"
                      onClick={() => {
                        setSelectedClassId(cls.id);
                        setStudentSearch("");
                      }}
                      className={cn(
                        "w-full rounded-2xl border p-4 text-left transition-all cursor-pointer",
                        isActive
                          ? "border-sage-border bg-sage-soft shadow-card ring-2 ring-sage/60"
                          : "border-line bg-surface hover:border-sage-border hover:bg-sage-subtle/60"
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <h2 className="truncate text-sm font-semibold text-ink">
                            {cls.name}
                          </h2>
                          <p className="mt-0.5 text-xs text-ink-secondary">
                            {cls.grade} • {cls.subject}
                          </p>
                        </div>
                        <StatusBadge
                          label={`${count} ${count === 1 ? "student" : "students"}`}
                          tone={isActive ? "brand" : "neutral"}
                        />
                      </div>
                      <p className="mt-2.5 text-xs text-ink-muted">
                        Section {cls.section} • {cls.academicYear}
                      </p>
                    </button>
                  );
                })
              )}
            </div>
          </section>

          {activeClass && (
            <section
              aria-label="Selected class roster"
              className="space-y-4 lg:col-span-8"
            >
              <Card className="overflow-hidden">
                <CardHeader className="border-b border-line bg-sage-subtle/60 pb-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <CardTitle className="text-lg">{activeClass.name}</CardTitle>
                      <CardDescription>
                        {activeClass.grade} • {activeClass.subject} • Section{" "}
                        {activeClass.section} • Academic year {activeClass.academicYear}
                      </CardDescription>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          setEditingClass(activeClass);
                          setClassModalOpen(true);
                        }}
                        leftIcon={<Pencil className="h-3.5 w-3.5" />}
                      >
                        Edit class
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setDeletingClass(activeClass)}
                        className="text-danger hover:bg-danger-soft hover:text-danger"
                        leftIcon={<Trash2 className="h-3.5 w-3.5" />}
                      >
                        Delete
                      </Button>
                    </div>
                  </div>
                </CardHeader>

                <CardContent className="space-y-4 pt-5">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <SearchInput
                      value={studentSearch}
                      onChange={setStudentSearch}
                      placeholder="Search by name or roll #"
                      ariaLabel="Search students in class"
                    />
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setCsvModalOpen(true)}
                        leftIcon={<Upload className="h-3.5 w-3.5" />}
                      >
                        Bulk CSV upload
                      </Button>
                      <Button
                        size="sm"
                        onClick={() => {
                          setEditingStudent(null);
                          setStudentModalOpen(true);
                        }}
                        leftIcon={<UserPlus className="h-3.5 w-3.5" />}
                      >
                        Add student
                      </Button>
                    </div>
                  </div>

                  <DataTable
                    columns={studentColumns}
                    data={filteredStudents}
                    rowKey={(student) => student.id}
                    caption={`Student roster for ${activeClass.name}`}
                    emptyState={
                      studentSearch ? (
                        <p className="py-8 text-center text-sm text-ink-muted">
                          No students match "{studentSearch}".
                        </p>
                      ) : (
                        <EmptyState
                          compact
                          tone="butter"
                          icon={<UserPlus className="h-5 w-5" />}
                          title="No students in this class yet"
                          description="Add students one at a time or upload a simple CSV spreadsheet to build your roster quickly."
                          action={
                            <>
                              <Button
                                size="sm"
                                onClick={() => {
                                  setEditingStudent(null);
                                  setStudentModalOpen(true);
                                }}
                                leftIcon={<UserPlus className="h-3.5 w-3.5" />}
                              >
                                Add Student
                              </Button>
                              <Button
                                variant="secondary"
                                size="sm"
                                onClick={() => setCsvModalOpen(true)}
                                leftIcon={<Upload className="h-3.5 w-3.5" />}
                              >
                                Upload CSV
                              </Button>
                            </>
                          }
                          className="border-none bg-transparent py-6"
                        />
                      )
                    }
                  />
                </CardContent>
              </Card>
            </section>
          )}
        </div>
      )}

      <ClassFormModal
        open={classModalOpen}
        onClose={() => {
          setClassModalOpen(false);
          setEditingClass(null);
        }}
        editingClass={editingClass}
        onSave={handleSaveClass}
      />

      <StudentFormModal
        open={studentModalOpen}
        onClose={() => {
          setStudentModalOpen(false);
          setEditingStudent(null);
        }}
        existingStudents={activeClassStudents}
        editingStudent={editingStudent}
        onSave={handleSaveStudent}
      />

      <BulkCsvImportModal
        open={csvModalOpen}
        onClose={() => setCsvModalOpen(false)}
        classNameLabel={activeClass?.name ?? "this class"}
        existingStudents={activeClassStudents}
        onImport={handleBulkImport}
      />

      <ConfirmationDialog
        open={Boolean(deletingClass)}
        onClose={() => setDeletingClass(null)}
        onConfirm={() => {
          void handleConfirmDeleteClass();
        }}
        loading={deletingClassBusy}
        title="Delete class?"
        description={
          deletingClass
            ? `Are you sure you want to delete "${deletingClass.name}"? This will permanently remove its student list and saved assessment drafts.`
            : ""
        }
        confirmLabel="Delete class"
      />

      <ConfirmationDialog
        open={Boolean(deletingStudent)}
        onClose={() => setDeletingStudent(null)}
        onConfirm={() => {
          void handleConfirmDeleteStudent();
        }}
        loading={deletingStudentBusy}
        title="Remove student?"
        description={
          deletingStudent
            ? `Remove ${deletingStudent.fullName} (Roll #${deletingStudent.rollNumber}) from ${activeClass?.name ?? "this class"}?`
            : ""
        }
        confirmLabel="Remove student"
      />
    </div>
  );
}