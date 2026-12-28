import { LogOut, Menu, Plus, User } from "lucide-react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { BrandMark } from "@/components/layout/BrandMark";
import { PRIMARY_NAV_ITEMS } from "@/components/layout/navigation";
import { buttonClasses } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/cn";

export interface HeaderProps {
  onOpenMobileMenu: () => void;
}

function PillNavBar() {
  return (
    <nav
      aria-label="Primary navigation"
      className="flex items-center gap-0.5 rounded-full border border-sage-border/90 bg-white/75 p-1 shadow-nav"
    >
      {PRIMARY_NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.id}
            to={item.to}
            end={item.to === "/"}
            className={({ isActive }) =>
              cn(
                "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-all duration-150",
                isActive
                  ? "bg-ink text-white shadow-card"
                  : "text-sage-ink hover:bg-sage-soft hover:text-ink"
              )
            }
          >
            {({ isActive }) => (
              <>
                <Icon
                  className={cn(
                    "h-3.5 w-3.5 shrink-0",
                    isActive ? "text-sage" : "text-sage-ink/75"
                  )}
                  aria-hidden="true"
                />
                <span>{item.label}</span>
              </>
            )}
          </NavLink>
        );
      })}
    </nav>
  );
}

export function Header({ onOpenMobileMenu }: HeaderProps) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  return (
    <header className="sticky top-0 z-30 border-b border-sage-border bg-sage/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl flex-col px-4 sm:px-6 lg:px-8">
        {/* Top row */}
        <div className="flex h-16 items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={onOpenMobileMenu}
              aria-label="Open navigation menu"
              className="inline-flex h-10 w-10 items-center justify-center rounded-full border border-sage-border bg-white/80 text-ink transition-colors hover:bg-white lg:hidden cursor-pointer"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>

            <Link
              to="/"
              aria-label="LearnLens AI Home"
              className="rounded-xl transition-opacity hover:opacity-90"
            >
              <BrandMark />
            </Link>
          </div>

          {/* Single-row horizontal pill navigation on wide desktops (xl+) */}
          <div className="hidden xl:flex xl:items-center">
            <PillNavBar />
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {user && (
              <Link to="/profile" title={user.email} className="inline-flex h-9 items-center gap-1.5 rounded-full border border-sage-border bg-white/80 px-3 text-xs font-medium text-ink transition-colors hover:bg-white">
                <User className="h-3.5 w-3.5 text-sage-ink" aria-hidden="true" />
                <span className="hidden sm:inline max-w-[110px] truncate">{user.fullName.split(" ")[0]}</span>
              </Link>
            )}
            {user && (
              <button type="button" aria-label="Sign out" title="Sign out" onClick={() => { void logout().then(() => navigate("/login", { replace: true })); }} className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-sage-border bg-white/80 text-sage-ink transition-colors hover:bg-white hover:text-ink cursor-pointer">
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            )}
            {pathname !== "/assessments" ? (
              <Link
                to="/assessments"
                className={buttonClasses({
                  variant: "primary",
                  size: "sm",
                  className: "rounded-full px-4 h-9",
                })}
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="hidden sm:inline">New Assessment</span>
                <span className="sm:hidden">New</span>
              </Link>
            ) : (
              <Link
                to="/classes"
                className={buttonClasses({
                  variant: "outline",
                  size: "sm",
                  className: "rounded-full px-4 h-9 bg-white/85 border-sage-border",
                })}
              >
                <span>My Classes</span>
              </Link>
            )}
          </div>
        </div>

        {/* Dedicated centered pill navigation row for standard laptops (lg to xl) */}
        <div className="hidden lg:flex xl:hidden items-center justify-center pb-3 pt-0.5">
          <PillNavBar />
        </div>
      </div>
    </header>
  );
}