import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { ArrowRight, CaretDown, List, PhoneCall, X } from '@phosphor-icons/react';
import { Link, useLocation } from 'react-router-dom';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { BRAND_CONTACT, PORTAL_NAV_ITEMS } from '@/layouts/static/data/portalData';
import { ROUTES } from '@/shared/constants';

export interface StaticHeaderProps {
  headerActions?: ReactNode;
  renderMobileActions?: (closeMobileMenu: () => void) => ReactNode;
}

interface MobileQuickLink {
  label: string;
  href: string;
  navId?: string;
}

const MOBILE_QUICK_LINKS: readonly MobileQuickLink[] = [
  { label: 'Trang chủ', href: ROUTES.HOME },
  { label: 'Lịch thi', href: ROUTES.EXAMS, navId: 'exams' },
  { label: 'Khóa học', href: ROUTES.COURSES, navId: 'courses' },
  { label: 'Tài liệu', href: ROUTES.DOCUMENTS },
];

function isRouteActive(pathname: string, href: string): boolean {
  if (href === '/') {
    return pathname === '/';
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function StaticHeader({ headerActions, renderMobileActions }: StaticHeaderProps) {
  const { pathname, search } = useLocation();
  const routeKey = `${pathname}${search}`;
  const headerRef = useRef<HTMLElement>(null);

  const [prevRouteKey, setPrevRouteKey] = useState(routeKey);
  const [openMegaId, setOpenMegaId] = useState<string | null>(null);
  const [megaOpenedByClick, setMegaOpenedByClick] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [openDrawerGroupId, setOpenDrawerGroupId] = useState<string | null>(null);

  // Close menus cleanly when route changes (including browser back/forward)
  if (prevRouteKey !== routeKey) {
    setPrevRouteKey(routeKey);
    setOpenMegaId(null);
    setMegaOpenedByClick(false);
    setMobileMenuOpen(false);
    setOpenDrawerGroupId(null);
  }

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpenMegaId(null);
        setMegaOpenedByClick(false);
        setMobileMenuOpen(false);
        setOpenDrawerGroupId(null);
      }
    };

    const handleMouseDown = (event: MouseEvent) => {
      const target = event.target;
      if (headerRef.current && target instanceof Node && !headerRef.current.contains(target)) {
        setOpenMegaId(null);
        setMegaOpenedByClick(false);
        setMobileMenuOpen(false);
        setOpenDrawerGroupId(null);
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    document.addEventListener('mousedown', handleMouseDown);
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('mousedown', handleMouseDown);
    };
  }, []);

  const activeMegaNav = PORTAL_NAV_ITEMS.find((item) => item.id === openMegaId && item.megaItems);

  const closeMegaMenu = () => {
    setOpenMegaId(null);
    setMegaOpenedByClick(false);
  };

  const closeMobileMenu = () => {
    setMobileMenuOpen(false);
    setOpenDrawerGroupId(null);
  };

  const closeAllMenus = () => {
    closeMegaMenu();
    closeMobileMenu();
  };

  const handleDesktopMegaClick = (itemId: string) => {
    if (openMegaId === itemId && megaOpenedByClick) {
      closeMegaMenu();
      return;
    }
    setMobileMenuOpen(false);
    setOpenDrawerGroupId(null);
    setOpenMegaId(itemId);
    setMegaOpenedByClick(true);
  };

  const handleQuickbarMegaClick = (itemId: string) => {
    setMobileMenuOpen(false);
    setOpenDrawerGroupId(null);
    if (openMegaId === itemId) {
      closeMegaMenu();
      return;
    }
    setOpenMegaId(itemId);
    setMegaOpenedByClick(true);
  };

  const handleHeaderMouseLeave = () => {
    if (!megaOpenedByClick) {
      setOpenMegaId(null);
    }
  };

  return (
    <header ref={headerRef} className="portal-header" onMouseLeave={handleHeaderMouseLeave}>
      <div className="portal-container portal-header__inner">
        <button
          type="button"
          className="portal-mobile-toggle"
          onClick={() => {
            closeMegaMenu();
            setMobileMenuOpen((prev) => {
              if (prev) setOpenDrawerGroupId(null);
              return !prev;
            });
          }}
          aria-expanded={mobileMenuOpen}
          aria-label="Mở menu điều hướng"
        >
          {mobileMenuOpen ? <X size={20} weight="bold" /> : <List size={20} weight="bold" />}
        </button>

        <Link
          to={ROUTES.HOME}
          className="portal-brand"
          aria-label={BRAND_CONTACT.brandFull}
          onClick={closeAllMenus}
        >
          <span className="portal-brand__mark" aria-hidden="true">
            IF
          </span>
          <span className="portal-brand__text">
            <span className="portal-brand__sub">{BRAND_CONTACT.subBrand}</span>
            <span className="portal-brand__name">{BRAND_CONTACT.brandFull}</span>
          </span>
        </Link>

        <nav className="portal-nav" aria-label="Điều hướng chính">
          {PORTAL_NAV_ITEMS.map((item) => {
            const hasMega = Boolean(item.megaItems?.length);
            const isOpen = openMegaId === item.id;
            const isCurrent = isRouteActive(pathname, item.href);
            return (
              <div
                key={item.id}
                className="portal-nav__item"
                onMouseEnter={() => {
                  if (!megaOpenedByClick) {
                    setOpenMegaId(hasMega ? item.id : null);
                  }
                }}
              >
                {hasMega ? (
                  <button
                    type="button"
                    className={`portal-nav__link pp-nav-trigger${isOpen || isCurrent ? ' is-active' : ''}`}
                    aria-expanded={isOpen}
                    aria-haspopup="true"
                    aria-current={isCurrent ? 'page' : undefined}
                    onFocus={() => {
                      if (!megaOpenedByClick) {
                        setOpenMegaId(item.id);
                      }
                    }}
                    onClick={() => handleDesktopMegaClick(item.id)}
                  >
                    <span>{item.label}</span>
                    <CaretDown
                      size={13}
                      weight="bold"
                      className={isOpen ? 'pp-caret is-open' : 'pp-caret'}
                      aria-hidden="true"
                    />
                  </button>
                ) : (
                  <PortalSmartLink
                    href={item.href}
                    className={`portal-nav__link${isCurrent ? ' is-active' : ''}`}
                    aria-current={isCurrent ? 'page' : undefined}
                    onFocus={() => {
                      if (!megaOpenedByClick) {
                        setOpenMegaId(null);
                      }
                    }}
                    onClick={closeAllMenus}
                  >
                    <span>{item.label}</span>
                  </PortalSmartLink>
                )}
              </div>
            );
          })}
        </nav>

        <div className="portal-header__actions">
          {headerActions ?? (
            <>
              <Link
                to={`${ROUTES.HOME}?auth=login`}
                className="portal-btn portal-btn--outline portal-btn--compact"
              >
                Đăng nhập
              </Link>
              <Link
                to={`${ROUTES.HOME}?auth=register`}
                className="portal-btn portal-btn--primary portal-btn--compact"
              >
                Đăng ký
              </Link>
            </>
          )}
        </div>

        <a
          href={BRAND_CONTACT.hotlineHref}
          className="portal-mobile-call"
          aria-label={`Gọi hotline ${BRAND_CONTACT.hotline}`}
        >
          <PhoneCall size={19} weight="bold" />
        </a>
      </div>

      {/* Thanh truy cập nhanh trên mobile/tablet */}
      <div className="portal-mobile-quickbar">
        {MOBILE_QUICK_LINKS.map((link) => {
          const isCurrent = isRouteActive(pathname, link.href);
          const megaTarget = link.navId
            ? PORTAL_NAV_ITEMS.find((item) => item.id === link.navId && item.megaItems?.length)
            : undefined;

          if (megaTarget) {
            const isOpen = openMegaId === megaTarget.id;
            return (
              <button
                key={link.href}
                type="button"
                className={`portal-mobile-quickbar__item pp-quickbar-trigger${isCurrent ? ' is-primary' : ''}${isOpen ? ' is-open' : ''}`}
                aria-expanded={isOpen}
                aria-haspopup="true"
                onClick={() => handleQuickbarMegaClick(megaTarget.id)}
              >
                <span>{link.label}</span>
                <CaretDown
                  size={12}
                  weight="bold"
                  className={isOpen ? 'pp-caret is-open' : 'pp-caret'}
                  aria-hidden="true"
                />
              </button>
            );
          }

          return (
            <PortalSmartLink
              key={link.href}
              href={link.href}
              className={`portal-mobile-quickbar__item${isCurrent ? ' is-primary' : ''}`}
              aria-current={isCurrent ? 'page' : undefined}
              onClick={closeAllMenus}
            >
              {link.label}
            </PortalSmartLink>
          );
        })}
      </div>

      {/* Mega-Menu Dropdown 0px phẳng */}
      {activeMegaNav && activeMegaNav.megaItems && (
        <div className="portal-mega" role="region" aria-label={activeMegaNav.megaTitle}>
          <div className="portal-container portal-mega__inner">
            <div className="portal-mega__head">
              <div>
                <h2 className="portal-mega__title">{activeMegaNav.megaTitle}</h2>
                {activeMegaNav.megaSubtitle && (
                  <p className="portal-mega__subtitle">{activeMegaNav.megaSubtitle}</p>
                )}
              </div>
              <div className="portal-mega__head-actions">
                {activeMegaNav.megaAllHref && (
                  <PortalSmartLink
                    href={activeMegaNav.megaAllHref}
                    className="portal-mega__all"
                    onClick={closeAllMenus}
                  >
                    <span>XEM TẤT CẢ</span>
                    <ArrowRight size={15} weight="bold" aria-hidden="true" />
                  </PortalSmartLink>
                )}
                <button
                  type="button"
                  className="pp-mega-close"
                  onClick={closeMegaMenu}
                  aria-label="Đóng menu con"
                >
                  <X size={16} weight="bold" aria-hidden="true" />
                </button>
              </div>
            </div>

            <div className="portal-mega__grid">
              {activeMegaNav.megaItems.map((card) => (
                <PortalSmartLink
                  key={card.id}
                  href={card.href}
                  className="portal-mega__card"
                  onClick={closeAllMenus}
                >
                  <span className="portal-mega__code">{card.code}</span>
                  <strong className="portal-mega__card-title">{card.title}</strong>
                  <span className="portal-mega__card-desc">{card.description}</span>
                </PortalSmartLink>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <nav className="portal-mobile-drawer" aria-label="Menu di động">
          <div className="portal-container portal-mobile-drawer__inner">
            {PORTAL_NAV_ITEMS.map((item) => {
              const isCurrent = isRouteActive(pathname, item.href);
              const hasMega = Boolean(item.megaItems?.length);

              if (hasMega && item.megaItems) {
                const isGroupOpen = openDrawerGroupId === item.id;
                return (
                  <div key={item.id} className="pp-drawer-group">
                    <button
                      type="button"
                      className={`portal-mobile-drawer__link pp-drawer-trigger${isCurrent ? ' is-route-active' : ''}${isGroupOpen ? ' is-open' : ''}`}
                      aria-expanded={isGroupOpen}
                      onClick={() =>
                        setOpenDrawerGroupId((prev) => (prev === item.id ? null : item.id))
                      }
                    >
                      <span>{item.label}</span>
                      <CaretDown
                        size={15}
                        weight="bold"
                        className={isGroupOpen ? 'pp-caret is-open' : 'pp-caret'}
                        aria-hidden="true"
                      />
                    </button>

                    {isGroupOpen && (
                      <div className="pp-drawer-sublist">
                        <PortalSmartLink
                          href={item.megaAllHref ?? item.href}
                          className="pp-drawer-sublink pp-drawer-sublink--all"
                          onClick={closeAllMenus}
                        >
                          <span>Xem tất cả {item.label}</span>
                          <ArrowRight size={14} weight="bold" aria-hidden="true" />
                        </PortalSmartLink>
                        {item.megaItems.map((card) => (
                          <PortalSmartLink
                            key={card.id}
                            href={card.href}
                            className="pp-drawer-sublink"
                            onClick={closeAllMenus}
                          >
                            <span className="pp-drawer-subcode">{card.code}</span>
                            <span>{card.title}</span>
                          </PortalSmartLink>
                        ))}
                      </div>
                    )}
                  </div>
                );
              }

              return (
                <PortalSmartLink
                  key={item.id}
                  href={item.href}
                  className={`portal-mobile-drawer__link${isCurrent ? ' is-route-active' : ''}`}
                  aria-current={isCurrent ? 'page' : undefined}
                  onClick={closeAllMenus}
                >
                  <span>{item.label}</span>
                  <ArrowRight size={15} weight="bold" aria-hidden="true" />
                </PortalSmartLink>
              );
            })}
            {renderMobileActions ? (
              renderMobileActions(closeMobileMenu)
            ) : (
              <div className="portal-mobile-drawer__cta">
                <Link
                  to={`${ROUTES.HOME}?auth=login`}
                  className="portal-btn portal-btn--outline"
                  onClick={closeMobileMenu}
                >
                  Đăng nhập
                </Link>
                <Link
                  to={`${ROUTES.HOME}?auth=register`}
                  className="portal-btn portal-btn--primary"
                  onClick={closeMobileMenu}
                >
                  Đăng ký
                </Link>
              </div>
            )}
          </div>
        </nav>
      )}
    </header>
  );
}
