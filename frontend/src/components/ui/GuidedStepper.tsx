import { Check } from "lucide-react";
import { cn } from "@/lib/cn";

export interface StepDefinition {
  id: number;
  title: string;
  description: string;
}

export interface GuidedStepperProps {
  steps: StepDefinition[];
  currentStep: number;
  onSelectStep?: (stepId: number) => void;
  className?: string;
}

export function GuidedStepper({
  steps,
  currentStep,
  onSelectStep,
  className,
}: GuidedStepperProps) {
  return (
    <nav aria-label="Setup steps" className={cn("w-full", className)}>
      <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {steps.map((step) => {
          const isCompleted = step.id < currentStep;
          const isCurrent = step.id === currentStep;
          const canClick = Boolean(onSelectStep && step.id < currentStep);

          const inner = (
            <div className="flex items-start gap-3">
              <span
                className={cn(
                  "flex h-7 w-7 shrink-0 items-center justify-center rounded-full border text-xs font-bold tabular-nums transition-colors",
                  isCompleted && "border-sage-border bg-sage text-sage-ink",
                  isCurrent &&
                    "border-brand bg-brand text-white ring-3 ring-sky/20",
                  !isCompleted &&
                    !isCurrent &&
                    "border-line-strong bg-surface text-ink-muted"
                )}
              >
                {isCompleted ? (
                  <Check className="h-4 w-4" aria-hidden="true" />
                ) : (
                  step.id
                )}
              </span>
              <div className="min-w-0 text-left">
                <p
                  className={cn(
                    "text-sm font-semibold leading-snug",
                    isCurrent
                      ? "text-brand-dark"
                      : isCompleted
                        ? "text-ink"
                        : "text-ink-muted"
                  )}
                >
                  {step.title}
                </p>
                <p className="mt-0.5 text-xs leading-relaxed text-ink-muted">
                  {step.description}
                </p>
              </div>
            </div>
          );

          return (
            <li
              key={step.id}
              aria-current={isCurrent ? "step" : undefined}
              className={cn(
                "rounded-2xl border p-4 transition-colors",
                isCurrent
                  ? "border-brand-soft-border bg-brand-soft/75 shadow-card"
                  : isCompleted
                    ? "border-sage-border bg-sage-soft hover:bg-sage/70"
                    : "border-line bg-surface"
              )}
            >
              {canClick ? (
                <button
                  type="button"
                  onClick={() => onSelectStep?.(step.id)}
                  className="w-full text-left cursor-pointer"
                >
                  {inner}
                </button>
              ) : (
                inner
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}