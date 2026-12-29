import type { ReactNode } from 'react';
import { Outlet } from 'react-router-dom';
import { FloatingSupportBar } from '@/layouts/static/components/FloatingSupportBar';
import { StaticFooter } from '@/layouts/static/components/StaticFooter';
import { StaticHeader } from '@/layouts/static/components/StaticHeader';
import { StaticTopBar } from '@/layouts/static/components/StaticTopBar';
import { ScrollProgressBar } from '@/shared/components';
import '@/layouts/static/styles/portal.css';

export interface StaticLayoutProps {
  children?: ReactNode;
  headerActions?: ReactNode;
  renderMobileActions?: (closeMobileMenu: () => void) => ReactNode;
  modalSlot?: ReactNode;
}

/**
 * Khung giao diện cổng thông tin tĩnh IFBBPRO kèm thanh tiến độ cuộn & hiệu ứng shadcn/ui.
 * Giữ ranh giới kiến trúc sạch: nhận các slot hành động từ tầng page mà không phụ thuộc features/*.
 */
export function StaticLayout({
  children,
  headerActions,
  renderMobileActions,
  modalSlot,
}: StaticLayoutProps) {
  return (
    <div className="portal-root">
      <ScrollProgressBar />
      <StaticTopBar />
      <StaticHeader headerActions={headerActions} renderMobileActions={renderMobileActions} />
      <main className="portal-main">{children ?? <Outlet />}</main>
      <StaticFooter />
      <FloatingSupportBar />
      {modalSlot}
    </div>
  );
}
