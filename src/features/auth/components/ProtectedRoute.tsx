import type { ReactNode } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { UserRole } from '@/features/auth/types/auth.types';
import {
  isManualLogoutPending,
  sanitizeInternalReturnPath,
} from '@/features/auth/utils/authRedirect';
import { hasAnyRole } from '@/features/auth/utils/permissions';
import { ROUTES } from '@/shared/constants';

export interface ProtectedRouteProps {
  allowedRoles?: readonly UserRole[];
  children?: ReactNode;
}

export function ProtectedRoute({ allowedRoles, children }: ProtectedRouteProps) {
  const { user, isLoading, isAuthenticated } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <section className="page-container">
        <div className="rbac-card">
          <p>Đang xác thực phiên đăng nhập với máy chủ Backend API...</p>
        </div>
      </section>
    );
  }

  if (!isAuthenticated || !user) {
    if (isManualLogoutPending()) {
      return <Navigate to={ROUTES.HOME} replace />;
    }
    const attempted = sanitizeInternalReturnPath(
      `${location.pathname}${location.search}${location.hash}`,
    );
    return (
      <Navigate
        to={`${ROUTES.HOME}?auth=login`}
        replace
        state={attempted ? { from: attempted } : undefined}
      />
    );
  }

  if (allowedRoles && !hasAnyRole(user.role, allowedRoles)) {
    return (
      <Navigate
        to={ROUTES.FORBIDDEN}
        replace
        state={{ attemptedPath: location.pathname, requiredRoles: allowedRoles }}
      />
    );
  }

  return <>{children ?? <Outlet />}</>;
}
