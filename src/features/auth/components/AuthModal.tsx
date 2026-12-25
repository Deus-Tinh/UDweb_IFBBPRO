import { useCallback, useEffect, useRef, useState } from 'react';
import type { MouseEvent } from 'react';
import { X } from '@phosphor-icons/react';
import { AnimatePresence, motion } from 'motion/react';
import { useLocation, useNavigate } from 'react-router-dom';
import { LoginForm } from '@/features/auth/components/LoginForm';
import { RegisterForm } from '@/features/auth/components/RegisterForm';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { AuthUser } from '@/features/auth/types/auth.types';
import {
  type AuthModalMode,
  buildAuthModalHref,
  clearManualLogoutRedirect,
  parseAuthModalMode,
  peekAuthModalTrigger,
  rememberAuthModalTrigger,
  resolvePostAuthDestination,
  sanitizeInternalReturnPath,
} from '@/features/auth/utils/authRedirect';
import { SHADCN_EASE, SHADCN_SPRING } from '@/shared/components';
import { ROUTES } from '@/shared/constants';

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(', ');

interface RouteLocationState {
  from?: unknown;
}

export function AuthModal() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, isLoading, isAuthenticated } = useAuth();

  const mode = parseAuthModalMode(location.search);
  const isOpen = mode !== null && !isLoading && !isAuthenticated;

  const [isSubmitting, setIsSubmitting] = useState(false);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const firstInputRef = useRef<HTMLInputElement | null>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const wasOpenRef = useRef(false);

  const locationState = (location.state as RouteLocationState | null) ?? null;
  const safeFrom = sanitizeInternalReturnPath(locationState?.from);

  // Reset co dang xuat thu cong ngay khi da ve toi trang cong thong tin
  useEffect(() => {
    if (!isAuthenticated) {
      clearManualLogoutRedirect();
    }
  }, [isAuthenticated, location.pathname]);

  // Neu nguoi dung da co phien dang nhap hop le ma URL van con ?auth=login|register -> khong mo lai Modal, tu dong don URL / dieu huong
  useEffect(() => {
    if (mode === null || isLoading || !isAuthenticated || !user) {
      return;
    }

    const destination = resolvePostAuthDestination(user.role, locationState?.from);
    if (destination.type === 'redirect') {
      navigate(destination.to, { replace: true });
      return;
    }
    if (destination.type === 'forbidden') {
      navigate(ROUTES.FORBIDDEN, {
        replace: true,
        state: {
          attemptedPath: destination.attemptedPath,
          requiredRoles: destination.requiredRoles,
        },
      });
      return;
    }

    navigate(buildAuthModalHref(location, null), {
      replace: true,
      preventScrollReset: true,
    });
  }, [mode, isLoading, isAuthenticated, user, location, locationState?.from, navigate]);

  const restoreOpenerFocus = useCallback(() => {
    const candidate = openerRef.current ?? peekAuthModalTrigger();
    openerRef.current = null;
    rememberAuthModalTrigger(null);

    window.requestAnimationFrame(() => {
      if (candidate && candidate.isConnected && candidate.offsetParent !== null) {
        candidate.focus({ preventScroll: true });
        return;
      }
      const mobileToggle = document.querySelector<HTMLElement>('.portal-mobile-toggle');
      if (mobileToggle && mobileToggle.offsetParent !== null) {
        mobileToggle.focus({ preventScroll: true });
      }
    });
  }, []);

  // Ghi nhan nut mo Modal va tra focus khi Modal dong
  useEffect(() => {
    if (isOpen && !wasOpenRef.current) {
      const recorded = peekAuthModalTrigger();
      if (recorded) {
        openerRef.current = recorded;
      } else if (
        document.activeElement instanceof HTMLElement &&
        document.activeElement !== document.body
      ) {
        openerRef.current = document.activeElement;
      }
    } else if (!isOpen && wasOpenRef.current) {
      restoreOpenerFocus();
    }
    wasOpenRef.current = isOpen;
  }, [isOpen, restoreOpenerFocus]);

  // Khoa cuon trang nen khi Modal mo, giu nguyen vi tri cuon hien tai
  useEffect(() => {
    if (!isOpen) {
      return;
    }

    const previousOverflow = document.body.style.overflow;
    const previousPaddingRight = document.body.style.paddingRight;
    const scrollbarWidth = window.innerWidth - document.documentElement.clientWidth;

    document.body.style.overflow = 'hidden';
    if (scrollbarWidth > 0) {
      document.body.style.paddingRight = `${scrollbarWidth}px`;
    }

    return () => {
      document.body.style.overflow = previousOverflow;
      document.body.style.paddingRight = previousPaddingRight;
    };
  }, [isOpen]);

  // Tu dong focus vao truong nhap dau tien khi mo Modal hoac khi chuyen tab
  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const frameId = window.requestAnimationFrame(() => {
      if (firstInputRef.current) {
        firstInputRef.current.focus({ preventScroll: true });
      } else {
        dialogRef.current?.focus({ preventScroll: true });
      }
    });
    return () => window.cancelAnimationFrame(frameId);
  }, [isOpen, mode]);

  const handleClose = useCallback(() => {
    if (isSubmitting) {
      return;
    }
    navigate(buildAuthModalHref(location, null), {
      replace: true,
      preventScrollReset: true,
    });
  }, [isSubmitting, location, navigate]);

  // Focus trap (Tab / Shift + Tab) va dong bang phim Escape (bi khoa khi dang submit)
  useEffect(() => {
    if (!isOpen) {
      return;
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        if (!isSubmitting) {
          handleClose();
        }
        return;
      }

      if (event.key !== 'Tab') {
        return;
      }

      const container = dialogRef.current;
      if (!container) {
        return;
      }

      const focusable = Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR));
      if (focusable.length === 0) {
        event.preventDefault();
        container.focus({ preventScroll: true });
        return;
      }

      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const active = document.activeElement as HTMLElement | null;

      if (event.shiftKey) {
        if (!active || !container.contains(active) || active === first) {
          event.preventDefault();
          last.focus({ preventScroll: true });
        }
      } else if (!active || !container.contains(active) || active === last) {
        event.preventDefault();
        first.focus({ preventScroll: true });
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, isSubmitting, handleClose]);

  const switchTab = (nextMode: AuthModalMode) => {
    if (isSubmitting || mode === nextMode) {
      return;
    }
    navigate(buildAuthModalHref(location, nextMode), {
      replace: true,
      preventScrollReset: true,
      state: location.state,
    });
  };

  const handleAuthSuccess = (authenticatedUser: AuthUser) => {
    const destination = resolvePostAuthDestination(authenticatedUser.role, locationState?.from);

    if (destination.type === 'redirect') {
      navigate(destination.to, { replace: true });
      return;
    }

    if (destination.type === 'forbidden') {
      navigate(ROUTES.FORBIDDEN, {
        replace: true,
        state: {
          attemptedPath: destination.attemptedPath,
          requiredRoles: destination.requiredRoles,
        },
      });
      return;
    }

    navigate(buildAuthModalHref(location, null), {
      replace: true,
      preventScrollReset: true,
    });
  };

  const handleBackdropMouseDown = (event: MouseEvent<HTMLDivElement>) => {
    if (event.target === event.currentTarget && !isSubmitting) {
      handleClose();
    }
  };

  const handleJumpToConsultation = () => {
    if (isSubmitting) {
      return;
    }
    navigate(buildAuthModalHref({ ...location, hash: '#consultation-register' }, null), {
      replace: true,
      preventScrollReset: true,
    });
    window.requestAnimationFrame(() => {
      document.getElementById('consultation-register')?.scrollIntoView({ behavior: 'smooth' });
    });
  };

  const titleText =
    mode === 'login' ? 'Đăng nhập hệ thống IFBBPRO' : 'Đăng ký tài khoản học viên IFBBPRO';

  return (
    <AnimatePresence>
      {isOpen && mode && (
        <motion.div
          key="auth-modal-backdrop"
          className="rbac-modal-backdrop"
          onMouseDown={handleBackdropMouseDown}
          data-testid="auth-modal-backdrop"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.16, ease: SHADCN_EASE }}
        >
          <motion.div
            ref={dialogRef}
            className="rbac-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="auth-modal-title"
            aria-describedby="auth-modal-subtitle"
            tabIndex={-1}
            initial={{ opacity: 0, scale: 0.985, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.985, y: 6 }}
            transition={{ duration: 0.2, ease: SHADCN_EASE }}
          >
            <div className="rbac-modal__topbar">
              <span className="rbac-tag">CỔNG TÀI KHOẢN IFBBPRO</span>
              <button
                type="button"
                className="rbac-modal__close"
                onClick={handleClose}
                disabled={isSubmitting}
                aria-label="Đóng cửa sổ xác thực"
                title="Đóng (Esc)"
              >
                <X size={18} weight="bold" aria-hidden="true" />
              </button>
            </div>

            <div className="rbac-modal__tabs" role="tablist" aria-label="Chế độ xác thực">
              <button
                type="button"
                role="tab"
                id="auth-tab-login"
                aria-selected={mode === 'login'}
                aria-controls="auth-modal-panel"
                className={`rbac-modal__tab${mode === 'login' ? ' is-active' : ''}`}
                onClick={() => switchTab('login')}
                disabled={isSubmitting}
              >
                <span>Đăng nhập</span>
                {mode === 'login' && (
                  <motion.span
                    layoutId="auth-modal-tab-underline"
                    className="rbac-modal__tab-indicator"
                    transition={SHADCN_SPRING}
                    aria-hidden="true"
                  />
                )}
              </button>
              <button
                type="button"
                role="tab"
                id="auth-tab-register"
                aria-selected={mode === 'register'}
                aria-controls="auth-modal-panel"
                className={`rbac-modal__tab${mode === 'register' ? ' is-active' : ''}`}
                onClick={() => switchTab('register')}
                disabled={isSubmitting}
              >
                <span>Đăng ký tài khoản</span>
                {mode === 'register' && (
                  <motion.span
                    layoutId="auth-modal-tab-underline"
                    className="rbac-modal__tab-indicator"
                    transition={SHADCN_SPRING}
                    aria-hidden="true"
                  />
                )}
              </button>
            </div>

            <div
              id="auth-modal-panel"
              className="rbac-modal__body"
              role="tabpanel"
              aria-labelledby={mode === 'login' ? 'auth-tab-login' : 'auth-tab-register'}
            >
              <AnimatePresence mode="wait" initial={false}>
                <motion.div
                  key={mode}
                  initial={{ opacity: 0, y: 4 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.15, ease: SHADCN_EASE }}
                >
                  <div className="rbac-modal__head">
                    <h2 id="auth-modal-title">{titleText}</h2>
                    <p id="auth-modal-subtitle" className="rbac-muted">
                      {mode === 'login'
                        ? safeFrom
                          ? `Vui lòng đăng nhập để tiếp tục truy cập ${safeFrom}.`
                          : 'Đăng nhập để truy cập lịch học, điểm danh, điểm số và không gian quản lý theo phân quyền.'
                        : 'Khởi tạo tài khoản học viên mới để theo dõi khóa học, lịch thi và học phí trực tuyến.'}
                    </p>
                  </div>

                  {mode === 'login' ? (
                    <LoginForm
                      key="modal-login-form"
                      variant="modal"
                      initialFocusRef={firstInputRef}
                      onSuccess={handleAuthSuccess}
                      onSwitchToRegister={() => switchTab('register')}
                      onSubmittingChange={setIsSubmitting}
                    />
                  ) : (
                    <RegisterForm
                      key="modal-register-form"
                      initialFocusRef={firstInputRef}
                      onActiveSuccess={handleAuthSuccess}
                      onPendingClose={handleClose}
                      onSwitchToLogin={() => switchTab('login')}
                      onSubmittingChange={setIsSubmitting}
                    />
                  )}
                </motion.div>
              </AnimatePresence>

              <div className="rbac-modal__consult-note">
                <span>Bạn muốn nhận lộ trình khóa học trước khi tạo tài khoản?</span>
                <button
                  type="button"
                  className="rbac-link-btn"
                  onClick={handleJumpToConsultation}
                  disabled={isSubmitting}
                >
                  Đăng ký tư vấn khóa học
                </button>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
