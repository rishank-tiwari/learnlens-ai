import { cn } from "@/lib/cn";

export interface BrandMarkProps {
  className?: string;
  compact?: boolean;
}

/** Original geometric brand mark for LearnLens AI in the pastel sage theme. */
export function BrandMark({ className, compact = false }: BrandMarkProps) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <svg
        width="34"
        height="34"
        viewBox="0 0 36 36"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="shrink-0"
        aria-hidden="true"
      >
        <rect
          width="36"
          height="36"
          rx="11"
          fill="#FFFFFF"
          stroke="#BFD2A3"
          strokeWidth="1.5"
        />
        <circle cx="16.5" cy="16.5" r="7.2" stroke="#252822" strokeWidth="2.3" />
        <path
          d="M13.2 18.4V15.8M16.5 19.2V13.8M19.8 18.4V16.6"
          stroke="#396CD4"
          strokeWidth="2.1"
          strokeLinecap="round"
        />
        <path
          d="M22.2 22.2L26.5 26.5"
          stroke="#252822"
          strokeWidth="2.6"
          strokeLinecap="round"
        />
      </svg>
      <div className="flex flex-col leading-none">
        <span className="font-display text-[1rem] font-bold tracking-tight text-ink whitespace-nowrap">
          LearnLens{" "}
          <span className="rounded-md bg-brand-soft px-1.5 py-0.5 text-[11px] font-bold text-brand">
            AI
          </span>
        </span>
        {!compact && (
          <span className="mt-1 text-[10px] font-medium tracking-wider uppercase text-sage-ink/75 whitespace-nowrap">
            Teacher Workspace
          </span>
        )}
      </div>
    </div>
  );
}