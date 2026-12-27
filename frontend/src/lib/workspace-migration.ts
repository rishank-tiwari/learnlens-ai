import {
  fetchAssessments,
  fetchClasses,
  fetchClassStudents,
  importWorkspaceApi,
  type WorkspaceImportResult,
} from "@/services/api";

export const LEGACY_STORAGE_KEY = "learnlens_ai_workspace_v1";
export const BACKUP_STORAGE_KEY = "learnlens_ai_workspace_v1_backup";
export const MIGRATION_DONE_KEY = "learnlens_ai_migration_v1_done";

export interface LegacyWorkspacePayload {
  classes: Array<{ id?: string; name?: string } & Record<string, unknown>>;
  students: Array<{ id?: string; classId?: string; rollNumber?: string } & Record<string, unknown>>;
  assessments: Array<{ id?: string; classId?: string; title?: string } & Record<string, unknown>>;
}

export interface MigrationOutcome {
  status: "none" | "already_done" | "migrated" | "error";
  summary?: WorkspaceImportResult;
  message?: string;
}

function readLegacyWorkspace(): { raw: string; parsed: LegacyWorkspacePayload } | null {
  try {
    const raw = window.localStorage.getItem(LEGACY_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<LegacyWorkspacePayload>;
    const classes = Array.isArray(parsed.classes) ? parsed.classes : [];
    const students = Array.isArray(parsed.students) ? parsed.students : [];
    const assessments = Array.isArray(parsed.assessments) ? parsed.assessments : [];
    if (classes.length === 0 && students.length === 0 && assessments.length === 0) {
      return null;
    }
    return { raw, parsed: { classes, students, assessments } };
  } catch {
    return null;
  }
}

/**
 * Safely migrate legacy localStorage data into the FastAPI database:
 * 1. Backs up raw localStorage before attempting import.
 * 2. Sends records to the idempotent POST /api/v1/workspace/import endpoint.
 * 3. Verifies imported records via GET endpoints.
 * 4. Marks migration complete ONLY after verification succeeds.
 * 5. Preserves both the original key and backup key so zero data is ever lost.
 */
export async function runSafeWorkspaceMigration(): Promise<MigrationOutcome> {
  try {
    if (window.localStorage.getItem(MIGRATION_DONE_KEY) === "verified") {
      return { status: "already_done" };
    }
  } catch {
    return { status: "none" };
  }

  const legacy = readLegacyWorkspace();
  if (!legacy) {
    return { status: "none" };
  }

  // Always store an untouched backup before touching the backend.
  try {
    if (!window.localStorage.getItem(BACKUP_STORAGE_KEY)) {
      window.localStorage.setItem(BACKUP_STORAGE_KEY, legacy.raw);
    }
  } catch {
    // Continue; original key remains untouched regardless.
  }

  try {
    const summary = await importWorkspaceApi(legacy.parsed);

    // Verify imported data through real GET APIs before marking complete.
    const verifiedClasses = await fetchClasses();
    const verifiedAssessments = await fetchAssessments();

    if (legacy.parsed.classes.length > 0 && verifiedClasses.length === 0) {
      throw new Error("Classes could not be verified after import.");
    }

    if (legacy.parsed.assessments.length > 0 && verifiedAssessments.length === 0) {
      throw new Error("Assessments could not be verified after import.");
    }

    for (const legacyStudent of legacy.parsed.students) {
      const targetClassId =
        typeof legacyStudent.classId === "string" ? legacyStudent.classId : "";
      if (
        targetClassId &&
        verifiedClasses.some((cls) => cls.id === targetClassId)
      ) {
        const classStudents = await fetchClassStudents(targetClassId);
        if (classStudents.length === 0) {
          throw new Error("Students could not be verified after import.");
        }
        break;
      }
    }

    window.localStorage.setItem(MIGRATION_DONE_KEY, "verified");

    const totalImported =
      summary.classes_imported +
      summary.students_imported +
      summary.assessments_imported;

    return {
      status: "migrated",
      summary,
      message:
        totalImported > 0
          ? `Moved ${summary.classes_imported} classes, ${summary.students_imported} students, and ${summary.assessments_imported} assessments safely into your database.`
          : "Your existing workspace records are already synced with the database.",
    };
  } catch {
    return {
      status: "error",
      message:
        "We couldn't sync your earlier browser records yet. Your original data is safely preserved and nothing was deleted.",
    };
  }
}