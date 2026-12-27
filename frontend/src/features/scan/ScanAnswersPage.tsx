import { useMemo, useState } from "react";
import {
  Camera,
  CheckCircle2,
  FileImage,
  FileText,
  QrCode,
  ScanLine,
  Trash2,
  UserCheck,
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
  FileUpload,
  FormField,
  PageHeader,
  ProgressIndicator,
  Select,
  StatusBadge,
  buttonClasses,
  useToast,
  type DataTableColumn,
} from "@/components/ui";
import { useWorkspace } from "@/context/WorkspaceContext";
import { CameraCaptureModal } from "@/features/scan/CameraCaptureModal";
import { formatFileSize } from "@/services/curriculum";
import type { ScanSheetItem } from "@/types";

export function ScanAnswersPage() {
  const {
    classes,
    students,
    assessments,
    scanQueue,
    addScanSheets,
    assignScanStudentManually,
    removeScanSheet,
    clearScanQueue,
  } = useWorkspace();
  const { showToast } = useToast();

  const [selectedAssessmentId, setSelectedAssessmentId] = useState<string>(
    assessments[0]?.id ?? ""
  );
  const [cameraOpen, setCameraOpen] = useState(false);
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);

  const selectedAssessment = assessments.find((a) => a.id === selectedAssessmentId);

  const matchingStudents = useMemo(() => {
    if (selectedAssessment) {
      return students.filter((s) => s.classId === selectedAssessment.classId);
    }
    return students;
  }, [selectedAssessment, students]);

  const processedCount = scanQueue.filter(
    (item) => item.status === "needs_review" || item.status === "confirmed"
  ).length;

  const handleFilesSelected = (files: File[]) => {
    const newItems = files.map((file) => ({
      assessmentId: selectedAssessmentId || null,
      fileName: file.name,
      fileSizeBytes: file.size,
      mimeType: file.type,
      source: "upload" as const,
      previewUrl: file.type.startsWith("image/")
        ? URL.createObjectURL(file)
        : undefined,
      status: "queued" as const,
      qrStatus: "pending" as const,
      omrStatus: "pending" as const,
      matchedStudentId: null,
      uncertainQuestionNumbers: [],
    }));
    addScanSheets(newItems);
    showToast({
      variant: "info",
      title: `${files.length} ${files.length === 1 ? "sheet" : "sheets"} added to queue`,
      description:
        "Automatic QR and bubble reading will begin once the scanning service is connected.",
    });
  };

  const handleCameraCapture = (file: File, previewUrl: string) => {
    addScanSheets([
      {
        assessmentId: selectedAssessmentId || null,
        fileName: file.name,
        fileSizeBytes: file.size,
        mimeType: file.type,
        source: "camera",
        previewUrl,
        status: "queued",
        qrStatus: "pending",
        omrStatus: "pending",
        matchedStudentId: null,
        uncertainQuestionNumbers: [],
      },
    ]);
    showToast({
      variant: "success",
      title: "Photo added to queue",
      description: "Ready for scanning once automatic processing is connected.",
    });
  };

  const queueColumns: Array<DataTableColumn<ScanSheetItem>> = [
    {
      key: "sheet",
      header: "Worksheet file",
      render: (item) => (
        <div className="flex items-center gap-3">
          {item.previewUrl ? (
            <img
              src={item.previewUrl}
              alt={item.fileName}
              className="h-10 w-10 rounded-md border border-line object-cover shrink-0"
            />
          ) : (
            <div className="flex h-10 w-10 items-center justify-center rounded-md border border-line bg-surface-subtle text-ink-muted shrink-0">
              {item.mimeType === "application/pdf" ? (
                <FileText className="h-5 w-5" aria-hidden="true" />
              ) : (
                <FileImage className="h-5 w-5" aria-hidden="true" />
              )}
            </div>
          )}
          <div className="min-w-0">
            <p className="truncate font-medium text-ink max-w-[200px] sm:max-w-[260px]">
              {item.fileName}
            </p>
            <p className="text-xs text-ink-muted">
              {formatFileSize(item.fileSizeBytes)} •{" "}
              {item.source === "camera" ? "Camera photo" : "Uploaded file"}
            </p>
          </div>
        </div>
      ),
    },
    {
      key: "qr",
      header: "Student match (QR)",
      render: (item) =>
        item.qrStatus === "manual" ? (
          <StatusBadge label="Selected manually" tone="brand" />
        ) : (
          <StatusBadge label="Pending scan" tone="neutral" />
        ),
    },
    {
      key: "omr",
      header: "Answer reading",
      render: () => <StatusBadge label="Awaiting scanner" tone="neutral" />,
    },
    {
      key: "manual",
      header: "Assign student",
      render: (item) =>
        matchingStudents.length > 0 ? (
          <Select
            aria-label={`Assign student for ${item.fileName}`}
            value={item.matchedStudentId ?? ""}
            onChange={(e) =>
              assignScanStudentManually(item.id, e.target.value || null)
            }
            className="h-9 min-w-[165px] text-xs"
          >
            <option value="">Wait for QR scan</option>
            {matchingStudents.map((stu) => (
              <option key={stu.id} value={stu.id}>
                #{stu.rollNumber} — {stu.fullName}
              </option>
            ))}
          </Select>
        ) : (
          <span className="text-xs text-ink-muted">Add students first</span>
        ),
    },
    {
      key: "actions",
      header: "Remove",
      align: "right",
      render: (item) => (
        <button
          type="button"
          onClick={() => removeScanSheet(item.id)}
          aria-label={`Remove ${item.fileName}`}
          className="rounded-md p-1.5 text-ink-muted hover:bg-danger-soft hover:text-danger cursor-pointer"
        >
          <Trash2 className="h-4 w-4" aria-hidden="true" />
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Scan Answers"
        description="Upload photographs or scans of completed paper worksheets. Sheets stay queued here until automatic QR identification and answer reading are connected."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Scan Answers" },
        ]}
        actions={
          <Button
            variant="outline"
            onClick={() => setCameraOpen(true)}
            leftIcon={<Camera className="h-4 w-4" />}
          >
            Use camera
          </Button>
        }
      />

      <div className="rounded-2xl border border-butter-border bg-butter-soft px-4 py-3 text-xs leading-relaxed text-butter-ink">
        <span className="font-semibold">Good to know:</span>{" "}
        You can practice uploading files or taking a photo right now. Automatic QR reading and bubble grading are not active yet, so no scan scores are created.
      </div>

      {/* Upload & Capture Area */}
      <Card>
        <CardHeader>
          <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <CardTitle>Add completed answer sheets</CardTitle>
              <CardDescription>
                Choose the assessment if you have created one, then drop photos or PDFs below.
              </CardDescription>
            </div>
            <FormField
              id="scan-assessment"
              label="Assessment (optional)"
              className="w-full sm:w-64"
            >
              <Select
                id="scan-assessment"
                value={selectedAssessmentId}
                onChange={(e) => setSelectedAssessmentId(e.target.value)}
              >
                <option value="">Not linked yet</option>
                {assessments.map((asm) => (
                  <option key={asm.id} value={asm.id}>
                    {asm.title} ({asm.className})
                  </option>
                ))}
              </Select>
            </FormField>
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          <FileUpload
            accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf"
            multiple
            maxFileSizeMb={15}
            title="Drag and drop worksheet photos or PDFs here"
            description="Keep sheets flat, bright, and uncropped so names and answer bubbles stay easy to read."
            formatHint="Supported formats: JPG, PNG, WEBP, or PDF • Max 15 MB per file"
            buttonLabel="Select worksheet files"
            onFilesSelected={handleFilesSelected}
          />

          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
            <span>
              Tip: Photograph one sheet at a time or scan a stack into a single PDF.
            </span>
            <button
              type="button"
              onClick={() => setCameraOpen(true)}
              className="inline-flex items-center gap-1.5 font-semibold text-brand hover:text-brand-dark cursor-pointer"
            >
              <Camera className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Open camera instead</span>
            </button>
          </div>
        </CardContent>
      </Card>

      {/* Scan Progress + Queue */}
      <Card>
        <CardHeader className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle>Uploaded sheets queue</CardTitle>
              <CardDescription>
                Track sheet status and manually match a student whenever a sheet code cannot be read.
              </CardDescription>
            </div>
            {scanQueue.length > 0 && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setConfirmClearOpen(true)}
                className="text-danger hover:bg-danger-soft hover:text-danger"
              >
                Clear queue
              </Button>
            )}
          </div>

          {scanQueue.length > 0 && (
            <ProgressIndicator
              label="Sheets processed"
              current={processedCount}
              total={scanQueue.length}
              helperText="Waiting for the scanning service to process queued sheets. No results have been fabricated."
            />
          )}
        </CardHeader>

        <CardContent>
          <DataTable
            columns={queueColumns}
            data={scanQueue}
            rowKey={(item) => item.id}
            caption="Queued answer sheets"
            emptyState={
              <EmptyState
                compact
                tone="butter" icon={<ScanLine className="h-5 w-5" />}
                title="No answer sheets queued yet"
                description="Upload worksheet photos or capture one with your camera to see them listed here."
                className="border-none bg-transparent py-6"
              />
            }
          />
        </CardContent>
      </Card>

      {/* Review Panels (QR Status, Uncertain Answers, Confirm Results) */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <QrCode className="h-4.5 w-4.5 text-brand" aria-hidden="true" />
              <CardTitle className="text-base">Student identification check</CardTitle>
            </div>
            <CardDescription>
              If a printed sheet code is smudged or folded, you can select the student manually here.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {classes.length === 0 ? (
              <EmptyState
                compact
                tone="sage" icon={<UserCheck className="h-5 w-5" />}
                title="No class rosters yet"
                description="Add your classes and students so manual student matching is ready when needed."
                action={
                  <Link
                    to="/classes"
                    className={buttonClasses({ variant: "secondary", size: "sm" })}
                  >
                    Go to My Classes
                  </Link>
                }
              />
            ) : (
              <EmptyState
                compact
                tone="sage" icon={<UserCheck className="h-5 w-5" />}
                title="No unmatched sheets"
                description="Any sheet whose printed code cannot be matched automatically will appear here for one-click student selection."
              />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4.5 w-4.5 text-brand" aria-hidden="true" />
              <CardTitle className="text-base">Uncertain answers review</CardTitle>
            </div>
            <CardDescription>
              Double-check faint pencil marks or erased bubbles before finalizing results.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <EmptyState
              compact
              tone="butter" icon={<ScanLine className="h-5 w-5" />}
              title="Nothing to review right now"
              description="Once answer sheets are read, any unclear marks will be highlighted here for your confirmation."
            />
            <div className="flex items-center justify-between gap-3 border-t border-line pt-4">
              <p className="text-xs text-ink-muted">
                Confirmation becomes available after sheets are scanned.
              </p>
              <Button disabled>Confirm results</Button>
            </div>
          </CardContent>
        </Card>
      </div>

      <CameraCaptureModal
        open={cameraOpen}
        onClose={() => setCameraOpen(false)}
        onCapture={handleCameraCapture}
      />

      <ConfirmationDialog
        open={confirmClearOpen}
        onClose={() => setConfirmClearOpen(false)}
        onConfirm={() => {
          clearScanQueue();
          setConfirmClearOpen(false);
          showToast({
            variant: "info",
            title: "Queue cleared",
            description: "All queued worksheet files were removed from this page.",
          });
        }}
        title="Clear uploaded queue?"
        description="Remove all uploaded worksheet files from the current queue? This does not delete any classes or assessments."
        confirmLabel="Clear queue"
      />
    </div>
  );
}