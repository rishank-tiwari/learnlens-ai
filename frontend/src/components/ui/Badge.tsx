import type { HTMLAttributes } from "react";
import { cn } from "@/lib/cn";

export type BadgeVariant =
  | "neutral"
  | "brand"
  | "sage"
  | "lavender"
  | "butter"
  | "success"
  | "warning"
  | "danger"
  | "coral";

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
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

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

export function Badge({
  variant = "neutral",
  className,
  children,
  ...props
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        VARIANT_CLASSES[variant],
        className
      )}
      {...props}
    >
      {children}
    </span>
  );
}