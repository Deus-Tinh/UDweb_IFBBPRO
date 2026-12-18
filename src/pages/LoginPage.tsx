import { Link } from 'react-router-dom';
import { getDefaultRouteForRole, LoginForm, ROLE_LABELS, useAuth } from '@/features/auth';
import '@/styles/rbac.css';

export function LoginPage() {
  const { user, logout } = useAuth();

  return (
    <section className="page-container">
      {user && (
        <div className="rbac-banner-info">
          <div>
            <strong>Đang đăng nhập:</strong> {user.fullName} ({ROLE_LABELS[user.role]})
          </div>
          <div className="rbac-banner-info__actions">
            <Link to={getDefaultRouteForRole(user.role)} className="rbac-btn rbac-btn--primary">
              Vào không gian làm việc
            </Link>
            <button
              type="button"
              className="rbac-btn rbac-btn--outline"
              onClick={() => void logout()}
            >
              Đăng xuất để đổi tài khoản
            </button>
          </div>
        </div>
      )}
      <LoginForm />
    </section>
  );
}
