import { useEffect } from 'react';
import type { ReactNode } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { FloatingSupportBar } from '@/layouts/static/components/FloatingSupportBar';
import { StaticFooter } from '@/layouts/static/components/StaticFooter';
import { StaticHeader } from '@/layouts/static/components/StaticHeader';
import { StaticTopBar } from '@/layouts/static/components/StaticTopBar';
import '@/layouts/static/styles/portal.css';
import '@/layouts/static/styles/portal-pages.css';

export interface StaticLayoutProps {
  children?: ReactNode;
  headerActions?: ReactNode;
  renderMobileActions?: (closeMobileMenu: () => void) => ReactNode;
  modalSlot?: ReactNode;
}

/**
 * Khung giao diện cổng thông tin tĩnh IFBBPRO (0px, không box-shadow).
 * Giữ ranh giới kiến trúc sạch: nhận các slot hành động từ tầng page mà không phụ thuộc features/*.
 */
export function StaticLayout({
  children,
  headerActions,
  renderMobileActions,
  modalSlot,
}: StaticLayoutProps) {
  const location = useLocation();

  useEffect(() => {
    const hashId = location.hash.startsWith('#') ? location.hash.slice(1) : location.hash;
    if (hashId) {
      const target = document.getElementById(hashId);
      if (target) {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
      }
    }
    window.scrollTo(0, 0);
  }, [location.pathname, location.hash]);

  return (
    <div className="portal-root">
      <StaticTopBar />
      <StaticHeader headerActions={headerActions} renderMobileActions={renderMobileActions} />
      <main className="portal-main">{children ?? <Outlet />}</main>
      <StaticFooter />
      <FloatingSupportBar />
      {modalSlot}
    </div>
  );
}
