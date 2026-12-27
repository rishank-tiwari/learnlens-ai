import type { CsvStudentRow, Student } from "@/types";

function parseCsvLine(line: string): string[] {
  const result: string[] = [];
  let current = "";
  let inQuotes = false;

  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === "," && !inQuotes) {
      result.push(current.trim());
      current = "";
    } else {
      current += ch;
    }
  }
  result.push(current.trim());
  return result;
}

/**
 * Parse and validate a teacher-uploaded student CSV file.
 * Accepts columns: roll_number (or roll), full_name (or name), notes (optional).
 */
export function parseStudentCsv(
  rawText: string,
  existingStudents: Student[]
): CsvStudentRow[] {
  const lines = rawText
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.length > 0);

  if (lines.length === 0) return [];

  const firstCells = parseCsvLine(lines[0]).map((c) =>
    c.toLowerCase().replace(/[\s_-]+/g, "")
  );

  const looksLikeHeader =
    firstCells.some((c) => c.includes("name")) ||
    firstCells.some((c) => c.includes("roll")) ||
    firstCells.some((c) => c.includes("student"));

  let rollIdx = 0;
  let nameIdx = 1;
  let notesIdx = 2;
  let startIndex = 0;

  if (looksLikeHeader) {
    startIndex = 1;
    const detectedRoll = firstCells.findIndex(
      (c) => c.includes("roll") || c === "id" || c.includes("number")
    );
    const detectedName = firstCells.findIndex(
      (c) => c.includes("name") || c === "student"
    );
    const detectedNotes = firstCells.findIndex((c) => c.includes("note"));

    rollIdx = detectedRoll >= 0 ? detectedRoll : 0;
    nameIdx = detectedName >= 0 ? detectedName : 1;
    notesIdx = detectedNotes >= 0 ? detectedNotes : -1;
  }

  const existingRolls = new Set(
    existingStudents.map((s) => s.rollNumber.trim().toLowerCase())
  );
  const seenInFile = new Set<string>();

  const rows: CsvStudentRow[] = [];

  for (let i = startIndex; i < lines.length; i += 1) {
    const cells = parseCsvLine(lines[i]);
    const rollNumber = (cells[rollIdx] ?? "").trim();
    const fullName = (cells[nameIdx] ?? "").trim();
    const notes = notesIdx >= 0 ? (cells[notesIdx] ?? "").trim() : "";

    let error: string | undefined;
    const normalizedRoll = rollNumber.toLowerCase();

    if (!rollNumber && !fullName) {
      error = "Roll number and student name are both missing.";
    } else if (!rollNumber) {
      error = "Roll number is missing.";
    } else if (!fullName) {
      error = "Student name is missing.";
    } else if (existingRolls.has(normalizedRoll)) {
      error = `Roll number "${rollNumber}" is already in this class.`;
    } else if (seenInFile.has(normalizedRoll)) {
      error = `Roll number "${rollNumber}" appears more than once in this file.`;
    }

    if (rollNumber && !error) {
      seenInFile.add(normalizedRoll);
    }

    rows.push({
      rowNumber: i + 1,
      rollNumber,
      fullName,
      notes: notes || undefined,
      error,
    });
  }

  return rows;
}

export function downloadStudentCsvTemplate(): void {
  const csvContent = "roll_number,full_name,notes\n01,Student Name,Optional note\n";
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", "learnlens-student-roster-template.csv");
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}