import type { AuthUser, PermissionKey, UserRole } from '@/features/auth/types/auth.types';
import { ROUTES } from '@/shared/constants';

export const ROLE_LEVELS: Record<UserRole, number> = {
  admin: 4,
  staff: 3,
  teacher: 2,
  student: 1,
};

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: 'Admin — Quản trị hệ thống',
  staff: 'Giáo vụ — Vận hành học vụ',
  teacher: 'Giáo viên — Giảng dạy',
  student: 'Học viên',
};

export const ROLE_SHORT_LABELS: Record<UserRole, string> = {
  admin: 'Admin',
  staff: 'Giáo vụ',
  teacher: 'Giáo viên',
  student: 'Học viên',
};

/** Nguồn chân lý duy nhất cho phân quyền truy cập từng route Workspace */
export const WORKSPACE_ROUTE_ROLES = {
  admin: ['admin'],
  staff: ['staff', 'admin'],
  teacher: ['admin', 'staff', 'teacher'],
  student: ['admin', 'student'],
} as const satisfies Record<'admin' | 'staff' | 'teacher' | 'student', readonly UserRole[]>;

/** Chi ton tai 1 tai khoan Admin duy nhat: chi cho phep phan quyen cac vai tro ben duoi */
export const ASSIGNABLE_ROLES: readonly Exclude<UserRole, 'admin'>[] = [
  'staff',
  'teacher',
  'student',
];

export const ROLE_PERMISSIONS: Record<UserRole, readonly PermissionKey[]> = {
  admin: [
    'system:manage_roles',
    'audit:view',
    'refunds:approve',
    'classes:manage_all',
    'classes:view_all_teaching',
    'teachers:manage_all',
    'students:manage_all',
    'schedules:manage_all',
    'schedules:manage_own',
    'tuition:collect',
    'attendance:manage_own',
    'grades:manage_own',
    'student:view_any',
    'student:checkin_any',
  ],
  staff: [
    'classes:manage_all',
    'classes:view_all_teaching',
    'teachers:manage_all',
    'students:manage_all',
    'schedules:manage_all',
    'tuition:collect',
    'refunds:request',
  ],
  teacher: [
    'classes:view_own',
    'schedules:manage_own',
    'attendance:manage_own',
    'grades:manage_own',
  ],
  student: [
    'classes:view_own',
    'schedules:view_own',
    'attendance:self_checkin',
    'attendance:view_own',
    'grades:view_own',
    'tuition:view_own',
  ],
};

export function hasPermission(role: UserRole | undefined, permission: PermissionKey): boolean {
  if (!role) return false;
  return ROLE_PERMISSIONS[role].includes(permission);
}

export function hasAnyRole(role: UserRole | undefined, allowedRoles: readonly UserRole[]): boolean {
  if (!role) return false;
  return allowedRoles.includes(role);
}

export function hasMinimumRole(role: UserRole | undefined, minRole: UserRole): boolean {
  if (!role) return false;
  return ROLE_LEVELS[role] >= ROLE_LEVELS[minRole];
}

export function canAccessClass(user: AuthUser | null, classId: number): boolean {
  if (!user) return false;
  if (user.role === 'admin' || user.role === 'staff') {
    return true;
  }
  return user.assignedClassIds.includes(classId);
}

export function getDefaultRouteForRole(role: UserRole): string {
  switch (role) {
    case 'admin':
      return ROUTES.ADMIN;
    case 'staff':
      return ROUTES.STAFF;
    case 'teacher':
      return ROUTES.TEACHER;
    case 'student':
      return ROUTES.STUDENT;
  }
}
