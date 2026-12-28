import { useState, type FormEvent } from "react";
import { Eye, EyeOff, Lock, Mail } from "lucide-react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { BrandMark } from "@/components/layout/BrandMark";
import { Button, Card, FormField, Input } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";

export function LoginPage() {
  const { isAuthenticated, isLoading, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from || "/";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isLoading && isAuthenticated) {
    return <Navigate to={from} replace />;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!email.trim() || !password) {
      setError("Please enter both your email address and password.");
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      navigate(from, { replace: true });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not sign in right now. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4 py-10">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center text-center">
          <div className="rounded-2xl border border-sage-border bg-sage/75 px-4 py-2.5 shadow-card">
            <BrandMark />
          </div>
          <h1 className="mt-5 text-2xl font-bold tracking-tight text-ink">
            Sign in to your workspace
          </h1>
          <p className="mt-1.5 text-sm text-ink-muted">
            Access your own classes, student rosters, assessments, and printable worksheets.
          </p>
        </div>

        <Card className="border-sage-border/90 bg-white p-6 sm:p-7">
          <form onSubmit={(e) => { void handleSubmit(e); }} className="space-y-4" noValidate>
            {error && (
              <div
                role="alert"
                className="rounded-xl border border-danger-border bg-danger-soft/85 px-3.5 py-2.5 text-xs font-medium text-danger"
              >
                {error}
              </div>
            )}

            <FormField id="login-email" label="Email address" required>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                <Input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="teacher@school.edu"
                  className="pl-9"
                  disabled={submitting}
                />
              </div>
            </FormField>

            <FormField id="login-password" label="Password" required>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                <Input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="pl-9 pr-10"
                  disabled={submitting}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1 text-ink-muted hover:bg-sage-soft hover:text-ink cursor-pointer"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </FormField>

            <Button type="submit" className="w-full" loading={submitting}>
              Sign in
            </Button>
          </form>

          <p className="mt-5 text-center text-xs text-ink-muted">
            New teacher?{" "}
            <Link to="/register" className="font-semibold text-primary-strong hover:underline">
              Create a teacher account
            </Link>
          </p>
        </Card>

        <p className="text-center text-xs text-ink-muted">
          Your session uses secure HttpOnly cookies. Printed worksheets never require a student app.
        </p>
      </div>
    </div>
  );
}
