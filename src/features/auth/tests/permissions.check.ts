import type { AuthUser } from '@/features/auth/types/auth.types';
import {
  ASSIGNABLE_ROLES,
  canAccessClass,
  getDefaultRouteForRole,
  hasPermission,
  ROLE_LEVELS,
} from '@/features/auth/utils/permissions';

/**
 * Ham kiem tra nhanh ma tran phan quyen 4 vai tro (admin > staff > teacher > student).
 * Co the goi trong script test hoac Vitest khi nhom bo sung test runner.
 */
export function verifyRbacMatrix(): void {
  const assert = (cond: boolean, message: string) => {
    if (!cond) {
      throw new Error(`RBAC assertion failed: ${message}`);
    }
  };

  assert(
    ROLE_LEVELS.admin > ROLE_LEVELS.staff &&
      ROLE_LEVELS.staff > ROLE_LEVELS.teacher &&
      ROLE_LEVELS.teacher > ROLE_LEVELS.student,
    'Role hierarchy must be admin > staff > teacher > student',
  );

  // Single-admin rule: assignable dropdown never includes admin
  assert(
    !(ASSIGNABLE_ROLES as readonly string[]).includes('admin'),
    'admin role must not be assignable via role management',
  );

  // Admin full-system authority across all 4 workspaces + audit logs, EXCEPT creating refund requests (Maker-Checker)
  assert(hasPermission('admin', 'audit:view'), 'admin must view audit logs');
  assert(hasPermission('admin', 'refunds:approve'), 'admin must approve refunds');
  assert(
    !hasPermission('admin', 'refunds:request'),
    'admin must NOT request refunds (strict maker-checker separation)',
  );
  assert(
    hasPermission('admin', 'classes:view_all_teaching') &&
      hasPermission('admin', 'attendance:manage_own') &&
      hasPermission('admin', 'grades:manage_own'),
    'admin must have full read/write teaching access across all classes',
  );
  assert(
    hasPermission('admin', 'student:view_any') && hasPermission('admin', 'student:checkin_any'),
    'admin must inspect and check in for any student',
  );

  // Staff: operational + read-only /teacher view, no refund approval, no role management, no teaching write
  assert(!hasPermission('staff', 'refunds:approve'), 'staff must NOT approve refunds');
  assert(hasPermission('staff', 'refunds:request'), 'staff must request refunds');
  assert(!hasPermission('staff', 'system:manage_roles'), 'staff must NOT manage system roles');
  assert(
    hasPermission('staff', 'classes:view_all_teaching'),
    'staff must have read-only access to teaching classes',
  );
  assert(
    !hasPermission('staff', 'attendance:manage_own') &&
      !hasPermission('staff', 'grades:manage_own'),
    'staff must NOT write attendance or grades',
  );

  // Teacher scope: only own classes
  const teacherA: AuthUser = {
    id: 3,
    email: 'gv.anh@ifbbpro.edu.vn',
    fullName: 'GV Anh',
    role: 'teacher',
    isActive: true,
    teacherId: 1,
    studentId: null,
    assignedClassIds: [1],
  };
  assert(canAccessClass(teacherA, 1), 'teacher A must access own class 1');
  assert(!canAccessClass(teacherA, 2), 'teacher A must NOT access teacher B class 2');
  assert(!hasPermission('teacher', 'classes:manage_all'), 'teacher must NOT manage all classes');

  // Student scope: self check-in & view own schedule/grades/tuition
  assert(hasPermission('student', 'schedules:view_own'), 'student must view own schedules');
  assert(hasPermission('student', 'attendance:self_checkin'), 'student must self check-in');
  assert(!hasPermission('student', 'attendance:manage_own'), 'student must NOT manage attendance');
  assert(getDefaultRouteForRole('staff') === '/staff', 'staff default route must be /staff');
}
