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
import { AnimatePresence, motion } from 'motion/react';
import { BRAND_CONTACT } from '@/layouts/static/data/portalData';
import { ScrollReveal, SHADCN_EASE } from '@/shared/components';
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
        <ScrollReveal className="portal-footer__grid">
          <div className="portal-footer__col">
            <Link to={ROUTES.HOME} className="portal-footer__brand">
              <img
                src="/images/ifbbpro-logo.svg#inverse"
                width="258"
                height="80"
                alt={BRAND_CONTACT.brandFull}
              />
            </Link>
            <p className="portal-footer__desc">
              Đơn vị đào tạo ngoại ngữ thực hành và tổ chức đánh giá năng lực chuẩn hóa. Hệ thống
              quản lý học vụ đồng bộ sẵn sàng kết nối cơ sở dữ liệu MySQL trên XAMPP.
            </p>
            <div className="portal-footer__socials">
              <a href="#support-channels" aria-label="Facebook IFBBPRO">
                <FacebookLogo size={17} weight="bold" />
              </a>
              <a href="#consultation-register" aria-label="Hỗ trợ trực tuyến">
                <ChatCircleText size={17} weight="bold" />
              </a>
              <a href="#featured-news" aria-label="Cổng học vụ">
                <Globe size={17} weight="bold" />
              </a>
            </div>
          </div>

          <div className="portal-footer__col">
            <h3 className="portal-footer__heading">Liên kết nhanh</h3>
            <ul className="portal-footer__links">
              <li>
                <a href="#hero-portal">Trang chủ</a>
              </li>
              <li>
                <a href="#program-groups">Nhóm chương trình</a>
              </li>
              <li>
                <a href="#featured-courses">Khóa học đang tuyển sinh</a>
              </li>
              <li>
                <a href="#exam-schedules">Lịch thi đánh giá năng lực</a>
              </li>
              <li>
                <a href="#featured-news">Thông báo học vụ</a>
              </li>
            </ul>
          </div>

          <div className="portal-footer__col">
            <h3 className="portal-footer__heading">Thông tin hỗ trợ</h3>
            <ul className="portal-footer__links">
              <li>
                <a href="#about-center">Giới thiệu trung tâm</a>
              </li>
              <li>
                <a href="#tuition-promo">Chính sách ưu đãi học phí</a>
              </li>
              <li>
                <a href="#student-feedback">Phản hồi học viên</a>
              </li>
              <li>
                <a href="#support-channels">Kênh hỗ trợ học viên</a>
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
            <AnimatePresence mode="wait">
              {errorMessage && (
                <motion.p
                  key="footer-err"
                  className="portal-form-msg portal-form-msg--error"
                  role="alert"
                  initial={{ opacity: 0, y: -6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.2, ease: SHADCN_EASE }}
                >
                  {errorMessage}
                </motion.p>
              )}
              {submittedEmail && (
                <motion.p
                  key="footer-ok"
                  className="portal-form-msg portal-form-msg--success"
                  role="status"
                  initial={{ opacity: 0, y: -6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.2, ease: SHADCN_EASE }}
                >
                  Đã ghi nhận email {submittedEmail} (chế độ giao diện tĩnh).
                </motion.p>
              )}
            </AnimatePresence>
          </div>
        </ScrollReveal>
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
