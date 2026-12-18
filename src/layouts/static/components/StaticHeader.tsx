import { useState } from 'react';
import type { ReactNode } from 'react';
import { ArrowRight, CaretDown, List, PhoneCall, X } from '@phosphor-icons/react';
import { Link } from 'react-router-dom';
import { BRAND_CONTACT, PORTAL_NAV_ITEMS } from '@/layouts/static/data/portalData';
import { ROUTES } from '@/shared/constants';

export interface StaticHeaderProps {
  headerActions?: ReactNode;
  renderMobileActions?: (closeMobileMenu: () => void) => ReactNode;
}

export function StaticHeader({ headerActions, renderMobileActions }: StaticHeaderProps) {
  const [openMegaId, setOpenMegaId] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const activeMegaNav = PORTAL_NAV_ITEMS.find((item) => item.id === openMegaId && item.megaItems);
  const closeMobileMenu = () => setMobileMenuOpen(false);

  return (
    <header className="portal-header" onMouseLeave={() => setOpenMegaId(null)}>
      <div className="portal-container portal-header__inner">
        <button
          type="button"
          className="portal-mobile-toggle"
          onClick={() => setMobileMenuOpen((prev) => !prev)}
          aria-expanded={mobileMenuOpen}
          aria-label="Mở menu điều hướng"
        >
          {mobileMenuOpen ? <X size={20} weight="bold" /> : <List size={20} weight="bold" />}
        </button>

        <Link to={ROUTES.HOME} className="portal-brand" aria-label={BRAND_CONTACT.brandFull}>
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
            return (
              <div
                key={item.id}
                className="portal-nav__item"
                onMouseEnter={() => setOpenMegaId(hasMega ? item.id : null)}
              >
                <a
                  href={item.href}
                  className={`portal-nav__link${isOpen ? ' is-active' : ''}`}
                  onFocus={() => setOpenMegaId(hasMega ? item.id : null)}
                  onClick={() => setOpenMegaId(null)}
                >
                  <span>{item.label}</span>
                  {hasMega && <CaretDown size={13} weight="bold" aria-hidden="true" />}
                </a>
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
        <a href="#hero-portal" className="portal-mobile-quickbar__item is-primary">
          Trang chủ
        </a>
        <a href="#exam-schedules" className="portal-mobile-quickbar__item">
          Kỳ thi
        </a>
        <a href="#featured-courses" className="portal-mobile-quickbar__item">
          Khóa học
        </a>
        <a href="#featured-news" className="portal-mobile-quickbar__item">
          Thông báo
        </a>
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
              {activeMegaNav.megaAllHref && (
                <a
                  href={activeMegaNav.megaAllHref}
                  className="portal-mega__all"
                  onClick={() => setOpenMegaId(null)}
                >
                  <span>XEM TẤT CẢ</span>
                  <ArrowRight size={15} weight="bold" aria-hidden="true" />
                </a>
              )}
            </div>

            <div className="portal-mega__grid">
              {activeMegaNav.megaItems.map((card) => (
                <a
                  key={card.id}
                  href={card.href}
                  className="portal-mega__card"
                  onClick={() => setOpenMegaId(null)}
                >
                  <span className="portal-mega__code">{card.code}</span>
                  <strong className="portal-mega__card-title">{card.title}</strong>
                  <span className="portal-mega__card-desc">{card.description}</span>
                </a>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <nav className="portal-mobile-drawer" aria-label="Menu di động">
          <div className="portal-container portal-mobile-drawer__inner">
            {PORTAL_NAV_ITEMS.map((item) => (
              <a
                key={item.id}
                href={item.href}
                className="portal-mobile-drawer__link"
                onClick={closeMobileMenu}
              >
                <span>{item.label}</span>
                <ArrowRight size={15} weight="bold" aria-hidden="true" />
              </a>
            ))}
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
