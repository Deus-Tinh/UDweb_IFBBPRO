import { useEffect, useState } from 'react';
import {
  ChatCircleText,
  Clock,
  EnvelopeSimple,
  FacebookLogo,
  Globe,
  PhoneCall,
} from '@phosphor-icons/react';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { BRAND_CONTACT } from '@/layouts/static/data/portalData';
import { ROUTES } from '@/shared/constants';

function formatVietnameseNow(date: Date): string {
  return new Intl.DateTimeFormat('vi-VN', {
    weekday: 'long',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date);
}

export function StaticTopBar() {
  const [clockText, setClockText] = useState<string>(() => formatVietnameseNow(new Date()));

  useEffect(() => {
    const timer = window.setInterval(() => {
      setClockText(formatVietnameseNow(new Date()));
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div className="portal-topbar">
      <div className="portal-container portal-topbar__inner">
        <div className="portal-topbar__info">
          <a href={BRAND_CONTACT.hotlineHref} className="portal-topbar__item">
            <PhoneCall size={15} weight="bold" aria-hidden="true" />
            <span>{BRAND_CONTACT.hotline}</span>
          </a>
          <a href={`mailto:${BRAND_CONTACT.email}`} className="portal-topbar__item">
            <EnvelopeSimple size={15} weight="bold" aria-hidden="true" />
            <span>{BRAND_CONTACT.email}</span>
          </a>
          <span className="portal-topbar__item portal-topbar__clock">
            <Clock size={15} weight="bold" aria-hidden="true" />
            <span>{clockText}</span>
          </span>
        </div>

        <div className="portal-topbar__social">
          <span className="portal-topbar__social-label">Kết nối</span>
          <PortalSmartLink
            href={ROUTES.SUPPORT}
            className="portal-topbar__icon-link"
            aria-label="Kênh cộng đồng IFBBPRO"
          >
            <FacebookLogo size={16} weight="bold" aria-hidden="true" />
          </PortalSmartLink>
          <PortalSmartLink
            href={`${ROUTES.CONTACT}#consultation-form`}
            className="portal-topbar__icon-link"
            aria-label="Tư vấn trực tuyến IFBBPRO"
          >
            <ChatCircleText size={16} weight="bold" aria-hidden="true" />
          </PortalSmartLink>
          <PortalSmartLink
            href={ROUTES.NEWS}
            className="portal-topbar__icon-link"
            aria-label="Cổng thông tin học vụ"
          >
            <Globe size={16} weight="bold" aria-hidden="true" />
          </PortalSmartLink>
        </div>
      </div>
    </div>
  );
}
