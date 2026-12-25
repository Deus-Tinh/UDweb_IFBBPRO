import { useState } from 'react';
import type { ReactNode } from 'react';
import { CaretDoubleLeft, CaretDoubleRight, List, SignOut, X } from '@phosphor-icons/react';
import { AnimatePresence, motion } from 'motion/react';
import { Link } from 'react-router-dom';
import { ScrollProgressBar, SHADCN_EASE } from '@/shared/components';
import '@/styles/role-portal.css';

export interface RolePortalNavItem {
  id: string;
  label: string;
  icon: ReactNode;
  badge?: string | number;
  badgeTone?: 'default' | 'hot';
  href?: string;
}

export interface RolePortalSwitchLink {
  label: string;
  to: string;
  active?: boolean;
}

export interface RolePortalShellProps {
  portalGroupLabel: string;
  portalSubtitle: string;
  roleBadgeLabel: string;
  roleBadgeTone?: 'blue' | 'navy';
  avatarTone: 'student' | 'teacher' | 'staff' | 'admin';
  userName: string;
  userRoleLabel: string;
  activeSection: string;
  activeSectionTitle: string;
  navItems: RolePortalNavItem[];
  onSelectSection: (sectionId: string) => void;
  onOpenProfile?: () => void;
  switchLinks?: RolePortalSwitchLink[];
  homeHref: string;
  onLogout: () => void;
  children: ReactNode;
}

function getInitials(fullName: string): string {
  const cleaned = fullName.replace(/\([^)]*\)/g, ' ').trim();
  const parts = cleaned
    .split(/\s+/)
    .map((p) => p.replace(/[^\p{L}\p{N}]/gu, ''))
    .filter((p) => p.length > 0 && !p.endsWith('.'));
  if (parts.length === 0) return 'IF';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[parts.length - 2][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function RolePortalShell({
  portalGroupLabel,
  portalSubtitle,
  roleBadgeLabel,
  roleBadgeTone = 'blue',
  avatarTone,
  userName,
  userRoleLabel,
  activeSection,
  activeSectionTitle,
  navItems,
  onSelectSection,
  onOpenProfile,
  switchLinks = [],
  homeHref,
  onLogout,
  children,
}: RolePortalShellProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const initials = getInitials(userName);

  const handleSelect = (id: string) => {
    setMobileOpen(false);
    onSelectSection(id);
  };

  return (
    <div className="rp-shell">
      <ScrollProgressBar />
      <div
        className={`rp-backdrop${mobileOpen ? ' is-visible' : ''}`}
        onClick={() => setMobileOpen(false)}
        aria-hidden="true"
      />

      <aside
        className={`rp-sidebar${collapsed ? ' is-collapsed' : ''}${mobileOpen ? ' is-mobile-open' : ''}`}
        aria-label={`Điều hướng ${portalGroupLabel}`}
      >
        <div className="rp-sidebar__brand">
          <img src="/favicon.svg" width="40" height="40" alt="" />
          <div className="rp-brand-text">
            <strong>IFBBPRO CENTER</strong>
            <span>Trung tâm Ngoại ngữ</span>
          </div>
        </div>

        <div className="rp-sidebar__collapse-wrap">
          <button
            type="button"
            className="rp-collapse-btn"
            onClick={() => setCollapsed((prev) => !prev)}
            title={collapsed ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'}
          >
            {collapsed ? (
              <CaretDoubleRight size={15} weight="bold" aria-hidden="true" />
            ) : (
              <>
                <CaretDoubleLeft size={15} weight="bold" aria-hidden="true" />
                <span className="rp-collapse-label">Thu gọn</span>
              </>
            )}
          </button>
        </div>

        <div className="rp-identity-wrap">
          <div className="rp-identity-card">
            <div className={`rp-avatar rp-avatar--${avatarTone}`} aria-hidden="true">
              {initials}
            </div>
            <div className="rp-identity-meta">
              <strong>{userName}</strong>
              <span>{portalSubtitle}</span>
            </div>
          </div>
        </div>

        <div className="rp-nav-group-label">{portalGroupLabel}</div>

        <nav className="rp-nav" aria-label="Danh mục chức năng">
          {navItems.map((item) => {
            const isActive = item.id === activeSection && !item.href;
            const content = (
              <>
                <span className="rp-nav-item__main">
                  <span className="rp-nav-item__icon" aria-hidden="true">
                    {item.icon}
                  </span>
                  <span className="rp-nav-item__label">{item.label}</span>
                </span>
                {item.badge !== undefined && (
                  <span
                    className={`rp-nav-badge${item.badgeTone === 'hot' ? ' rp-nav-badge--hot' : ''}`}
                  >
                    {item.badge}
                  </span>
                )}
              </>
            );

            if (item.href) {
              return (
                <Link
                  key={item.id}
                  to={item.href}
                  className="rp-nav-item"
                  title={item.label}
                  onClick={() => setMobileOpen(false)}
                >
                  {content}
                </Link>
              );
            }

            return (
              <button
                key={item.id}
                type="button"
                className={`rp-nav-item${isActive ? ' is-active' : ''}`}
                aria-current={isActive ? 'page' : undefined}
                title={item.label}
                onClick={() => handleSelect(item.id)}
              >
                {content}
              </button>
            );
          })}
        </nav>

        <div className="rp-sidebar__footer">
          <div className="rp-sidebar__status-row">
            <span>Trạng thái tài khoản</span>
            <span className="rp-status rp-status--ok">ACTIVE</span>
          </div>
        </div>
      </aside>

      <div className="rp-body">
        <header className="rp-topbar">
          <div className="rp-topbar__left">
            <button
              type="button"
              className="rp-mobile-menu-btn"
              onClick={() => setMobileOpen((prev) => !prev)}
              aria-label={mobileOpen ? 'Đóng menu' : 'Mở menu'}
            >
              {mobileOpen ? (
                <X size={18} weight="bold" aria-hidden="true" />
              ) : (
                <List size={18} weight="bold" aria-hidden="true" />
              )}
            </button>
            <h1 className="rp-topbar__title" title={activeSectionTitle}>
              {activeSectionTitle}
            </h1>
            <span
              className={`rp-role-badge${roleBadgeTone === 'navy' ? ' rp-role-badge--navy' : ''}`}
            >
              {roleBadgeLabel}
            </span>
          </div>

          <div className="rp-topbar__right">
            {switchLinks.length > 0 && (
              <div className="rp-switcher" aria-label="Chuyển không gian làm việc">
                {switchLinks.map((sw) => (
                  <Link
                    key={sw.to}
                    to={sw.to}
                    className={`rp-switcher__link${sw.active ? ' is-active' : ''}`}
                  >
                    {sw.label}
                  </Link>
                ))}
              </div>
            )}

            <button
              type="button"
              className="rp-user-btn"
              onClick={() => (onOpenProfile ? onOpenProfile() : handleSelect('profile'))}
              title={`${userName} — Xem hồ sơ cá nhân`}
            >
              <div className="rp-user-btn__text">
                <strong>{userName}</strong>
                <span>{userRoleLabel}</span>
              </div>
              <div className={`rp-avatar rp-avatar--sm rp-avatar--${avatarTone}`}>{initials}</div>
            </button>

            <Link to={homeHref} className="rp-btn rp-btn--outline rp-btn--sm">
              Cổng thông tin
            </Link>
            <button type="button" className="rp-btn rp-btn--danger rp-btn--sm" onClick={onLogout}>
              <SignOut size={14} weight="bold" aria-hidden="true" />
              <span>Đăng xuất</span>
            </button>
          </div>
        </header>

        <main className="rp-content">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={activeSection}
              className="rp-content__stage"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.18, ease: SHADCN_EASE }}
            >
              {children}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
