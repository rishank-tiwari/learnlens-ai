import { apiRequest, setCsrfToken } from "@/lib/api-client";

export type UserRole = "ADMIN" | "TEACHER";

export interface AuthUser {
  id: string;
  fullName: string;
  email: string;
  role: UserRole;
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
}

export interface AuthSession {
  user: AuthUser;
  csrfToken: string;
  expiresAt: string;
}

export interface UnownedSummary {
  unownedClasses: number;
  studentsInUnownedClasses: number;
  assessmentsInUnownedClasses: number;
}

interface RawUser {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

interface RawSession {
  user: RawUser;
  csrf_token: string;
  expires_at: string;
}

function mapUser(raw: RawUser): AuthUser {
  return {
    id: raw.id,
    fullName: raw.full_name,
    email: raw.email,
    role: raw.role,
    isActive: raw.is_active,
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
  };
}

function mapSession(raw: RawSession): AuthSession {
  setCsrfToken(raw.csrf_token);
  return {
    user: mapUser(raw.user),
    csrfToken: raw.csrf_token,
    expiresAt: raw.expires_at,
  };
}

export async function fetchSessionApi(): Promise<AuthSession> {
  const raw = await apiRequest<RawSession>("/auth/me", { skipAuthRedirect: true });
  return mapSession(raw);
}

export async function registerTeacherApi(input: {
  fullName: string;
  email: string;
  password: string;
}): Promise<AuthSession> {
  const raw = await apiRequest<RawSession>("/auth/register", {
    method: "POST",
    skipAuthRedirect: true,
    body: JSON.stringify({
      full_name: input.fullName,
      email: input.email,
      password: input.password,
    }),
  });
  return mapSession(raw);
}

export async function loginApi(input: {
  email: string;
  password: string;
}): Promise<AuthSession> {
  const raw = await apiRequest<RawSession>("/auth/login", {
    method: "POST",
    skipAuthRedirect: true,
    body: JSON.stringify(input),
  });
  return mapSession(raw);
}

export async function logoutApi(): Promise<void> {
  try {
    await apiRequest<void>("/auth/logout", {
      method: "POST",
      skipAuthRedirect: true,
    });
  } finally {
    setCsrfToken(null);
  }
}

export async function updateProfileApi(input: { fullName: string }): Promise<AuthUser> {
  const raw = await apiRequest<RawUser>("/auth/me", {
    method: "PATCH",
    body: JSON.stringify({ full_name: input.fullName }),
  });
  return mapUser(raw);
}

export async function changePasswordApi(input: {
  currentPassword: string;
  newPassword: string;
}): Promise<AuthSession> {
  const raw = await apiRequest<RawSession>("/auth/change-password", {
    method: "POST",
    skipAuthRedirect: true,
    body: JSON.stringify({
      current_password: input.currentPassword,
      new_password: input.newPassword,
    }),
  });
  return mapSession(raw);
}

export async function listAdminUsersApi(): Promise<AuthUser[]> {
  const rows = await apiRequest<RawUser[]>("/admin/users");
  return rows.map(mapUser);
}

export async function updateAdminUserStatusApi(
  userId: string,
  isActive: boolean
): Promise<AuthUser> {
  const raw = await apiRequest<RawUser>(`/admin/users/${encodeURIComponent(userId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ is_active: isActive }),
  });
  return mapUser(raw);
}

export async function fetchUnownedSummaryApi(): Promise<UnownedSummary> {
  const raw = await apiRequest<{
    unowned_classes: number;
    students_in_unowned_classes: number;
    assessments_in_unowned_classes: number;
  }>("/admin/ownership/unowned-summary");
  return {
    unownedClasses: raw.unowned_classes,
    studentsInUnownedClasses: raw.students_in_unowned_classes,
    assessmentsInUnownedClasses: raw.assessments_in_unowned_classes,
  };
}

export async function assignUnownedClassesApi(targetUserId: string): Promise<{
  assignedClasses: number;
  targetUserEmail: string;
}> {
  const raw = await apiRequest<{
    assigned_classes: number;
    target_user_id: string;
    target_user_email: string;
  }>("/admin/ownership/assign-unowned", {
    method: "POST",
    body: JSON.stringify({ target_user_id: targetUserId }),
  });
  return {
    assignedClasses: raw.assigned_classes,
    targetUserEmail: raw.target_user_email,
  };
}
