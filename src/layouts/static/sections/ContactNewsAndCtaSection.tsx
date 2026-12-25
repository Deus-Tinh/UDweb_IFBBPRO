import { useState } from 'react';
import type { FormEvent } from 'react';
import {
  ArrowRight,
  BellSimple,
  CalendarBlank,
  CheckCircle,
  EnvelopeSimple,
  MapPin,
  PhoneCall,
} from '@phosphor-icons/react';
import { AnimatePresence, motion } from 'motion/react';
import { FEATURED_ANNOUNCEMENTS, QUICK_CONTACT_CARDS } from '@/layouts/static/data/portalData';
import { ScrollReveal, SHADCN_EASE, StaggerGrid, StaggerItem } from '@/shared/components';

interface ConsultationFormState {
  fullName: string;
  phone: string;
  email: string;
  targetProgram: string;
  note: string;
}

const INITIAL_FORM: ConsultationFormState = {
  fullName: '',
  phone: '',
  email: '',
  targetProgram: 'IELTS Academic',
  note: '',
};

const CONTACT_ICONS = [PhoneCall, EnvelopeSimple, MapPin, BellSimple] as const;

export function ContactNewsAndCtaSection() {
  const [form, setForm] = useState<ConsultationFormState>(INITIAL_FORM);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submittedName, setSubmittedName] = useState<string | null>(null);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!form.fullName.trim() || !form.phone.trim()) {
      setErrorMessage('Vui lòng nhập đầy đủ Họ tên và Số điện thoại để trung tâm liên hệ.');
      setSubmittedName(null);
      return;
    }
    if (!/^[0-9+\s.-]{9,15}$/.test(form.phone.trim())) {
      setErrorMessage('Số điện thoại chưa đúng định dạng (9 - 15 ký tự số).');
      setSubmittedName(null);
      return;
    }
    setErrorMessage(null);
    setSubmittedName(form.fullName.trim());
    setForm(INITIAL_FORM);
  };

  return (
    <>
      {/* 4 thẻ liên hệ nhanh */}
      <section id="quick-contact" className="portal-section">
        <div className="portal-container">
          <ScrollReveal className="portal-section__bar">
            <h2 className="portal-section__title">Liên hệ nhanh với IFBBPRO</h2>
          </ScrollReveal>

          <StaggerGrid className="portal-quick-contact__grid">
            {QUICK_CONTACT_CARDS.map((card, index) => {
              const IconComponent = CONTACT_ICONS[index] ?? PhoneCall;
              return (
                <StaggerItem key={card.id}>
                  <article className="portal-contact-card">
                    <span className="portal-contact-card__icon" aria-hidden="true">
                      <IconComponent size={22} weight="bold" />
                    </span>
                    <h3 className="portal-contact-card__title">{card.title}</h3>
                    <strong className="portal-contact-card__value">{card.value}</strong>
                    <p className="portal-contact-card__desc">{card.description}</p>
                    <a href={card.href} className="portal-btn portal-btn--primary portal-btn--full">
                      <span>{card.actionLabel}</span>
                      <ArrowRight size={14} weight="bold" aria-hidden="true" />
                    </a>
                  </article>
                </StaggerItem>
              );
            })}
          </StaggerGrid>
        </div>
      </section>

      {/* Thông báo & tin tức nổi bật */}
      <section id="featured-news" className="portal-section portal-section--tinted">
        <div className="portal-container">
          <ScrollReveal className="portal-section__bar">
            <div>
              <h2 className="portal-section__title">Thông báo &amp; tin tức học vụ nổi bật</h2>
              <p className="portal-section__desc">
                Khớp cấu trúc bảng <code>announcements</code> để kết nối trực tiếp API Backend MySQL
                XAMPP.
              </p>
            </div>
            <a href="#consultation-register" className="portal-btn portal-btn--outline">
              <span>Nhận thông báo qua email</span>
              <ArrowRight size={15} weight="bold" aria-hidden="true" />
            </a>
          </ScrollReveal>

          <StaggerGrid className="portal-news__grid">
            {FEATURED_ANNOUNCEMENTS.map((news) => (
              <StaggerItem key={news.id}>
                <article className="portal-news-card">
                  <div className="portal-news-card__media">
                    <img src={news.thumbnailUrl} alt={news.title} />
                    <span className="portal-news-card__cat">{news.categoryLabel}</span>
                  </div>
                  <div className="portal-news-card__body">
                    <span className="portal-news-card__date">
                      <CalendarBlank size={14} weight="bold" aria-hidden="true" />{' '}
                      {news.publishedAt}
                    </span>
                    <h3 className="portal-news-card__title">{news.title}</h3>
                    <p className="portal-news-card__desc">{news.excerpt}</p>
                    <a href="#consultation-register" className="portal-inline-link">
                      <span>Đọc chi tiết</span>
                      <ArrowRight size={14} weight="bold" aria-hidden="true" />
                    </a>
                  </div>
                </article>
              </StaggerItem>
            ))}
          </StaggerGrid>
        </div>
      </section>

      {/* Khối đăng ký tư vấn miễn phí (khớp bảng consultation_requests) */}
      <section id="consultation-register" className="portal-section">
        <div className="portal-container">
          <ScrollReveal>
            <div className="portal-consult-box">
              <div className="portal-consult-box__info">
                <span className="portal-consult-box__tag">
                  MIỄN PHÍ TƯ VẤN &amp; KIỂM TRA ĐẦU VÀO
                </span>
                <h2 className="portal-consult-box__title">
                  Đăng ký tư vấn lộ trình học ngoại ngữ tại IFBBPRO
                </h2>
                <p className="portal-consult-box__desc">
                  Điền thông tin để bộ phận tuyển sinh sắp xếp ca kiểm tra trình độ phù hợp và gửi
                  lịch khai giảng kèm chính sách học phí chi tiết.
                </p>

                <ul className="portal-consult-box__benefits">
                  <li>
                    <CheckCircle size={18} weight="fill" aria-hidden="true" />
                    <span>Kiểm tra đầu vào 4 kỹ năng hoàn toàn miễn phí</span>
                  </li>
                  <li>
                    <CheckCircle size={18} weight="fill" aria-hidden="true" />
                    <span>Tư vấn lộ trình rõ số buổi, mục tiêu và mức ưu đãi áp dụng</span>
                  </li>
                  <li>
                    <CheckCircle size={18} weight="fill" aria-hidden="true" />
                    <span>Phản hồi trong vòng 24 giờ làm việc qua điện thoại hoặc email</span>
                  </li>
                </ul>
              </div>

              <form className="portal-consult-form" onSubmit={handleSubmit} noValidate>
                <div className="portal-field">
                  <label htmlFor="consult-fullname">Họ và tên *</label>
                  <input
                    id="consult-fullname"
                    type="text"
                    value={form.fullName}
                    onChange={(e) => setForm((prev) => ({ ...prev, fullName: e.target.value }))}
                    placeholder="Nguyễn Văn An"
                    required
                  />
                </div>

                <div className="portal-field-row">
                  <div className="portal-field">
                    <label htmlFor="consult-phone">Số điện thoại *</label>
                    <input
                      id="consult-phone"
                      type="tel"
                      value={form.phone}
                      onChange={(e) => setForm((prev) => ({ ...prev, phone: e.target.value }))}
                      placeholder="0901 234 567"
                      required
                    />
                  </div>
                  <div className="portal-field">
                    <label htmlFor="consult-email">Email</label>
                    <input
                      id="consult-email"
                      type="email"
                      value={form.email}
                      onChange={(e) => setForm((prev) => ({ ...prev, email: e.target.value }))}
                      placeholder="nguyenvanan@email.com"
                    />
                  </div>
                </div>

                <div className="portal-field">
                  <label htmlFor="consult-program">Chương trình quan tâm</label>
                  <select
                    id="consult-program"
                    value={form.targetProgram}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, targetProgram: e.target.value }))
                    }
                  >
                    <option value="IELTS Academic">IELTS Academic (4.5 -&gt; 7.5+)</option>
                    <option value="TOEIC 4 Kỹ Năng">TOEIC 2 &amp; 4 Kỹ Năng</option>
                    <option value="Tiếng Anh Giao Tiếp">Tiếng Anh Giao Tiếp Ứng Dụng</option>
                    <option value="Tiếng Nhật JLPT">Tiếng Nhật JLPT N5 - N3</option>
                    <option value="Tiếng Hàn TOPIK">Tiếng Hàn TOPIK I - II</option>
                    <option value="Tiếng Trung HSK">Tiếng Trung Thương Mại HSK</option>
                  </select>
                </div>

                <div className="portal-field">
                  <label htmlFor="consult-note">Mục tiêu &amp; khung giờ mong muốn</label>
                  <textarea
                    id="consult-note"
                    rows={3}
                    value={form.note}
                    onChange={(e) => setForm((prev) => ({ ...prev, note: e.target.value }))}
                    placeholder="Ví dụ: Cần đạt TOEIC 650+ trong 3 tháng, rảnh ca tối 2-4-6."
                  />
                </div>

                <AnimatePresence mode="wait">
                  {errorMessage && (
                    <motion.p
                      key="consult-error"
                      className="portal-form-msg portal-form-msg--error"
                      role="alert"
                      initial={{ opacity: 0, y: -6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -4 }}
                      transition={{ duration: 0.22, ease: SHADCN_EASE }}
                    >
                      {errorMessage}
                    </motion.p>
                  )}
                  {submittedName && (
                    <motion.p
                      key="consult-success"
                      className="portal-form-msg portal-form-msg--success"
                      role="status"
                      initial={{ opacity: 0, y: -6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -4 }}
                      transition={{ duration: 0.22, ease: SHADCN_EASE }}
                    >
                      Đã ghi nhận yêu cầu tư vấn của {submittedName} (dữ liệu giao diện tĩnh, sẵn
                      sàng nối bảng consultation_requests trên MySQL XAMPP).
                    </motion.p>
                  )}
                </AnimatePresence>

                <button type="submit" className="portal-btn portal-btn--white portal-btn--full">
                  <span>Đăng ký tư vấn ngay</span>
                  <ArrowRight size={15} weight="bold" aria-hidden="true" />
                </button>
              </form>
            </div>
          </ScrollReveal>
        </div>
      </section>
    </>
  );
}
