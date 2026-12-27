import { cn } from "@/lib/cn";

export type StatusTone =
  | "neutral"
  | "brand"
  | "sage"
  | "lavender"
  | "butter"
  | "success"
  | "warning"
  | "danger"
  | "coral";

const TONE_CONTAINER: Record<StatusTone, string> = {
  neutral: "bg-surface-subtle text-ink-secondary border-line",
  brand: "bg-brand-soft text-brand-dark border-brand-soft-border",
  sage: "bg-sage-soft text-sage-ink border-sage-border",
  lavender: "bg-lavender-soft text-lavender-ink border-lavender-border",
  butter: "bg-butter-soft text-butter-ink border-butter-border",
  success: "bg-success-soft text-success border-success-border",
  warning: "bg-warning-soft text-warning border-warning-border",
  danger: "bg-danger-soft text-danger border-danger-border",
  coral: "bg-coral-soft text-coral border-coral-border",
};

const TONE_DOT: Record<StatusTone, string> = {
  neutral: "bg-ink-muted",
  brand: "bg-sky",
  sage: "bg-sage-ink",
  lavender: "bg-lavender-ink",
  butter: "bg-butter-ink",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  coral: "bg-coral",
};

export interface StatusBadgeProps {
  label: string;
  tone?: StatusTone;
  className?: string;
}

export function StatusBadge({
  label,
  tone = "neutral",
  className,
}: StatusBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        TONE_CONTAINER[tone],
        className
      )}
    >
      <span
        className={cn("h-1.5 w-1.5 rounded-full shrink-0", TONE_DOT[tone])}
        aria-hidden="true"
      />
      {label}
    </span>
  );
}