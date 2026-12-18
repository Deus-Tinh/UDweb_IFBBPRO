import type { ReactNode } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { UserRole } from '@/features/auth/types/auth.types';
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
          <p>Đang xác thực phiên đăng nhập với máy chủ PHP XAMPP...</p>
        </div>
      </section>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to={ROUTES.LOGIN} replace state={{ from: location.pathname }} />;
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
