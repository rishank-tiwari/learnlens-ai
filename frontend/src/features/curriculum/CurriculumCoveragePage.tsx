import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, BookOpen, ExternalLink, Layers, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  DataTable,
  ErrorState,
  FormField,
  LoadingState,
  PageHeader,
  Select,
  StatusBadge,
  buttonClasses,
  type DataTableColumn,
} from "@/components/ui";
import { cn } from "@/lib/cn";
import {
  fetchBoardCoverageSummary,
  fetchCurriculumBoards,
  fetchCurriculumCoverage,
  fetchOfficialSources,
  fetchVerificationBreakdown,
  type BoardCoverageSummary,
  type OfficialSourceRecord,
} from "@/services/api";
import type { CoverageRow } from "@/types";

const STATUS_TONE: Record<string, "sage" | "butter" | "lavender" | "neutral"> = {
  VERIFIED: "sage",
  IMPORTED: "lavender",
  IN_PROGRESS: "butter",
  OUTDATED: "neutral",
  NOT_AVAILABLE: "neutral",
};

type CoverageTab = "boards" | "matrix" | "sources";

export function CurriculumCoveragePage() {
  const [tab, setTab] = useState<CoverageTab>("boards");
  const [boardCode, setBoardCode] = useState<string>("CBSE");
  const [gradeFilter, setGradeFilter] = useState<string>("5");

  const boardsQuery = useQuery({
    queryKey: ["curriculum", "boards"],
    queryFn: fetchCurriculumBoards,
  });

  const summaryQuery = useQuery({
    queryKey: ["curriculum", "board-summary"],
    queryFn: fetchBoardCoverageSummary,
  });

  const coverageQuery = useQuery({
    queryKey: ["curriculum", "coverage", boardCode, gradeFilter],
    queryFn: () =>
      fetchCurriculumCoverage({
        boardCode: boardCode || undefined,
        gradeNumber: gradeFilter === "all" ? undefined : Number(gradeFilter),
      }),
  });

  const breakdownQuery = useQuery({
    queryKey: ["curriculum", "breakdown", boardCode, gradeFilter],
    queryFn: () =>
      fetchVerificationBreakdown({
        boardCode: boardCode || undefined,
        gradeNumber: gradeFilter === "all" ? undefined : Number(gradeFilter),
      }),
  });

  const sourcesQuery = useQuery({
    queryKey: ["curriculum", "sources", boardCode],
    queryFn: () => fetchOfficialSources(boardCode || undefined),
  });

  const boardSummaryRows = summaryQuery.data ?? [];
  const rows = coverageQuery.data ?? [];
  const breakdown = breakdownQuery.data;
  const sources = sourcesQuery.data ?? [];

  const boardSummaryColumns: Array<DataTableColumn<BoardCoverageSummary>> = [
    {
      key: "board",
      header: "Board",
      render: (r) => (
        <div>
          <p className="font-semibold text-ink">{r.board_code}</p>
          <p className="text-[11px] text-ink-muted">{r.board_name}</p>
        </div>
      ),
    },
    {
      key: "versions",
      header: "Versions",
      render: (r) => (
        <div className="flex flex-wrap gap-1">
          {r.curriculum_versions.map((v) => (
            <StatusBadge
              key={`${v.academic_year}-${v.version}`}
              label={`${v.academic_year} (${v.version})`}
              tone={STATUS_TONE[v.verification_status] ?? "neutral"}
            />
          ))}
        </div>
      ),
    },
    {
      key: "verified",
      header: "Verified",
      align: "center",
      render: (r) => (
        <span className="text-xs font-semibold tabular-nums text-sage-ink">
          {r.verified_chapters}/{r.total_chapters} ({r.verified_pct.toFixed(1)}%)
        </span>
      ),
    },
    {
      key: "imported",
      header: "Imported",
      align: "center",
      render: (r) => <span className="text-xs tabular-nums text-ink-secondary">{r.imported_chapters} ch</span>,
    },
    {
      key: "los",
      header: "Verified LOs",
      align: "center",
      render: (r) => <span className="text-xs font-semibold tabular-nums text-ink">{r.verified_learning_outcomes}</span>,
    },
    {
      key: "sources",
      header: "Sources",
      align: "right",
      render: (r) =>
        r.missing_verified_sources ? (
          <StatusBadge label={`0 verified / ${r.official_source_count} portal`} tone="butter" />
        ) : (
          <StatusBadge label={`${r.verified_source_count} verified`} tone="sage" />
        ),
    },
  ];

  const columns: Array<DataTableColumn<CoverageRow>> = [
    {
      key: "grade",
      header: "Class / Stream",
      render: (row) => (
        <div>
          <p className="font-semibold text-ink">{row.grade_name}</p>
          {row.stream_name && <p className="text-[11px] text-ink-muted">{row.stream_name}</p>}
        </div>
      ),
    },
    {
      key: "subject",
      header: "Subject",
      render: (row) => (
        <div>
          <p className="font-medium text-ink">{row.subject_name}</p>
          <p className="text-[11px] text-ink-muted">{row.academic_year} • {row.engine_key}</p>
        </div>
      ),
    },
    {
      key: "chapters",
      header: "Chapters",
      render: (row) => <span className="tabular-nums text-xs">{row.chapter_count}</span>,
    },
    {
      key: "topics",
      header: "Topics",
      render: (row) => <span className="tabular-nums text-xs">{row.topic_count}</span>,
    },
    {
      key: "outcomes",
      header: "Verified LOs",
      render: (row) => <span className="tabular-nums text-xs font-semibold text-ink">{row.verified_learning_outcomes}</span>,
    },
    {
      key: "status",
      header: "Coverage",
      align: "right",
      render: (row) => (
        <StatusBadge label={row.coverage_status} tone={STATUS_TONE[row.coverage_status] ?? "neutral"} />
      ),
    },
  ];

  const sourceColumns: Array<DataTableColumn<OfficialSourceRecord>> = [
    {
      key: "institution",
      header: "Institution & document",
      render: (row) => (
        <div>
          <p className="font-semibold text-ink">{row.document_title}</p>
          <p className="text-[11px] text-ink-muted">
            {row.institution} • {row.board_code}
            {row.language ? ` • ${row.language}` : ""}
            {row.publication_year ? ` • Pub ${row.publication_year}` : ""}
          </p>
          {row.sha256_checksum && (
            <p className="mt-0.5 font-mono text-[10px] text-sage-ink">
              SHA-256: {row.sha256_checksum.slice(0, 16)}…
            </p>
          )}
          {row.notes && <p className="mt-0.5 text-[11px] text-ink-secondary">{row.notes}</p>}
        </div>
      ),
    },
    {
      key: "scope",
      header: "Scope",
      render: (row) => (
        <span className="text-xs text-ink-secondary">
          Class {row.grade_range} • {row.academic_year}
          <br />
          <span className="text-[11px] text-ink-muted">
            {row.document_type}
            {row.curriculum_version ? ` • ${row.curriculum_version}` : ""}
          </span>
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => (
        <StatusBadge label={row.verification_status} tone={STATUS_TONE[row.verification_status] ?? "neutral"} />
      ),
    },
    {
      key: "url",
      header: "Source",
      align: "right",
      render: (row) => (
        <a
          href={row.source_url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1 text-xs font-semibold text-brand hover:underline"
        >
          <span>Open</span>
          <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
        </a>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Curriculum Coverage & Verification"
        description="Honest board-wise, class-wise, and version-wise verification status across Indian education boards. Imported content is never represented as VERIFIED without authoritative source evidence."
        breadcrumbs={[
          { label: "Dashboard", to: "/" },
          { label: "Assessments", to: "/assessments" },
          { label: "Curriculum Coverage" },
        ]}
        actions={
          <Link to="/assessments" className={buttonClasses({ variant: "outline", size: "sm" })}>
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Assessments</span>
          </Link>
        }
      />

      {/* Verified vs Imported vs In Progress vs Outdated cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="bg-sage-soft/55 border-sage-border">
          <CardContent className="p-4">
            <p className="text-xs font-medium text-sage-ink">Verified (with evidence)</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-ink">
              {breakdown?.chapters.VERIFIED ?? 0} ch
            </p>
            <p className="mt-0.5 text-[11px] text-ink-secondary">
              {breakdown?.topics.VERIFIED ?? 0} verified topics • {breakdown?.learning_outcomes.VERIFIED ?? 0} LO rows
            </p>
          </CardContent>
        </Card>
        <Card className="bg-lavender-soft/45 border-lavender-border">
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-secondary">Imported (pending verification)</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-ink">
              {breakdown?.chapters.IMPORTED ?? 0} ch
            </p>
            <p className="mt-0.5 text-[11px] text-ink-secondary">
              {breakdown?.learning_outcomes.IMPORTED ?? 0} imported LOs • {breakdown?.topics.IMPORTED ?? 0} topics
            </p>
          </CardContent>
        </Card>
        <Card className="bg-butter-soft/55 border-butter-border">
          <CardContent className="p-4">
            <p className="text-xs font-medium text-butter-ink">In Progress</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-ink">
              {breakdown?.chapters.IN_PROGRESS ?? 0} ch
            </p>
            <p className="mt-0.5 text-[11px] text-ink-secondary">
              {breakdown?.pending_human_reviews ?? 0} pending human reviews
            </p>
          </CardContent>
        </Card>
        <Card className="bg-surface-subtle border-line">
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-secondary">Outdated / Not Available</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-ink">
              {(breakdown?.chapters.OUTDATED ?? 0) + (breakdown?.chapters.NOT_AVAILABLE ?? 0)} ch
            </p>
            <p className="mt-0.5 text-[11px] text-ink-muted">
              {breakdown?.chapters.OUTDATED ?? 0} outdated • {breakdown?.chapters.NOT_AVAILABLE ?? 0} not available
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Tabs & Tables */}
      <Card>
        <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div className="space-y-3">
            <div className="inline-flex flex-wrap gap-1 rounded-full border border-line bg-surface-subtle p-1">
              {[
                { id: "boards" as const, label: "All boards summary", icon: Layers },
                { id: "matrix" as const, label: "Class & subject matrix", icon: BookOpen },
                { id: "sources" as const, label: `Official sources (${sources.length})`, icon: ShieldCheck },
              ].map((t) => {
                const Icon = t.icon;
                const active = tab === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTab(t.id)}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer",
                      active ? "bg-ink text-white" : "text-ink-secondary hover:text-ink"
                    )}
                  >
                    <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>{t.label}</span>
                  </button>
                );
              })}
            </div>
            <div>
              <CardTitle>
                {tab === "boards"
                  ? "Board-wise verification summary"
                  : tab === "matrix"
                    ? "Class & subject coverage matrix"
                    : "Official source registry"}
              </CardTitle>
              <CardDescription>
                {tab === "boards"
                  ? "Side-by-side verified percentages, textbook versions, and missing official documents across all 7 registered boards."
                  : tab === "matrix"
                    ? "Filter by board and class to inspect subject mappings and verified learning outcomes."
                    : "Authoritative portals and hashed official textbook documents backing LearnLens AI."}
              </CardDescription>
            </div>
          </div>

          {tab !== "boards" && (
            <div className="flex flex-wrap gap-3">
              <FormField id="cov-board" label="Board" className="w-40">
                <Select id="cov-board" value={boardCode} onChange={(e) => setBoardCode(e.target.value)}>
                  {(boardsQuery.data ?? []).map((b) => (
                    <option key={b.code} value={b.code}>{b.code}</option>
                  ))}
                </Select>
              </FormField>
              {tab === "matrix" && (
                <FormField id="cov-grade" label="Class" className="w-36">
                  <Select id="cov-grade" value={gradeFilter} onChange={(e) => setGradeFilter(e.target.value)}>
                    <option value="all">All Classes</option>
                    {Array.from({ length: 12 }, (_, idx) => idx + 1).map((n) => (
                      <option key={n} value={String(n)}>Class {n}</option>
                    ))}
                  </Select>
                </FormField>
              )}
            </div>
          )}
        </CardHeader>
        <CardContent>
          {tab === "boards" ? (
            summaryQuery.isLoading ? (
              <LoadingState label="Loading board summary..." />
            ) : (
              <DataTable
                columns={boardSummaryColumns}
                data={boardSummaryRows}
                rowKey={(r) => r.board_id}
                caption="Board-wise verification summary"
              />
            )
          ) : tab === "matrix" ? (
            coverageQuery.isLoading ? (
              <LoadingState label="Loading curriculum coverage..." />
            ) : coverageQuery.isError ? (
              <ErrorState
                title="Could not load curriculum coverage"
                description="Make sure the backend server is running and try again."
                onRetry={() => { void coverageQuery.refetch(); }}
              />
            ) : (
              <DataTable
                columns={columns}
                data={rows}
                rowKey={(r) => r.board_subject_id}
                caption="Curriculum coverage matrix"
                emptyState={
                  <p className="py-8 text-center text-sm text-ink-muted">
                    No curriculum mappings found for this selection.
                  </p>
                }
              />
            )
          ) : sourcesQuery.isLoading ? (
            <LoadingState label="Loading official sources..." />
          ) : (
            <DataTable
              columns={sourceColumns}
              data={sources}
              rowKey={(r) => r.id}
              caption="Official source registry"
              emptyState={
                <p className="py-8 text-center text-sm text-ink-muted">
                  No official sources registered for this board yet.
                </p>
              }
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
