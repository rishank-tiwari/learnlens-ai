import type { ResponseDistribution, ScoreBucket, TopicPerformanceItem } from "@/services/analytics-api";

export function ScoreDistributionChart({ buckets }: { buckets: ScoreBucket[] }) {
  const maxCount = Math.max(1, ...buckets.map((b) => b.count));
  const barColors = ["#E59B8E", "#E6C96E", "#8FB4F0", "#7DAE71"];
  return (
    <div className="space-y-3" role="img" aria-label="Assessment score distribution bar chart">
      <div className="flex h-44 items-end gap-3 px-1">
        {buckets.map((b, idx) => {
          const pctH = Math.round((b.count / maxCount) * 100);
          return (
            <div key={b.label} className="group flex flex-1 flex-col items-center justify-end gap-1.5 h-full">
              <span className="text-xs font-bold tabular-nums text-ink">{b.count}</span>
              <div
                title={`${b.label}: ${b.count} evaluation(s)`}
                className="w-full max-w-16 rounded-t-xl border border-line transition-opacity group-hover:opacity-85"
                style={{
                  height: b.count > 0 ? `${Math.max(12, pctH)}%` : "4px",
                  backgroundColor: b.count > 0 ? barColors[idx % barColors.length] : "#E8E8E2",
                }}
              />
              <span className="text-[11px] font-medium text-ink-secondary">{b.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function ResponseBreakdownBar({ data }: { data: ResponseDistribution }) {
  const total = data.total_evaluated_mcqs;
  if (total === 0) {
    return <p className="text-xs text-ink-muted">No evaluated MCQ responses yet.</p>;
  }
  const cPct = (data.correct_count / total) * 100;
  const iPct = (data.incorrect_count / total) * 100;
  const bPct = (data.blank_count / total) * 100;
  return (
    <div className="space-y-3">
      <div
        className="flex h-6 w-full overflow-hidden rounded-full border border-line bg-surface-subtle"
        role="img"
        aria-label={`Correct ${Math.round(cPct)} percent, Incorrect ${Math.round(iPct)} percent, Blank ${Math.round(bPct)} percent`}
      >
        {cPct > 0 && (
          <div style={{ width: `${cPct}%`, backgroundColor: "#7DAE71" }} title={`Correct: ${data.correct_count} (${cPct.toFixed(1)}%)`} />
        )}
        {iPct > 0 && (
          <div style={{ width: `${iPct}%`, backgroundColor: "#E59B8E" }} title={`Incorrect: ${data.incorrect_count} (${iPct.toFixed(1)}%)`} />
        )}
        {bPct > 0 && (
          <div style={{ width: `${bPct}%`, backgroundColor: "#DCDCD4" }} title={`Blank: ${data.blank_count} (${bPct.toFixed(1)}%)`} />
        )}
      </div>
      <div className="flex flex-wrap items-center gap-4 text-xs text-ink-secondary">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: "#7DAE71" }} />
          Correct: <strong className="tabular-nums text-ink">{data.correct_count}</strong> ({cPct.toFixed(1)}%)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: "#E59B8E" }} />
          Incorrect: <strong className="tabular-nums text-ink">{data.incorrect_count}</strong> ({iPct.toFixed(1)}%)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: "#DCDCD4" }} />
          Blank: <strong className="tabular-nums text-ink">{data.blank_count}</strong> ({bPct.toFixed(1)}%)
        </span>
        {data.skipped_non_mcq_count > 0 && (
          <span className="text-ink-muted">
            • {data.skipped_non_mcq_count} non-MCQ item(s) graded separately
          </span>
        )}
      </div>
    </div>
  );
}

export function TopicAccuracyChart({ items }: { items: TopicPerformanceItem[] }) {
  if (items.length === 0) {
    return <p className="text-xs text-ink-muted">No topic-level data available yet.</p>;
  }
  return (
    <div className="space-y-3" role="img" aria-label="Topic accuracy horizontal bar chart">
      {items.map((t) => {
        const pct = t.accuracy_pct ?? 0;
        const color = !t.sufficient_sample
          ? "#C9B8E8"
          : pct >= 75
            ? "#7DAE71"
            : pct >= 60
              ? "#E6C96E"
              : "#E59B8E";
        return (
          <div key={t.topic_name} className="space-y-1">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-medium text-ink">
                {t.topic_name}{" "}
                <span className="text-[11px] font-normal text-ink-muted">
                  ({t.evaluated_responses} responses
                  {t.syllabus_verified ? " • Verified" : ""}
                  {!t.sufficient_sample ? " • Small sample" : ""})
                </span>
              </span>
              <span className="font-bold tabular-nums text-ink">{pct.toFixed(1)}%</span>
            </div>
            <div className="h-3 w-full overflow-hidden rounded-full border border-line bg-surface-subtle">
              <div
                className="h-full rounded-full transition-all"
                style={{ width: `${Math.max(2, pct)}%`, backgroundColor: color }}
                title={t.sample_note}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function ProgressTrendChart({
  points,
}: {
  points: Array<{ label: string; percentage: number; subject: string; date: string }>;
}) {
  if (points.length === 0) return null;
  const w = 620;
  const h = 210;
  const padL = 40;
  const padR = 24;
  const padT = 20;
  const padB = 42;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;

  const coords = points.map((p, i) => {
    const x = points.length === 1 ? padL + plotW / 2 : padL + (i / (points.length - 1)) * plotW;
    const y = padT + (1 - Math.max(0, Math.min(100, p.percentage)) / 100) * plotH;
    return { ...p, x, y };
  });

  const linePath = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x} ${c.y}`).join(" ");

  return (
    <div className="w-full overflow-x-auto">
      <svg
        viewBox={`0 0 ${w} ${h}`}
        className="w-full min-w-[340px]"
        role="img"
        aria-label="Student score progression over time"
      >
        {[0, 25, 50, 75, 100].map((tick) => {
          const y = padT + (1 - tick / 100) * plotH;
          return (
            <g key={tick}>
              <line x1={padL} y1={y} x2={w - padR} y2={y} stroke="#E4E4DC" strokeDasharray="3 3" />
              <text x={padL - 8} y={y + 4} textAnchor="end" fontSize="10" fill="#686C62">
                {tick}%
              </text>
            </g>
          );
        })}
        {coords.length > 1 && (
          <path d={linePath} fill="none" stroke="#5688ED" strokeWidth="2.5" strokeLinejoin="round" />
        )}
        {coords.map((c, idx) => (
          <g key={`${c.date}-${idx}`}>
            <circle cx={c.x} cy={c.y} r="5.5" fill="#5688ED" stroke="#FFFFFF" strokeWidth="2">
              <title>{`${c.label} (${c.subject}, ${c.date}): ${c.percentage.toFixed(1)}%`}</title>
            </circle>
            <text x={c.x} y={c.y - 10} textAnchor="middle" fontSize="10" fontWeight="700" fill="#252822">
              {c.percentage.toFixed(0)}%
            </text>
            <text x={c.x} y={h - 14} textAnchor="middle" fontSize="9.5" fill="#585C53">
              {c.date}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
