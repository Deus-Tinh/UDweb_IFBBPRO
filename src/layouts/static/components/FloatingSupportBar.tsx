import { useEffect, useState } from 'react';
import {
  ArrowUp,
  ChatCenteredDots,
  EnvelopeSimple,
  Lifebuoy,
  PhoneCall,
  X,
} from '@phosphor-icons/react';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { BRAND_CONTACT } from '@/layouts/static/data/portalData';
import { ROUTES } from '@/shared/constants';

export function FloatingSupportBar() {
  const [panelOpen, setPanelOpen] = useState(false);
  const [showTop, setShowTop] = useState(false);

  useEffect(() => {
    const onScroll = () => {
      setShowTop(window.scrollY > 360);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const scrollToTop = () => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="portal-floating">
      {panelOpen && (
        <div className="portal-floating__panel" role="dialog" aria-label="Hỗ trợ nhanh IFBBPRO">
          <div className="portal-floating__panel-head">
            <strong>Hỗ trợ trực tuyến IFBBPRO</strong>
            <button
              type="button"
              className="portal-floating__close"
              onClick={() => setPanelOpen(false)}
              aria-label="Đóng hộp hỗ trợ"
            >
              <X size={16} weight="bold" />
            </button>
          </div>
          <div className="portal-floating__panel-body">
            <p>Cần tư vấn khóa học, lịch kiểm tra xếp lớp hoặc thông tin học phí?</p>
            <a href={BRAND_CONTACT.hotlineHref} className="portal-floating__action">
              <PhoneCall size={16} weight="bold" aria-hidden="true" />
              <span>Gọi {BRAND_CONTACT.hotline}</span>
            </a>
            <a href={`mailto:${BRAND_CONTACT.email}`} className="portal-floating__action">
              <EnvelopeSimple size={16} weight="bold" aria-hidden="true" />
              <span>{BRAND_CONTACT.email}</span>
            </a>
            <PortalSmartLink
              href={ROUTES.SUPPORT}
              className="portal-floating__action"
              onClick={() => setPanelOpen(false)}
            >
              <Lifebuoy size={16} weight="bold" aria-hidden="true" />
              <span>Trung tâm hỗ trợ học viên</span>
            </PortalSmartLink>
            <PortalSmartLink
              href={`${ROUTES.CONTACT}#consultation-form`}
              className="portal-btn portal-btn--primary portal-floating__cta"
              onClick={() => setPanelOpen(false)}
            >
              Đi tới biểu mẫu tư vấn
            </PortalSmartLink>
          </div>
        </div>
      )}

      <div className="portal-floating__buttons">
        <button
          type="button"
          className="portal-floating__btn portal-floating__btn--primary"
          onClick={() => setPanelOpen((prev) => !prev)}
          aria-expanded={panelOpen}
          aria-label="Mở kênh hỗ trợ nhanh"
        >
          {panelOpen ? <X size={20} weight="bold" /> : <ChatCenteredDots size={20} weight="bold" />}
        </button>

        {showTop && (
          <button
            type="button"
            className="portal-floating__btn portal-floating__btn--navy"
            onClick={scrollToTop}
            aria-label="Cuộn lên đầu trang"
          >
            <ArrowUp size={20} weight="bold" />
          </button>
        )}
      </div>
    </div>
  );
}
