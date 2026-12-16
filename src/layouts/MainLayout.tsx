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
              Tổng quan khung
            </Link>
            <Link to={ROUTES.STATIC_PREVIEW} className="app-nav__link">
              Layout tĩnh
            </Link>
          </nav>
        </div>
      </header>

      <main className="app-main">
        <Outlet />
      </main>

      <footer className="app-footer">
        <div className="app-footer__inner">
          <span>UDweb_IFBBPRO — React + TypeScript + Vite Foundation</span>
        </div>
      </footer>
    </div>
  );
}
