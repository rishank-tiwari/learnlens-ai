import { useState } from "react";
import { Download, FileSpreadsheet } from "lucide-react";
import {
  Button,
  DataTable,
  FileUpload,
  Modal,
  StatusBadge,
  type DataTableColumn,
} from "@/components/ui";
import {
  downloadStudentCsvTemplate,
  parseStudentCsv,
} from "@/services/csv-parser";
import type { CsvStudentRow, Student } from "@/types";

export interface BulkCsvImportModalProps {
  open: boolean;
  onClose: () => void;
  classNameLabel: string;
  existingStudents: Student[];
  onImport: (
    rows: Array<{ rollNumber: string; fullName: string; notes?: string }>
  ) => Promise<void>;
}

export function BulkCsvImportModal({
  open,
  onClose,
  classNameLabel,
  existingStudents,
  onImport,
}: BulkCsvImportModalProps) {
  const [fileName, setFileName] = useState<string | null>(null);
  const [parsedRows, setParsedRows] = useState<CsvStudentRow[]>([]);
  const [readError, setReadError] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);

  const handleClose = () => {
    if (importing) return;
    setFileName(null);
    setParsedRows([]);
    setReadError(null);
    onClose();
  };

  const handleFilesSelected = async (files: File[]) => {
    const file = files[0];
    if (!file) return;
    setReadError(null);
    if (file.size > 2 * 1024 * 1024) {
      setReadError("This file is too large. Please upload a CSV file smaller than 2 MB.");
      setParsedRows([]);
      setFileName(file.name);
      return;
    }
    if (!file.name.toLowerCase().endsWith(".csv") && file.type && !file.type.includes("csv") && !file.type.includes("text")) {
      setReadError("Please select a valid .csv spreadsheet file.");
      setParsedRows([]);
      setFileName(file.name);
      return;
    }
    try {
      const content = await file.text();
      const rows = parseStudentCsv(content, existingStudents);
      if (rows.length === 0) {
        setReadError("This CSV file appears to be empty. Check the template and try again.");
        setParsedRows([]);
        setFileName(file.name);
        return;
      }
      setFileName(file.name);
      setParsedRows(rows);
    } catch {
      setReadError("We could not read that file. Please upload a standard .csv file.");
    }
  };

  const validRows = parsedRows.filter((row) => !row.error);
  const errorCount = parsedRows.length - validRows.length;

  const columns: Array<DataTableColumn<CsvStudentRow>> = [
    {
      key: "row",
      header: "Row",
      render: (row) => <span className="tabular-nums text-ink-muted">{row.rowNumber}</span>,
    },
    {
      key: "roll",
      header: "Roll #",
      render: (row) => (
        <span className="font-medium tabular-nums text-ink">{row.rollNumber || "—"}</span>
      ),
    },
    {
      key: "name",
      header: "Student name",
      render: (row) => <span className="text-ink">{row.fullName || "—"}</span>,
    },
    {
      key: "status",
      header: "Check",
      render: (row) =>
        row.error ? (
          <div>
            <StatusBadge label="Needs fix" tone="danger" />
            <p className="mt-1 text-xs text-danger">{row.error}</p>
          </div>
        ) : (
          <StatusBadge label="Ready" tone="sage" />
        ),
    },
  ];

  const handleConfirmImport = async () => {
    if (validRows.length === 0) return;
    setReadError(null);
    setImporting(true);
    try {
      await onImport(
        validRows.map((row) => ({
          rollNumber: row.rollNumber,
          fullName: row.fullName,
          notes: row.notes,
        }))
      );
      setFileName(null);
      setParsedRows([]);
      onClose();
    } catch (error) {
      setReadError(
        error instanceof Error
          ? error.message
          : "We couldn't import these students. Nothing was lost. Please try again."
      );
    } finally {
      setImporting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Upload student list (CSV)"
      description={`Add multiple students to ${classNameLabel} at once. Rows with errors will be skipped until fixed.`}
      size="lg"
      footer={
        <>
          <Button variant="outline" onClick={handleClose} disabled={importing}>
            Cancel
          </Button>
          <Button
            onClick={() => { void handleConfirmImport(); }}
            disabled={validRows.length === 0}
            loading={importing}
          >
            Import {validRows.length > 0 ? `${validRows.length} ` : ""}
            {validRows.length === 1 ? "student" : "students"}
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-butter-border bg-butter-soft px-4 py-3">
          <div className="flex items-start gap-2.5">
            <FileSpreadsheet className="mt-0.5 h-4.5 w-4.5 text-butter-ink shrink-0" aria-hidden="true" />
            <div className="text-xs leading-relaxed text-butter-ink/90">
              <p className="font-semibold text-butter-ink">Expected columns</p>
              <p>roll_number, full_name, and optional notes.</p>
            </div>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={downloadStudentCsvTemplate}
            leftIcon={<Download className="h-3.5 w-3.5" />}
            className="bg-white border-butter-border"
          >
            Download template
          </Button>
        </div>

        <FileUpload
          accept=".csv,text/csv"
          maxFileSizeMb={5}
          title={fileName ? `Selected: ${fileName}` : "Drag and drop your CSV file here"}
          description="Or choose a spreadsheet saved in CSV format from your computer."
          formatHint="Supported format: .csv up to 5 MB"
          buttonLabel={fileName ? "Choose a different file" : "Select CSV file"}
          onFilesSelected={(files) => {
            void handleFilesSelected(files);
          }}
        />

        {readError && (
          <p
            role="alert"
            className="rounded-xl border border-danger-border bg-danger-soft/80 px-3.5 py-2.5 text-xs font-medium text-danger"
          >
            {readError}
          </p>
        )}

        {parsedRows.length > 0 && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-semibold text-ink">Preview</p>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge label={`${validRows.length} ready`} tone="sage" />
                {errorCount > 0 && (
                  <StatusBadge label={`${errorCount} to fix`} tone="danger" />
                )}
              </div>
            </div>
            <DataTable
              columns={columns}
              data={parsedRows}
              rowKey={(row) => `csv-${row.rowNumber}`}
              caption="Uploaded CSV preview"
            />
          </div>
        )}
      </div>
    </Modal>
  );
}