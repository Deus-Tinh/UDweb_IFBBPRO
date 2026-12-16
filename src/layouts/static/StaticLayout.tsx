import type { ReactNode } from 'react';
import { Link, Outlet } from 'react-router-dom';
import { ROUTES } from '@/shared/constants';
import { getAppConfig } from '@/shared/utils';

export interface StaticLayoutProps {
  children?: ReactNode;
}

/**
 * Khung giao diện cho các trang/màn hình tĩnh (landing, giới thiệu, liên hệ,
 * hoặc bản dựng UI tĩnh trước khi ghép dữ liệu động).
 */
export function StaticLayout({ children }: StaticLayoutProps) {
  const { appName } = getAppConfig();

  return (
    <div className="static-shell">
      <header className="app-header">
        <div className="app-header__inner">
          <Link to={ROUTES.HOME} className="app-brand">
            {appName}
          </Link>
          <nav className="app-nav" aria-label="Static layout navigation">
            <Link to={ROUTES.HOME} className="app-nav__link">
              Quay về trang chính
            </Link>
          </nav>
        </div>
      </header>

      <main className="app-main">{children ?? <Outlet />}</main>
    </div>
  );
}
