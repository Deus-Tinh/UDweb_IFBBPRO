import { useAuth } from '@/features/auth/hooks/useAuth';
import type { PermissionKey, UserRole } from '@/features/auth/types/auth.types';
import {
  canAccessClass,
  hasAnyRole,
  hasMinimumRole,
  hasPermission,
} from '@/features/auth/utils/permissions';

export function usePermission() {
  const { user } = useAuth();

  return {
    role: user?.role,
    can: (permission: PermissionKey) => hasPermission(user?.role, permission),
    hasRole: (allowedRoles: readonly UserRole[]) => hasAnyRole(user?.role, allowedRoles),
    atLeast: (minRole: UserRole) => hasMinimumRole(user?.role, minRole),
    canAccessClass: (classId: number) => canAccessClass(user, classId),
  };
}
