import { Link, Outlet } from 'react-router-dom';
import { ROUTES } from '@/shared/constants';
import { getAppConfig } from '@/shared/utils';

export function MainLayout() {
  const { appName } = getAppConfig();

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header__inner">
          <Link to={ROUTES.HOME} className="app-brand">
            {appName}
          </Link>
          <nav className="app-nav" aria-label="Main navigation">
            <Link to={ROUTES.HOME} className="app-nav__link">
              Cổng thông tin tĩnh
            </Link>
            <Link to={ROUTES.LOGIN} className="app-nav__link">
              Đăng nhập (4 Role)
            </Link>
            <Link to={ROUTES.ARCHITECTURE} className="app-nav__link">
              Bản đồ 11 Module
            </Link>
          </nav>
        </div>
      </header>

      <main className="app-main">
        <Outlet />
      </main>

      <footer className="app-footer">
        <div className="app-footer__inner">
          <span>UDweb_IFBBPRO — React + TypeScript + Vite + MySQL XAMPP Foundation</span>
        </div>
      </footer>
    </div>
  );
}
