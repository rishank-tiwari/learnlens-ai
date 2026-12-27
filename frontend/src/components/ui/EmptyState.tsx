import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export type EmptyStateTone = "sage" | "lavender" | "butter" | "brand";

const ICON_TONES: Record<EmptyStateTone, string> = {
  sage: "bg-sage text-sage-ink border-sage-border",
  lavender: "bg-lavender-soft text-lavender-ink border-lavender-border",
  butter: "bg-butter-soft text-butter-ink border-butter-border",
  brand: "bg-brand-soft text-brand border-brand-soft-border",
};

export interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  description: string;
  nextStep?: string;
  action?: ReactNode;
  compact?: boolean;
  tone?: EmptyStateTone;
  className?: string;
}

export function EmptyState({
  icon,
  title,
  description,
  nextStep,
  action,
  compact = false,
  tone = "sage",
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-2xl border border-dashed border-line-strong text-center",
        compact ? "bg-surface-subtle/50 px-5 py-8" : "bg-grid-warm px-6 py-12 sm:py-14",
        className
      )}
    >
      <div
        className={cn(
          "mb-4 flex items-center justify-center rounded-2xl border",
          ICON_TONES[tone],
          compact ? "h-11 w-11" : "h-13 w-13"
        )}
        aria-hidden="true"
      >
        {icon}
      </div>
      <h3 className={cn("font-semibold text-ink", compact ? "text-sm" : "text-base")}>
        {title}
      </h3>
      <p
        className={cn(
          "mt-1.5 max-w-md leading-relaxed text-ink-secondary",
          compact ? "text-xs" : "text-sm"
        )}
      >
        {description}
      </p>
      {nextStep && (
        <p className="mt-3 max-w-md rounded-full border border-line bg-surface px-3.5 py-1.5 text-xs text-ink-secondary">
          <span className="font-semibold text-ink">Next step:</span> {nextStep}
        </p>
      )}
      {action && (
        <div className="mt-5 flex flex-wrap justify-center gap-2.5">{action}</div>
      )}
    </div>
  );
}