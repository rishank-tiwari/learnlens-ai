import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Download,
  Eye,
  QrCode,
  ScanLine,
  Trash2,
  UploadCloud,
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
  PageHeader,
  Select,
  StatusBadge,
  buttonClasses,
  useToast,
  type DataTableColumn,
} from "@/components/ui";
import { CameraCaptureModal } from "@/features/scan/CameraCaptureModal";
import {
  applyOmrCorrectionsApi,
  confirmOmrScanApi,
  deleteOmrScanApi,
  fetchOmrScansApi,
  getScanReportPdfUrl,
  uploadOmrScanApi,
  type OmrDetectionItem,
  type OmrScanRecord,
} from "@/services/api";

const MAX_UPLOAD_BYTES = 3.5 * 1024 * 1024;
const MAX_IMAGE_EDGE = 1900;

async function compressImageIfNeeded(file: File): Promise<File> {
  if (file.size <= MAX_UPLOAD_BYTES || !file.type.startsWith("image/")) {
    return file;
  }
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, MAX_IMAGE_EDGE / Math.max(bitmap.width, bitmap.height));
  const targetW = Math.max(1, Math.round(bitmap.width * scale));
  const targetH = Math.max(1, Math.round(bitmap.height * scale));
  const canvas = document.createElement("canvas");
  canvas.width = targetW;
  canvas.height = targetH;
  const ctx = canvas.getContext("2d");
  if (!ctx) return file;
  ctx.drawImage(bitmap, 0, 0, targetW, targetH);
  bitmap.close();

  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, "image/jpeg", 0.86)
  );
  if (!blob) return file;
  const safeName = file.name.replace(/\.[^.]+$/, "") + ".jpg";
  return new File([blob], safeName, { type: "image/jpeg" });
}

function detectionBadge(det: OmrDetectionItem) {
  if (det.teacher_corrected) return <StatusBadge label="Corrected" tone="brand" />;
  if (det.status === "marked") return <StatusBadge label="Marked" tone="sage" />;
  if (det.status === "blank") return <StatusBadge label="Blank" tone="neutral" />;
  if (det.status === "multiple_marked") return <StatusBadge label="Multiple marks" tone="danger" />;
  return <StatusBadge label="Low confidence" tone="butter" />;
}

function scanStatusBadge(status: OmrScanRecord["status"]) {
  if (status === "confirmed") return <StatusBadge label="Confirmed" tone="sage" />;
  if (status === "ready_to_confirm") return <StatusBadge label="Ready to confirm" tone="brand" />;
  if (status === "needs_review") return <StatusBadge label="Needs review" tone="butter" />;
  return <StatusBadge label="Failed" tone="danger" />;
}

export function ScanAnswersPage() {
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const [cameraOpen, setCameraOpen] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [scanError, setScanError] = useState<string | null>(null);
  const [activeScanId, setActiveScanId] = useState<string | null>(null);
  const [busyQuestionId, setBusyQuestionId] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [deletingScan, setDeletingScan] = useState<OmrScanRecord | null>(null);
  const [deletingBusy, setDeletingBusy] = useState(false);

  const scansQuery = useQuery({
    queryKey: ["worksheets", "scans"],
    queryFn: () => fetchOmrScansApi(),
  });

  const scans = scansQuery.data ?? [];
  const activeScan = useMemo(() => {
    if (activeScanId) {
      return scans.find((s) => s.id === activeScanId) ?? scans[0] ?? null;
    }
    return scans[0] ?? null;
  }, [activeScanId, scans]);

  const refreshScans = async () => {
    await queryClient.invalidateQueries({ queryKey: ["worksheets", "scans"] });
  };

  const processFile = async (file: File) => {
    setScanError(null);
    setScanning(true);
    try {
      const prepared = await compressImageIfNeeded(file);
      const record = await uploadOmrScanApi(prepared);
      await refreshScans();
      setActiveScanId(record.id);
      showToast({
        variant: record.review_required_count > 0 ? "warning" : "success",
        title:
          record.review_required_count > 0
            ? `Sheet scanned — ${record.review_required_count} item(s) need review`
            : "Sheet scanned successfully",
        description: `${record.student_name} (Roll ${record.roll_number}) matched via QR code.`,
      });
    } catch (error) {
      const msg =
        error instanceof Error
          ? error.message
          : "Could not read this OMR sheet. Please check lighting and ensure all 4 corner squares are visible.";
      setScanError(msg);
      showToast({
        variant: "error",
        title: "Scan could not be completed",
        description: msg,
      });
    } finally {
      setScanning(false);
    }
  };

  const handleFilesSelected = (files: File[]) => {
    if (scanning) return;
    const imageFile = files[0];
    if (!imageFile) return;
    void processFile(imageFile);
  };

  const handleCameraCapture = (file: File) => {
    setCameraOpen(false);
    void processFile(file);
  };

  const handleManualCorrection = async (
    scan: OmrScanRecord,
    questionId: string,
    value: string
  ) => {
    setBusyQuestionId(questionId);
    setScanError(null);
    try {
      const selectedOption =
        value === "" ? null : (value as "A" | "B" | "C" | "D");
      await applyOmrCorrectionsApi(scan.id, [
        { question_id: questionId, selected_option: selectedOption },
      ]);
      await refreshScans();
      showToast({
        variant: "success",
        title: "Answer updated",
        description: "Score and review count were recalculated.",
      });
    } catch (error) {
      const msg =
        error instanceof Error ? error.message : "Could not save correction.";
      setScanError(msg);
    } finally {
      setBusyQuestionId(null);
    }
  };

  const handleConfirm = async (scan: OmrScanRecord) => {
    setConfirming(true);
    setScanError(null);
    try {
      await confirmOmrScanApi(scan.id);
      await refreshScans();
      showToast({
        variant: "success",
        title: "Evaluation confirmed",
        description: `Final score recorded for ${scan.student_name}: ${scan.evaluation.total_marks}/${scan.evaluation.max_marks} (${scan.evaluation.percentage}%).`,
      });
    } catch (error) {
      const msg =
        error instanceof Error ? error.message : "Could not confirm evaluation.";
      setScanError(msg);
    } finally {
      setConfirming(false);
    }
  };

  const handleDeleteConfirmed = async () => {
    if (!deletingScan) return;
    setDeletingBusy(true);
    try {
      await deleteOmrScanApi(deletingScan.id);
      if (activeScanId === deletingScan.id) setActiveScanId(null);
      setDeletingScan(null);
      await refreshScans();
      showToast({
        variant: "info",
        title: "Scan deleted",
        description: "The evaluation record was removed cleanly.",
      });
    } catch (error) {
      setScanError(
        error instanceof Error ? error.message : "Could not delete scan."
      );
    } finally {
      setDeletingBusy(false);
    }
  };

  const resultByQuestion = useMemo(() => {
    const map = new Map<string, OmrScanRecord["evaluation"]["question_results"][number]>();
    for (const r of activeScan?.evaluation.question_results ?? []) {
      map.set(r.question_id, r);
    }
    return map;
  }, [activeScan]);

  const detectionColumns: Array<DataTableColumn<OmrDetectionItem>> = [
    {
      key: "q",
      header: "Q#",
      render: (d) => (
        <span className="font-semibold tabular-nums text-ink">Q{d.question_order}</span>
      ),
    },
    {
      key: "status",
      header: "Detection",
      render: (d) => (
        <div className="space-y-1">
          {detectionBadge(d)}
          {d.status === "multiple_marked" && d.marked_options.length > 0 && (
            <p className="text-[11px] text-danger">Marked: {d.marked_options.join(", ")}</p>
          )}
        </div>
      ),
    },
    {
      key: "conf",
      header: "Confidence",
      render: (d) => {
        const pct = Math.round(d.confidence * 100);
        return (
          <div className="w-24 space-y-1">
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-subtle">
              <div
                className={
                  pct >= 75
                    ? "h-full bg-sage-ink"
                    : pct >= 50
                      ? "h-full bg-butter-ink"
                      : "h-full bg-danger"
                }
                style={{ width: `${pct}%` }}
              />
            </div>
            <p className="text-[11px] tabular-nums text-ink-muted">{pct}%</p>
          </div>
        );
      },
    },
    {
      key: "scores",
      header: "Bubble fill (A–D)",
      render: (d) => (
        <div className="flex flex-wrap gap-1 font-mono text-[10px] text-ink-secondary">
          {(["A", "B", "C", "D"] as const).map((k) => {
            const val = Math.round((d.bubble_scores[k] ?? 0) * 100);
            return (
              <span
                key={k}
                className="rounded border border-line bg-surface-subtle px-1.5 py-0.5 tabular-nums"
              >
                {k}:{val}%
              </span>
            );
          })}
        </div>
      ),
    },
    {
      key: "override",
      header: "Final answer",
      render: (d) =>
        activeScan && activeScan.status !== "confirmed" ? (
          <Select
            aria-label={`Final answer for Question ${d.question_order}`}
            value={d.final_option ?? ""}
            disabled={busyQuestionId === d.question_id}
            onChange={(e) => {
              void handleManualCorrection(activeScan, d.question_id, e.target.value);
            }}
            className="h-8 w-28 text-xs"
          >
            <option value="">Blank</option>
            <option value="A">A</option>
            <option value="B">B</option>
            <option value="C">C</option>
            <option value="D">D</option>
          </Select>
        ) : (
          <span className="font-semibold text-ink">
            {d.final_option ?? "Blank"}
            {d.teacher_corrected ? " *" : ""}
          </span>
        ),
    },
    {
      key: "outcome",
      header: "Result",
      render: (d) => {
        const res = resultByQuestion.get(d.question_id);
        if (!res) return null;
        if (res.outcome === "correct") {
          return <StatusBadge label={`Correct (${res.correct_option})`} tone="sage" />;
        }
        if (res.outcome === "incorrect") {
          return <StatusBadge label={`Wrong (Key ${res.correct_option})`} tone="danger" />;
        }
        if (res.outcome === "needs_review") {
          return <StatusBadge label="Review required" tone="butter" />;
        }
        return <StatusBadge label={`Blank (Key ${res.correct_option})`} tone="neutral" />;
      },
    },
  ];

  const historyColumns: Array<DataTableColumn<OmrScanRecord>> = [
    {
      key: "student",
      header: "Student",
      render: (row) => (
        <div>
          <p className="font-medium text-ink">
            {row.student_name}{" "}
            <span className="text-xs font-normal text-ink-muted">(Roll {row.roll_number})</span>
          </p>
          <p className="text-xs text-ink-muted">{row.assessment_title}</p>
        </div>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => scanStatusBadge(row.status),
    },
    {
      key: "score",
      header: "Score",
      render: (row) => (
        <span className="font-semibold tabular-nums text-ink">
          {row.evaluation.total_marks}/{row.evaluation.max_marks} ({row.evaluation.percentage}%)
        </span>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (row) => (
        <div className="inline-flex items-center gap-1.5">
          <Button
            variant={activeScan?.id === row.id ? "secondary" : "outline"}
            size="sm"
            onClick={() => setActiveScanId(row.id)}
            leftIcon={<Eye className="h-3.5 w-3.5" />}
          >
            Open
          </Button>
          <a
            href={getScanReportPdfUrl(row.id)}
            target="_blank"
            rel="noreferrer"
            className={buttonClasses({ variant: "outline", size: "sm" })}
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>PDF</span>
          </a>
          <button
            type="button"
            onClick={() => setDeletingScan(row)}
            aria-label={`Delete scan for ${row.student_name}`}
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
        title="Scan & Evaluate"
        description="Upload a completed LearnLens OMR answer sheet photo. We decode its opaque QR reference, align the four black corner squares, detect MCQ bubbles locally, and flag any unclear marks for your review."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Scan Answers" },
        ]}
        actions={
          <div className="flex flex-wrap gap-2">
            <Link
              to="/assessments"
              className={buttonClasses({ variant: "outline", size: "md" })}
            >
              Print OMR sheets
            </Link>
            <Button
              onClick={() => setCameraOpen(true)}
              loading={scanning}
              leftIcon={<Camera className="h-4 w-4" />}
            >
              Use camera
            </Button>
          </div>
        }
      />

      <div className="rounded-2xl border border-sage-border bg-sage-soft/50 px-4 py-3 text-xs leading-relaxed text-sage-ink">
        <span className="font-semibold">Privacy & accuracy guarantee:</span>{" "}
        Images are processed locally in memory and are <strong>not</strong> stored permanently or sent to external AI services. Ambiguous, faint, or multi-marked bubbles are never guessed automatically. Single-answer MCQs only — short-answer and handwritten responses are graded manually.
      </div>

      {/* Upload Area */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <UploadCloud className="h-5 w-5 text-brand" aria-hidden="true" />
            <span>Upload completed OMR answer sheet</span>
          </CardTitle>
          <CardDescription>
            Student and assessment are identified securely from the printed QR token—no manual linking required. Large phone photos are automatically compressed before upload.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className={scanning ? "pointer-events-none opacity-65" : undefined}>
          <FileUpload
            accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
            multiple={false}
            maxFileSizeMb={15}
            title={
              scanning
                ? "Decoding QR code, aligning corners & reading bubbles…"
                : "Drag and drop a completed OMR sheet photo here"
            }
            description="Keep all four black corner squares and the top-right QR code visible on a contrasting surface."
            formatHint="Supported: JPG, PNG, WEBP • Auto-compressed under 4 MB for fast scanning"
            buttonLabel={scanning ? "Scanning…" : "Select OMR photo"}
            onFilesSelected={handleFilesSelected}
          />
          </div>
          {scanError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-danger-border bg-danger-soft/80 px-3.5 py-2.5 text-xs text-danger"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{scanError}</span>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Active Scan Review & Evaluation */}
      {activeScan && (
        <Card className="border-brand-border/70">
          <CardHeader className="space-y-4 border-b border-line bg-surface-subtle/50">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <QrCode className="h-4.5 w-4.5 text-brand" aria-hidden="true" />
                  <CardTitle>
                    {activeScan.student_name} (Roll {activeScan.roll_number})
                  </CardTitle>
                  {scanStatusBadge(activeScan.status)}
                </div>
                <CardDescription>
                  {activeScan.assessment_title} • {activeScan.class_name} • Ref{" "}
                  <span className="font-mono">{activeScan.qr_token_preview}…</span> •{" "}
                  Rotation: {activeScan.quality_metrics.rotation_applied_deg ?? 0}° •{" "}
                  {activeScan.quality_metrics.elapsed_ms ?? 0} ms
                </CardDescription>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <a
                  href={getScanReportPdfUrl(activeScan.id)}
                  target="_blank"
                  rel="noreferrer"
                  className={buttonClasses({ variant: "outline", size: "sm" })}
                >
                  <Download className="h-4 w-4" aria-hidden="true" />
                  <span>Download PDF report</span>
                </a>
                {activeScan.status !== "confirmed" && (
                  <Button
                    size="sm"
                    loading={confirming}
                    disabled={activeScan.review_required_count > 0}
                    onClick={() => {
                      void handleConfirm(activeScan);
                    }}
                    leftIcon={<CheckCircle2 className="h-4 w-4" />}
                  >
                    Confirm evaluation
                  </Button>
                )}
              </div>
            </div>

            {/* Score Summary Strip */}
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-6">
              {[
                { label: "Score", value: `${activeScan.evaluation.total_marks}/${activeScan.evaluation.max_marks}` },
                { label: "Percentage", value: `${activeScan.evaluation.percentage}%` },
                { label: "Correct", value: String(activeScan.evaluation.correct_count) },
                { label: "Incorrect", value: String(activeScan.evaluation.incorrect_count) },
                { label: "Blank", value: String(activeScan.evaluation.blank_count) },
                { label: "Needs review", value: String(activeScan.evaluation.review_pending_count) },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="rounded-xl border border-line bg-white px-3 py-2 text-center"
                >
                  <p className="text-[11px] font-medium text-ink-muted">{stat.label}</p>
                  <p className="text-base font-bold tabular-nums text-ink">{stat.value}</p>
                </div>
              ))}
            </div>

            {(activeScan.quality_metrics.warnings?.length ?? 0) > 0 && (
              <div className="rounded-xl border border-butter-border bg-butter-soft/75 px-3.5 py-2 text-xs text-butter-ink">
                <span className="font-semibold">Image quality note:</span>{" "}
                {activeScan.quality_metrics.warnings?.join(" ")}
              </div>
            )}

            {activeScan.evaluation.skipped_non_mcq_count > 0 && (
              <p className="text-xs text-ink-secondary">
                Note: {activeScan.evaluation.skipped_non_mcq_count} non-MCQ question(s) were excluded from automatic OMR grading and must be scored manually.
              </p>
            )}
          </CardHeader>

          <CardContent className="p-4 sm:p-5">
            <DataTable
              columns={detectionColumns}
              data={activeScan.detections}
              rowKey={(d) => d.question_id}
              caption="Question-wise OMR detections and teacher review"
            />
            {activeScan.review_required_count > 0 && activeScan.status !== "confirmed" && (
              <p className="mt-3 text-xs font-medium text-butter-ink">
                Resolve all {activeScan.review_required_count} highlighted item(s) using the Final answer dropdown above before confirming this evaluation.
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {/* Persistent Scan History */}
      <Card>
        <CardHeader>
          <CardTitle>Scanned evaluations history</CardTitle>
          <CardDescription>
            Review previous scans, download multilingual PDF reports, or remove an old scan to re-evaluate a replacement sheet.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={historyColumns}
            data={scans}
            rowKey={(row) => row.id}
            caption="Scanned OMR evaluations"
            emptyState={
              <EmptyState
                compact
                tone="sage"
                icon={<ScanLine className="h-5 w-5" />}
                title="No OMR sheets scanned yet"
                description="Print OMR answer sheets from an approved assessment, then upload a completed photo above."
                className="border-none bg-transparent py-6"
              />
            }
          />
        </CardContent>
      </Card>

      <CameraCaptureModal
        open={cameraOpen}
        onClose={() => setCameraOpen(false)}
        onCapture={handleCameraCapture}
      />

      <ConfirmationDialog
        open={Boolean(deletingScan)}
        onClose={() => setDeletingScan(null)}
        onConfirm={() => {
          void handleDeleteConfirmed();
        }}
        loading={deletingBusy}
        title="Delete scanned evaluation?"
        description={
          deletingScan
            ? `Remove the OMR scan record for ${deletingScan.student_name} (Roll ${deletingScan.roll_number})? This allows uploading a replacement photo later.`
            : ""
        }
        confirmLabel="Delete scan"
      />
    </div>
  );
}
