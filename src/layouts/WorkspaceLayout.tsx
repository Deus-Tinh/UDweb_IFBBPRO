import { ShieldCheck, SignOut } from '@phosphor-icons/react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  hasAnyRole,
  markManualLogoutRedirect,
  ROLE_SHORT_LABELS,
  useAuth,
  WORKSPACE_ROUTE_ROLES,
} from '@/features/auth';
import { ROUTES } from '@/shared/constants';
import '@/styles/rbac.css';

export function WorkspaceLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    markManualLogoutRedirect();
    await logout();
    navigate(ROUTES.HOME, { replace: true });
  };

  return (
    <div className="rbac-shell">
      <header className="rbac-topbar">
        <div className="rbac-container rbac-topbar__inner">
          <div className="rbac-topbar__left">
            <Link to={ROUTES.HOME} className="rbac-brand">
              <img src="/favicon.svg" width="36" height="36" alt="" />
              <span>IFBBPRO WORKSPACE</span>
            </Link>

            <nav className="rbac-nav" aria-label="Điều hướng phân quyền">
              {hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.admin) && (
                <NavLink to={ROUTES.ADMIN} className="rbac-nav__link">
                  Admin
                </NavLink>
              )}
              {hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.staff) && (
                <NavLink to={ROUTES.STAFF} className="rbac-nav__link">
                  Giáo vụ
                </NavLink>
              )}
              {hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.teacher) && (
                <NavLink to={ROUTES.TEACHER} className="rbac-nav__link">
                  {user?.role === 'staff' ? 'Giáo viên (Chỉ xem)' : 'Giáo viên'}
                </NavLink>
              )}
              {hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.student) && (
                <NavLink to={ROUTES.STUDENT} className="rbac-nav__link">
                  Học viên
                </NavLink>
              )}
            </nav>
          </div>

          <div className="rbac-topbar__right">
            {user && (
              <div className="rbac-user-pill">
                <ShieldCheck size={15} weight="bold" aria-hidden="true" />
                <span>{user.fullName}</span>
                {user.role !== 'student' && (
                  <span className={`rbac-role-chip rbac-role-chip--${user.role}`}>
                    {ROLE_SHORT_LABELS[user.role]}
                  </span>
                )}
              </div>
            )}
            <Link to={ROUTES.HOME} className="rbac-btn rbac-btn--ghost-light">
              Cổng thông tin
            </Link>
            <button
              type="button"
              className="rbac-btn rbac-btn--danger"
              onClick={() => void handleLogout()}
            >
              <SignOut size={15} weight="bold" aria-hidden="true" />
              <span>Đăng xuất</span>
            </button>
          </div>
        </div>
      </header>

      <main className="rbac-main">
        <div className="rbac-container">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
