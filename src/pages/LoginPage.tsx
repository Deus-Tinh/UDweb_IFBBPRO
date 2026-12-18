import { Navigate, useLocation } from 'react-router-dom';
import { resolvePostAuthDestination, sanitizeInternalReturnPath, useAuth } from '@/features/auth';
import { ROUTES } from '@/shared/constants';

interface LoginLocationState {
  from?: unknown;
}

/**
 * Route /login chuyen huong thong nhat ve Auth Modal tren trang chu (/?auth=login),
 * bao toan duong dan state.from hop le va khong mo lai Modal neu da co phien dang nhap.
 */
export function LoginPage() {
  const { user, isLoading, isAuthenticated } = useAuth();
  const location = useLocation();
  const state = (location.state as LoginLocationState | null) ?? null;

  if (isLoading) {
    return (
      <section className="page-container">
        <div className="rbac-card">
          <p>Đang kiểm tra phiên đăng nhập...</p>
        </div>
      </section>
    );
  }

  if (isAuthenticated && user) {
    const destination = resolvePostAuthDestination(user.role, state?.from);
    if (destination.type === 'redirect') {
      return <Navigate to={destination.to} replace />;
    }
    if (destination.type === 'forbidden') {
      return (
        <Navigate
          to={ROUTES.FORBIDDEN}
          replace
          state={{
            attemptedPath: destination.attemptedPath,
            requiredRoles: destination.requiredRoles,
          }}
        />
      );
    }
    return <Navigate to={ROUTES.HOME} replace />;
  }

  const safeFrom = sanitizeInternalReturnPath(state?.from);
  return (
    <Navigate
      to={`${ROUTES.HOME}?auth=login`}
      replace
      state={safeFrom ? { from: safeFrom } : undefined}
    />
  );
}
