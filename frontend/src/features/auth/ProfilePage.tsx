import { useEffect, useState, type FormEvent } from "react";
import { LogOut, ShieldCheck, UserCheck } from "lucide-react";
import { useNavigate } from "react-router-dom";
import {
  Button,
  Card,
  FormField,
  Input,
  PageHeader,
  Select,
  StatusBadge,
  useToast,
} from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import {
  assignUnownedClassesApi,
  changePasswordApi,
  fetchUnownedSummaryApi,
  listAdminUsersApi,
  updateAdminUserStatusApi,
  updateProfileApi,
  type AuthUser,
  type UnownedSummary,
} from "@/services/auth-api";

export function ProfilePage() {
  const { user, isAdmin, setUser, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.fullName ?? "");
  const [savingName, setSavingName] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);
  const [pwError, setPwError] = useState<string | null>(null);

  const [adminUsers, setAdminUsers] = useState<AuthUser[]>([]);
  const [unowned, setUnowned] = useState<UnownedSummary | null>(null);
  const [targetUserId, setTargetUserId] = useState("");
  const [assigning, setAssigning] = useState(false);

  useEffect(() => {
    setFullName(user?.fullName ?? "");
  }, [user?.fullName]);

  useEffect(() => {
    if (!isAdmin) return;
    void (async () => {
      try {
        const [users, summary] = await Promise.all([
          listAdminUsersApi(),
          fetchUnownedSummaryApi(),
        ]);
        setAdminUsers(users);
        setUnowned(summary);
        const firstActive = users.find((u) => u.isActive);
        if (firstActive && !targetUserId) setTargetUserId(firstActive.id);
      } catch {
        // Keep safe empty state if admin query fails
      }
    })();
  }, [isAdmin, targetUserId]);

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    if (fullName.trim().length < 2) {
      showToast({ variant: "error", title: "Name is too short", description: "Enter at least 2 characters." });
      return;
    }
    setSavingName(true);
    try {
      const updated = await updateProfileApi({ fullName: fullName.trim() });
      setUser(updated);
      showToast({ variant: "success", title: "Profile updated" });
    } catch (err) {
      showToast({ variant: "error", title: "Could not save profile", description: err instanceof Error ? err.message : "Please try again." });
    } finally {
      setSavingName(false);
    }
  };

  const handleChangePassword = async (e: FormEvent) => {
    e.preventDefault();
    setPwError(null);
    if (!currentPassword || !newPassword) {
      setPwError("Please fill in your current and new passwords.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPwError("New passwords do not match.");
      return;
    }
    setSavingPassword(true);
    try {
      const session = await changePasswordApi({ currentPassword, newPassword });
      setUser(session.user);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      showToast({ variant: "success", title: "Password updated", description: "Other active sessions have been signed out." });
    } catch (err) {
      setPwError(err instanceof Error ? err.message : "Could not change password.");
    } finally {
      setSavingPassword(false);
    }
  };

  const handleToggleUser = async (target: AuthUser) => {
    try {
      const updated = await updateAdminUserStatusApi(target.id, !target.isActive);
      setAdminUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      showToast({ variant: "success", title: updated.isActive ? "Account reactivated" : "Account deactivated", description: updated.email });
    } catch (err) {
      showToast({ variant: "error", title: "Could not update user", description: err instanceof Error ? err.message : "Please try again." });
    }
  };

  const handleAssignUnowned = async () => {
    if (!targetUserId) return;
    setAssigning(true);
    try {
      const res = await assignUnownedClassesApi(targetUserId);
      setUnowned(await fetchUnownedSummaryApi());
      showToast({ variant: "success", title: "Ownership assigned", description: `Assigned ${res.assignedClasses} class(es) to ${res.targetUserEmail}.` });
    } catch (err) {
      showToast({ variant: "error", title: "Could not assign records", description: err instanceof Error ? err.message : "Please try again." });
    } finally {
      setAssigning(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  if (!user) return null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Account & Security"
        description="Manage your teacher profile, password, and active session."
        breadcrumbs={[{ label: "Dashboard", to: "/" }, { label: "Account" }]}
        actions={
          <Button variant="outline" leftIcon={<LogOut className="h-4 w-4" />} onClick={() => { void handleLogout(); }}>
            Sign out
          </Button>
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-6">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-ink">Profile details</h2>
              <p className="mt-1 text-xs text-ink-muted">{user.email}</p>
            </div>
            <StatusBadge label={user.role === "ADMIN" ? "Admin" : "Teacher"} tone={user.role === "ADMIN" ? "lavender" : "sage"} />
          </div>
          <form onSubmit={(e) => { void handleSaveProfile(e); }} className="mt-5 space-y-4">
            <FormField id="profile-name" label="Full name" required>
              <Input id="profile-name" value={fullName} onChange={(e) => setFullName(e.target.value)} disabled={savingName} />
            </FormField>
            <Button type="submit" loading={savingName}>Save profile</Button>
          </form>
        </Card>

        <Card className="p-6">
          <h2 className="text-base font-semibold text-ink">Change password</h2>
          <p className="mt-1 text-xs text-ink-muted">Changing your password signs out all other devices immediately.</p>
          <form onSubmit={(e) => { void handleChangePassword(e); }} className="mt-5 space-y-4">
            {pwError && (
              <p role="alert" className="rounded-xl border border-danger-border bg-danger-soft/85 px-3 py-2 text-xs font-medium text-danger">{pwError}</p>
            )}
            <FormField id="pw-current" label="Current password" required>
              <Input id="pw-current" type="password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} disabled={savingPassword} />
            </FormField>
            <FormField id="pw-new" label="New password" hint="8+ characters with letters and numbers." required>
              <Input id="pw-new" type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} disabled={savingPassword} />
            </FormField>
            <FormField id="pw-confirm" label="Confirm new password" required>
              <Input id="pw-confirm" type="password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} disabled={savingPassword} />
            </FormField>
            <Button type="submit" loading={savingPassword}>Update password</Button>
          </form>
        </Card>
      </div>

      {isAdmin && (
        <div className="space-y-6">
          <Card className="p-6">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-primary-strong" aria-hidden="true" />
              <h2 className="text-base font-semibold text-ink">Legacy Unowned Records</h2>
            </div>
            <p className="mt-1 text-xs text-ink-muted">Pre-authentication classes remain hidden from regular teachers until assigned to an owner.</p>
            {unowned && (
              <div className="mt-4 flex flex-wrap items-end gap-4">
                <div className="rounded-xl border border-sage-border bg-sage-soft/60 px-4 py-2.5 text-sm">
                  <span className="font-semibold text-ink">{unowned.unownedClasses}</span> unowned classes •{" "}
                  <span className="font-semibold text-ink">{unowned.studentsInUnownedClasses}</span> students •{" "}
                  <span className="font-semibold text-ink">{unowned.assessmentsInUnownedClasses}</span> assessments
                </div>
                {unowned.unownedClasses > 0 && (
                  <>
                    <FormField id="assign-target" label="Assign to account" className="min-w-[240px]">
                      <Select id="assign-target" value={targetUserId} onChange={(e) => setTargetUserId(e.target.value)}>
                        {adminUsers.filter((u) => u.isActive).map((u) => (
                          <option key={u.id} value={u.id}>{u.fullName} ({u.email})</option>
                        ))}
                      </Select>
                    </FormField>
                    <Button loading={assigning} onClick={() => { void handleAssignUnowned(); }}>Assign ownership</Button>
                  </>
                )}
              </div>
            )}
          </Card>

          <Card className="p-6">
            <div className="flex items-center gap-2">
              <UserCheck className="h-5 w-5 text-primary-strong" aria-hidden="true" />
              <h2 className="text-base font-semibold text-ink">Accounts ({adminUsers.length})</h2>
            </div>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-border text-xs uppercase tracking-wide text-ink-muted">
                  <tr>
                    <th className="py-2 pr-4">Name</th>
                    <th className="py-2 pr-4">Email</th>
                    <th className="py-2 pr-4">Role</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/70">
                  {adminUsers.map((u) => (
                    <tr key={u.id}>
                      <td className="py-3 pr-4 font-medium text-ink">{u.fullName}</td>
                      <td className="py-3 pr-4 text-ink-muted">{u.email}</td>
                      <td className="py-3 pr-4"><StatusBadge label={u.role} tone={u.role === "ADMIN" ? "lavender" : "sage"} /></td>
                      <td className="py-3 pr-4"><StatusBadge label={u.isActive ? "Active" : "Inactive"} tone={u.isActive ? "sage" : "warning"} /></td>
                      <td className="py-3 text-right">
                        {u.id !== user.id && (
                          <Button size="sm" variant="outline" onClick={() => { void handleToggleUser(u); }}>
                            {u.isActive ? "Deactivate" : "Reactivate"}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
