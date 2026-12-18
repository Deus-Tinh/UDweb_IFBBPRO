import type { ReactNode } from 'react';
import { usePermission } from '@/features/auth/hooks/usePermission';
import type { PermissionKey } from '@/features/auth/types/auth.types';

export interface PermissionGateProps {
  permission: PermissionKey;
  fallback?: ReactNode;
  children: ReactNode;
}

export function PermissionGate({ permission, fallback = null, children }: PermissionGateProps) {
  const { can } = usePermission();
  return <>{can(permission) ? children : fallback}</>;
}
