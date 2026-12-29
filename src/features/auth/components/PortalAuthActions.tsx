import { useEffect, useRef, useState } from 'react';
import type { MouseEvent as ReactMouseEvent } from 'react';
import {
  CaretDown,
  ShieldCheck,
  SignIn,
  SignOut,
  SquaresFour,
  UserCircle,
  UserPlus,
} from '@phosphor-icons/react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'motion/react';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { SHADCN_POPOVER_TRANSITION } from '@/shared/components';
import {
  type AuthModalMode,
  buildAuthModalHref,
  parseAuthModalMode,
  rememberAuthModalTrigger,
} from '@/features/auth/utils/authRedirect';
import {
  getDefaultRouteForRole,
  ROLE_LABELS,
  ROLE_SHORT_LABELS,
} from '@/features/auth/utils/permissions';

export interface PortalMobileActionsProps {
  onActionComplete?: () => void;
}

export function PortalHeaderActions() {
  const { user, isLoading, isAuthenticated, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuWrapRef = useRef<HTMLDivElement | null>(null);

  const currentMode = parseAuthModalMode(location.search);

  useEffect(() => {
    if (!menuOpen) {
      return;
    }

    const handlePointerDown = (event: MouseEvent) => {
      if (menuWrapRef.current && !menuWrapRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMenuOpen(false);
      }
    };

    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [menuOpen]);

  const openModal = (mode: AuthModalMode, event: ReactMouseEvent<HTMLButtonElement>) => {
    rememberAuthModalTrigger(event.currentTarget);
    navigate(buildAuthModalHref(location, mode), {
      replace: currentMode !== null,
      preventScrollReset: true,
    });
  };

  if (isLoading) {
    return (
      <span className="portal-auth-loading" aria-live="polite">
        Đang tải...
      </span>
    );
  }

  if (isAuthenticated && user) {
    return (
      <div ref={menuWrapRef} className="portal-account-menu">
        <button
          type="button"
          className="portal-account-trigger"
          onClick={() => setMenuOpen((prev) => !prev)}
          aria-expanded={menuOpen}
          aria-haspopup="menu"
          title={`${user.fullName} (${user.email})`}
        >
          <ShieldCheck size={15} weight="bold" aria-hidden="true" />
          <span className="portal-account-chip__name">{user.fullName}</span>
          {user.role !== 'student' && (
            <span className={`rbac-role-chip rbac-role-chip--${user.role}`}>
              {ROLE_SHORT_LABELS[user.role]}
            </span>
          )}
          <CaretDown size={13} weight="bold" aria-hidden="true" />
        </button>

        <AnimatePresence>
          {menuOpen && (
            <motion.div
              key="account-dropdown"
              className="portal-account-dropdown"
              role="menu"
              aria-label="Menu tài khoản"
              initial={{ opacity: 0, y: -6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={SHADCN_POPOVER_TRANSITION}
            >
              <div className="portal-account-dropdown__meta">
                <strong>{user.fullName}</strong>
                <span>{user.email}</span>
                {user.role !== 'student' && (
                  <span className="portal-account-dropdown__role">{ROLE_LABELS[user.role]}</span>
                )}
              </div>
              {user.role === 'student' ? (
                <Link
                  to={getDefaultRouteForRole(user.role)}
                  role="menuitem"
                  className="portal-account-dropdown__item"
                  onClick={() => setMenuOpen(false)}
                >
                  <UserCircle size={16} weight="bold" aria-hidden="true" />
                  <span>Hồ sơ cá nhân</span>
                </Link>
              ) : (
                <Link
                  to={getDefaultRouteForRole(user.role)}
                  role="menuitem"
                  className="portal-account-dropdown__item"
                  onClick={() => setMenuOpen(false)}
                >
                  <SquaresFour size={16} weight="bold" aria-hidden="true" />
                  <span>Không gian làm việc</span>
                </Link>
              )}
              <button
                type="button"
                role="menuitem"
                className="portal-account-dropdown__item portal-account-dropdown__item--danger"
                onClick={() => {
                  setMenuOpen(false);
                  void logout();
                }}
              >
                <SignOut size={16} weight="bold" aria-hidden="true" />
                <span>Đăng xuất</span>
              </button>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    );
  }

  return (
    <>
      <button
        type="button"
        className="portal-btn portal-btn--outline portal-btn--compact"
        onClick={(e) => openModal('login', e)}
      >
        <SignIn size={14} weight="bold" aria-hidden="true" />
        <span>Đăng nhập</span>
      </button>
      <button
        type="button"
        className="portal-btn portal-btn--primary portal-btn--compact"
        onClick={(e) => openModal('register', e)}
      >
        <UserPlus size={14} weight="bold" aria-hidden="true" />
        <span>Đăng ký</span>
      </button>
    </>
  );
}

export function PortalMobileActions({ onActionComplete }: PortalMobileActionsProps) {
  const { user, isAuthenticated, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const currentMode = parseAuthModalMode(location.search);

  const openModal = (mode: AuthModalMode, event: ReactMouseEvent<HTMLButtonElement>) => {
    rememberAuthModalTrigger(event.currentTarget);
    onActionComplete?.();
    navigate(buildAuthModalHref(location, mode), {
      replace: currentMode !== null,
      preventScrollReset: true,
    });
  };

  const handleMobileLogout = async () => {
    onActionComplete?.();
    await logout();
  };

  if (isAuthenticated && user) {
    return (
      <div className="portal-mobile-account">
        <div className="portal-mobile-account__user">
          <ShieldCheck size={16} weight="bold" aria-hidden="true" />
          <strong>{user.fullName}</strong>
          {user.role !== 'student' && (
            <span className={`rbac-role-chip rbac-role-chip--${user.role}`}>
              {ROLE_SHORT_LABELS[user.role]}
            </span>
          )}
        </div>
        <div className="portal-mobile-drawer__cta">
          <Link
            to={getDefaultRouteForRole(user.role)}
            className="portal-btn portal-btn--primary"
            onClick={() => onActionComplete?.()}
          >
            {user.role === 'student' ? (
              <>
                <UserCircle size={16} weight="bold" aria-hidden="true" />
                <span>Hồ sơ cá nhân</span>
              </>
            ) : (
              <>
                <SquaresFour size={16} weight="bold" aria-hidden="true" />
                <span>Workspace</span>
              </>
            )}
          </Link>
          <button
            type="button"
            className="portal-btn portal-btn--outline"
            onClick={() => void handleMobileLogout()}
          >
            <SignOut size={16} weight="bold" aria-hidden="true" />
            <span>Đăng xuất</span>
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="portal-mobile-drawer__cta">
      <button
        type="button"
        className="portal-btn portal-btn--outline"
        onClick={(e) => openModal('login', e)}
      >
        <SignIn size={16} weight="bold" aria-hidden="true" />
        <span>Đăng nhập</span>
      </button>
      <button
        type="button"
        className="portal-btn portal-btn--primary"
        onClick={(e) => openModal('register', e)}
      >
        <UserPlus size={16} weight="bold" aria-hidden="true" />
        <span>Đăng ký</span>
      </button>
    </div>
  );
}
