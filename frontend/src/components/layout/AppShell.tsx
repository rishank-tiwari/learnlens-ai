import { useEffect, useState } from "react";
import { AlertCircle, RefreshCw, X } from "lucide-react";
import { Outlet, useLocation } from "react-router-dom";
import { Header } from "@/components/layout/Header";
import { Sidebar } from "@/components/layout/Sidebar";
import { useHealthQuery } from "@/lib/health";

export function AppShell() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [bannerDismissed, setBannerDismissed] = useState(false);
  const { pathname } = useLocation();

  // Preserve live backend health connectivity quietly without cluttering navigation.
  const { isError, isFetching, refetch } = useHealthQuery();

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [pathname]);

  useEffect(() => {
    if (!isError) setBannerDismissed(false);
  }, [isError]);

  return (
    <div className="flex min-h-screen flex-col bg-canvas text-ink">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-full focus:bg-brand focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>

      <Header onOpenMobileMenu={() => setMobileMenuOpen(true)} />

      <Sidebar
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      {isError && !bannerDismissed && (
        <div
          role="status"
          className="border-b border-butter-border bg-butter-soft px-4 py-2.5 sm:px-6 lg:px-8"
        >
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 text-xs text-butter-ink">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                We are having trouble reaching LearnLens right now. You can keep organizing your classes here while we reconnect.
              </span>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  void refetch();
                }}
                disabled={isFetching}
                className="inline-flex items-center gap-1 rounded-full border border-butter-border bg-white px-3 py-1 font-medium text-butter-ink hover:bg-canvas cursor-pointer disabled:opacity-60"
              >
                <RefreshCw
                  className={`h-3 w-3 ${isFetching ? "animate-spin" : ""}`}
                  aria-hidden="true"
                />
                <span>Try again</span>
              </button>
              <button
                type="button"
                onClick={() => setBannerDismissed(true)}
                aria-label="Dismiss notice"
                className="rounded-full p-1 hover:bg-butter-border/50 cursor-pointer"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      )}

      <main
        id="main-content"
        className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8"
      >
        <Outlet />
      </main>

      <footer className="border-t border-line bg-surface/65 px-4 py-5 sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-1.5 text-xs text-ink-muted sm:flex-row sm:items-center sm:justify-between">
          <span className="font-medium text-ink-secondary">
            LearnLens AI — Friendly learning insights for teachers
          </span>
          <span>Printed paper worksheets • No student app required</span>
        </div>
      </footer>
    </div>
  );
}