import { cn } from "@/lib/cn";

export interface ProgressIndicatorProps {
  label: string;
  current: number;
  total: number;
  helperText?: string;
  showFraction?: boolean;
  className?: string;
}

export function ProgressIndicator({
  label,
  current,
  total,
  helperText,
  showFraction = true,
  className,
}: ProgressIndicatorProps) {
  const safeTotal = Math.max(total, 1);
  const clamped = Math.min(Math.max(current, 0), safeTotal);
  const percent = total > 0 ? Math.round((clamped / safeTotal) * 100) : 0;

  return (
    <div className={cn("space-y-2", className)}>
      <div className="flex items-center justify-between gap-3 text-sm">
        <span className="font-semibold text-ink">{label}</span>
        <span className="rounded-full border border-line bg-surface px-2.5 py-0.5 tabular-nums text-xs font-semibold text-ink-secondary">
          {showFraction ? `${clamped} of ${total} · ${percent}%` : `${percent}%`}
        </span>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
        className="h-3 w-full overflow-hidden rounded-full bg-surface border border-line"
      >
        <div
          className="h-full rounded-full bg-sky transition-all duration-300 ease-out"
          style={{ width: `${percent}%` }}
        />
      </div>
      {helperText && <p className="text-xs text-ink-muted">{helperText}</p>}
    </div>
  );
}