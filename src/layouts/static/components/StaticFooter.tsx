import { useState } from 'react';
import type { FormEvent } from 'react';
import {
  ArrowRight,
  ChatCircleText,
  EnvelopeSimple,
  FacebookLogo,
  Globe,
  MapPin,
  PhoneCall,
} from '@phosphor-icons/react';
import { Link } from 'react-router-dom';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { BRAND_CONTACT } from '@/layouts/static/data/portalData';
import { ROUTES } from '@/shared/constants';

export function StaticFooter() {
  const [email, setEmail] = useState('');
  const [submittedEmail, setSubmittedEmail] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = email.trim();
    if (!trimmed || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed)) {
      setErrorMessage('Vui lòng nhập địa chỉ email hợp lệ.');
      setSubmittedEmail(null);
      return;
    }
    setErrorMessage(null);
    setSubmittedEmail(trimmed);
    setEmail('');
  };

  return (
    <footer className="portal-footer">
      {/* Top 3-column contact strip */}
      <div className="portal-footer__strip">
        <div className="portal-container portal-footer__strip-grid">
          <div className="portal-footer__strip-item">
            <span className="portal-footer__strip-icon" aria-hidden="true">
              <PhoneCall size={20} weight="bold" />
            </span>
            <div>
              <span className="portal-footer__strip-label">Hotline tuyển sinh</span>
              <a href={BRAND_CONTACT.hotlineHref} className="portal-footer__strip-value">
                {BRAND_CONTACT.hotline}
              </a>
            </div>
          </div>

          <div className="portal-footer__strip-item">
            <span className="portal-footer__strip-icon" aria-hidden="true">
              <EnvelopeSimple size={20} weight="bold" />
            </span>
            <div>
              <span className="portal-footer__strip-label">Email phòng học vụ</span>
              <a href={`mailto:${BRAND_CONTACT.email}`} className="portal-footer__strip-value">
                {BRAND_CONTACT.email}
              </a>
            </div>
          </div>

          <div className="portal-footer__strip-item">
            <span className="portal-footer__strip-icon" aria-hidden="true">
              <MapPin size={20} weight="bold" />
            </span>
            <div>
              <span className="portal-footer__strip-label">Văn phòng ghi danh</span>
              <span className="portal-footer__strip-value">{BRAND_CONTACT.address}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Main 4-column footer panel */}
      <div className="portal-container portal-footer__body">
        <div className="portal-footer__grid">
          <div className="portal-footer__col">
            <div className="portal-footer__brand">
              <span className="portal-brand__mark" aria-hidden="true">
                IF
              </span>
              <div>
                <strong className="portal-footer__brand-name">{BRAND_CONTACT.brandFull}</strong>
                <span className="portal-footer__brand-sub">{BRAND_CONTACT.subBrand}</span>
              </div>
            </div>
            <p className="portal-footer__desc">
              Đơn vị đào tạo ngoại ngữ thực hành và tổ chức đánh giá năng lực chuẩn hóa. Hệ thống
              quản lý học vụ đồng bộ sẵn sàng kết nối cơ sở dữ liệu MySQL trên XAMPP.
            </p>
            <div className="portal-footer__socials">
              <PortalSmartLink href={ROUTES.SUPPORT} aria-label="Kênh hỗ trợ IFBBPRO">
                <FacebookLogo size={17} weight="bold" />
              </PortalSmartLink>
              <PortalSmartLink
                href={`${ROUTES.CONTACT}#consultation-form`}
                aria-label="Hỗ trợ trực tuyến"
              >
                <ChatCircleText size={17} weight="bold" />
              </PortalSmartLink>
              <PortalSmartLink href={ROUTES.NEWS} aria-label="Cổng học vụ">
                <Globe size={17} weight="bold" />
              </PortalSmartLink>
            </div>
          </div>

          <div className="portal-footer__col">
            <h3 className="portal-footer__heading">Liên kết nhanh</h3>
            <ul className="portal-footer__links">
              <li>
                <PortalSmartLink href={ROUTES.HOME}>Trang chủ</PortalSmartLink>
              </li>
              <li>
                <PortalSmartLink href={ROUTES.COURSES}>Khóa học đang tuyển sinh</PortalSmartLink>
              </li>
              <li>
                <PortalSmartLink href={ROUTES.EXAMS}>Lịch thi đánh giá năng lực</PortalSmartLink>
              </li>
              <li>
                <PortalSmartLink href={ROUTES.DOCUMENTS}>Tài liệu học tập</PortalSmartLink>
              </li>
              <li>
                <PortalSmartLink href={ROUTES.NEWS}>Thông báo học vụ</PortalSmartLink>
              </li>
            </ul>
          </div>

          <div className="portal-footer__col">
            <h3 className="portal-footer__heading">Thông tin hỗ trợ</h3>
            <ul className="portal-footer__links">
              <li>
                <PortalSmartLink href={ROUTES.ABOUT}>Giới thiệu trung tâm</PortalSmartLink>
              </li>
              <li>
                <PortalSmartLink href={`${ROUTES.NEWS}?category=uu_dai`}>
                  Chính sách ưu đãi học phí
                </PortalSmartLink>
              </li>
              <li>
                <PortalSmartLink href={ROUTES.SUPPORT}>Kênh hỗ trợ học viên</PortalSmartLink>
              </li>
              <li>
                <PortalSmartLink href={ROUTES.CONTACT}>Liên hệ &amp; tư vấn</PortalSmartLink>
              </li>
              <li>
                <Link to={ROUTES.ARCHITECTURE}>Bản đồ 11 module kỹ thuật</Link>
              </li>
            </ul>
          </div>

          <div className="portal-footer__col">
            <h3 className="portal-footer__heading">Nhận lịch khai giảng</h3>
            <p className="portal-footer__desc">
              Để lại email để nhận thông báo lịch mở lớp mới và đợt thi thử gần nhất từ phòng tuyển
              sinh.
            </p>
            <form className="portal-footer__form" onSubmit={handleSubmit} noValidate>
              <label htmlFor="footer-email-input" className="portal-sr-only">
                Địa chỉ email của bạn
              </label>
              <input
                id="footer-email-input"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="emailcuaban@domain.com"
                className="portal-footer__input"
              />
              <button type="submit" className="portal-btn portal-btn--primary portal-footer__btn">
                <span>Đăng ký nhận tin</span>
                <ArrowRight size={15} weight="bold" aria-hidden="true" />
              </button>
            </form>
            {errorMessage && (
              <p className="portal-form-msg portal-form-msg--error" role="alert">
                {errorMessage}
              </p>
            )}
            {submittedEmail && (
              <p className="portal-form-msg portal-form-msg--success" role="status">
                Đã ghi nhận email {submittedEmail} (chế độ giao diện tĩnh).
              </p>
            )}
          </div>
        </div>
      </div>

      <div className="portal-footer__bottom">
        <div className="portal-container portal-footer__bottom-inner">
          <span>Copyright © 2026 {BRAND_CONTACT.brandFull}.</span>
          <span>{BRAND_CONTACT.workingHours}</span>
        </div>
      </div>
    </footer>
  );
}
