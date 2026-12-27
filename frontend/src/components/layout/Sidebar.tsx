import { FileText, X } from "lucide-react";
import { NavLink } from "react-router-dom";
import { BrandMark } from "@/components/layout/BrandMark";
import { PRIMARY_NAV_ITEMS } from "@/components/layout/navigation";
import { cn } from "@/lib/cn";

export interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

/** Responsive soft-sage navigation drawer used on mobile and tablet screens. */
export function Sidebar({ mobileOpen, onCloseMobile }: SidebarProps) {
  if (!mobileOpen) return null;

  return (
    <div
      className="fixed inset-0 z-40 lg:hidden"
      role="dialog"
      aria-modal="true"
      aria-label="Navigation menu"
    >
      <div
        className="fixed inset-0 bg-ink/40 backdrop-blur-[2px]"
        onClick={onCloseMobile}
        aria-hidden="true"
      />

      <aside className="fixed inset-y-0 left-0 z-50 flex w-76 max-w-[86vw] flex-col border-r border-sage-border bg-sage-soft shadow-popover">
        <div className="flex h-16 items-center justify-between border-b border-sage-border bg-sage px-5">
          <NavLink
            to="/"
            onClick={onCloseMobile}
            aria-label="LearnLens AI Home"
            className="rounded-xl"
          >
            <BrandMark />
          </NavLink>
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-sage-border bg-white/80 text-ink hover:bg-white cursor-pointer"
          >
            <X className="h-4.5 w-4.5" aria-hidden="true" />
          </button>
        </div>

        <nav aria-label="Mobile navigation" className="flex-1 overflow-y-auto px-3.5 py-5">
          <p className="mb-2.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-sage-ink/70">
            Workspace
          </p>
          <ul className="space-y-1.5">
            {PRIMARY_NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <li key={item.id}>
                  <NavLink
                    to={item.to}
                    end={item.to === "/"}
                    onClick={onCloseMobile}
                    className={({ isActive }) =>
                      cn(
                        "flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-sm font-medium transition-colors",
                        isActive
                          ? "bg-ink text-white shadow-card"
                          : "text-sage-ink hover:bg-white/80 hover:text-ink"
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        <Icon
                          className={cn(
                            "h-[18px] w-[18px] shrink-0",
                            isActive ? "text-sage" : "text-sage-ink/70"
                          )}
                          aria-hidden="true"
                        />
                        <div className="min-w-0">
                          <span className="block truncate">{item.label}</span>
                          <span
                            className={cn(
                              "block truncate text-[11px] font-normal",
                              isActive ? "text-white/75" : "text-ink-muted"
                            )}
                          >
                            {item.shortDescription}
                          </span>
                        </div>
                      </>
                    )}
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="border-t border-sage-border p-4">
          <div className="flex items-start gap-2.5 rounded-2xl border border-sage-border bg-white/80 p-3.5">
            <FileText
              className="mt-0.5 h-4 w-4 shrink-0 text-brand"
              aria-hidden="true"
            />
            <p className="text-xs leading-relaxed text-ink-secondary">
              Built for printed paper worksheets. Students do not need a separate app or login.
            </p>
          </div>
        </div>
      </aside>
    </div>
  );
}