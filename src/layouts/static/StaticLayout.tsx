import type { ReactNode } from 'react';
import { Outlet } from 'react-router-dom';
import { FloatingSupportBar } from '@/layouts/static/components/FloatingSupportBar';
import { StaticFooter } from '@/layouts/static/components/StaticFooter';
import { StaticHeader } from '@/layouts/static/components/StaticHeader';
import { StaticTopBar } from '@/layouts/static/components/StaticTopBar';
import '@/layouts/static/styles/portal.css';

export interface StaticLayoutProps {
  children?: ReactNode;
}

/**
 * Khung giao diện cổng thông tin tĩnh IFBBPRO (0px, không box-shadow).
 */
export function StaticLayout({ children }: StaticLayoutProps) {
  return (
    <div className="portal-root">
      <StaticTopBar />
      <StaticHeader />
      <main className="portal-main">{children ?? <Outlet />}</main>
      <StaticFooter />
      <FloatingSupportBar />
    </div>
  );
}
