import { AuthModal, PortalHeaderActions, PortalMobileActions } from '@/features/auth';
import { StaticLayout } from '@/layouts';
import '@/styles/rbac.css';

/**
 * Trang vỏ ghép nối StaticLayout (giao diện tĩnh) với cụm hành động xác thực và AuthModal.
 */
export function PortalShellPage() {
  return (
    <StaticLayout
      headerActions={<PortalHeaderActions />}
      renderMobileActions={(closeMobileMenu) => (
        <PortalMobileActions onActionComplete={closeMobileMenu} />
      )}
      modalSlot={<AuthModal />}
    />
  );
}
