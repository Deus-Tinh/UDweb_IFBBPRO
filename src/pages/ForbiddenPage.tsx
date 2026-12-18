import { ShieldWarning } from '@phosphor-icons/react';
import { Link, useLocation } from 'react-router-dom';
import { getDefaultRouteForRole, ROLE_LABELS, useAuth } from '@/features/auth';
import type { UserRole } from '@/features/auth';
import { ROUTES } from '@/shared/constants';
import '@/styles/rbac.css';

interface ForbiddenLocationState {
  attemptedPath?: string;
  requiredRoles?: readonly UserRole[];
}

export function ForbiddenPage() {
  const { user } = useAuth();
  const location = useLocation();
  const state = (location.state as ForbiddenLocationState | null) ?? null;

  return (
    <section className="page-container">
      <div className="rbac-card rbac-forbidden">
        <div className="rbac-forbidden__icon" aria-hidden="true">
          <ShieldWarning size={32} weight="bold" />
        </div>
        <span className="rbac-tag rbac-tag--danger">HTTP 403 — KHÔNG CÓ QUYỀN TRUY CẬP</span>
        <h1>Bạn không có quyền truy cập khu vực này</h1>
        <p className="rbac-muted">
          {user ? (
            <>
              Tài khoản hiện tại <strong>{user.fullName}</strong> thuộc vai trò{' '}
              <strong>{ROLE_LABELS[user.role]}</strong> không được phép truy cập{' '}
              <code>{state?.attemptedPath ?? 'đường dẫn này'}</code>.
            </>
          ) : (
            'Tài khoản của bạn không có đủ quyền hạn để xem tài nguyên này.'
          )}
        </p>

        {state?.requiredRoles && state.requiredRoles.length > 0 && (
          <p className="rbac-muted">
            Vai trò được phép:{' '}
            <strong>{state.requiredRoles.map((r) => ROLE_LABELS[r]).join(' / ')}</strong>
          </p>
        )}

        <div className="rbac-forbidden__actions">
          {user ? (
            <Link to={getDefaultRouteForRole(user.role)} className="rbac-btn rbac-btn--primary">
              Quay về đúng không gian của bạn
            </Link>
          ) : (
            <Link to={ROUTES.LOGIN} className="rbac-btn rbac-btn--primary">
              Đăng nhập tài khoản khác
            </Link>
          )}
          <Link to={ROUTES.HOME} className="rbac-btn rbac-btn--outline">
            Về cổng thông tin IFBBPRO
          </Link>
        </div>
      </div>
    </section>
  );
}
