import {
  ArrowLeft,
  ArrowRight,
  CalendarBlank,
  CheckCircle,
  Clock,
  CurrencyCircleDollar,
  EnvelopeSimple,
  MapPin,
  PhoneCall,
} from '@phosphor-icons/react';
import { useParams } from 'react-router-dom';
import { PortalBreadcrumb } from '@/layouts/static/components/PortalBreadcrumb';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { BRAND_CONTACT, formatVnd } from '@/layouts/static/data/portalData';
import type { ExamScheduleItem } from '@/layouts/static/data/portalData';
import { EXAM_STATUS_LABELS, PORTAL_EXAMS } from '@/layouts/static/data/portalPagesData';

function getExamStatusBadgeClass(status: ExamScheduleItem['registrationStatus']): string {
  if (status === 'open') {
    return 'portal-status-badge portal-status-badge--open';
  }
  if (status === 'closing_soon') {
    return 'portal-status-badge portal-status-badge--closing';
  }
  if (status === 'upcoming') {
    return 'portal-status-badge portal-status-badge--upcoming';
  }
  return 'portal-status-badge portal-status-badge--closed';
}

export function ExamDetailPortalView() {
  const { slug } = useParams<{ slug: string }>();
  const exam = PORTAL_EXAMS.find((item) => item.slug === slug);

  if (!exam) {
    return (
      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <PortalBreadcrumb
            tone="dark"
            items={[
              { label: 'Trang chủ', href: '/' },
              { label: 'Lịch thi', href: '/exams' },
              { label: 'Không tìm thấy kỳ thi' },
            ]}
          />
          <div className="pp-empty">
            <div className="pp-empty__icon" aria-hidden="true">
              <CalendarBlank size={28} weight="bold" />
            </div>
            <h1 className="pp-empty__title">Không tìm thấy thông tin kỳ thi</h1>
            <p className="pp-empty__desc">
              Đường dẫn kỳ thi bạn truy cập không tồn tại hoặc đã được cập nhật sang đợt khảo thí
              mới.
            </p>
            <PortalSmartLink href="/exams" className="portal-btn portal-btn--primary">
              <ArrowLeft size={15} weight="bold" aria-hidden="true" />
              <span>Quay lại danh sách lịch thi</span>
            </PortalSmartLink>
          </div>
        </div>
      </section>
    );
  }

  const badgeClass = getExamStatusBadgeClass(exam.registrationStatus);
  const otherExams = PORTAL_EXAMS.filter((item) => item.slug !== exam.slug).slice(0, 4);

  return (
    <>
      <section className="pp-detail-hero">
        <div className="portal-container">
          <PortalBreadcrumb
            tone="dark"
            items={[
              { label: 'Trang chủ', href: '/' },
              { label: 'Lịch thi', href: '/exams' },
              { label: exam.title },
            ]}
          />

          <div className="pp-detail-hero__grid">
            <div className="pp-detail-hero__content">
              <div className="pp-detail-hero__badges">
                <span className={badgeClass}>{EXAM_STATUS_LABELS[exam.registrationStatus]}</span>
                <span className="portal-mono-code">{exam.scheduleCode}</span>
                <span className="portal-mono-tag">{exam.examTypeTag}</span>
              </div>
              <h1 className="pp-detail-hero__title">{exam.title}</h1>
              <p className="portal-section__desc">{exam.summary}</p>
            </div>

            <div className="pp-detail-hero__media">
              <img src={exam.thumbnailUrl} alt={exam.title} />
            </div>
          </div>
        </div>
      </section>

      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="pp-detail-grid">
            <div className="pp-detail-main">
              <div className="pp-meta-grid">
                <div className="pp-meta-card">
                  <span>
                    <CalendarBlank size={15} weight="bold" aria-hidden="true" /> Ngày thi
                  </span>
                  <strong>{exam.eventDate}</strong>
                  <span>{exam.timeSlot}</span>
                </div>

                <div className="pp-meta-card">
                  <span>
                    <Clock size={15} weight="bold" aria-hidden="true" /> Hạn đăng ký
                  </span>
                  <strong>{exam.registrationDeadline}</strong>
                  <span>Trả điểm: {exam.resultRelease}</span>
                </div>

                <div className="pp-meta-card">
                  <span>
                    <CurrencyCircleDollar size={15} weight="bold" aria-hidden="true" /> Lệ phí &amp;
                    Hình thức
                  </span>
                  <strong>{exam.examFee === 0 ? 'Miễn phí' : formatVnd(exam.examFee)}</strong>
                  <span>{exam.formatLabel}</span>
                </div>
              </div>

              <div className="pp-panel">
                <h2 className="pp-panel__title">Địa điểm thi &amp; Đối tượng dự thi</h2>
                <div className="pp-rich-section">
                  <p>
                    <MapPin size={15} weight="bold" aria-hidden="true" /> <strong>Địa điểm:</strong>{' '}
                    {exam.location}
                  </p>
                  <p>
                    <strong>Đối tượng:</strong> {exam.targetGroup}
                  </p>
                </div>
              </div>

              <div className="pp-panel">
                <h2 className="pp-panel__title">Thông tin chi tiết kỳ thi</h2>
                {exam.descriptionSections.map((section) => (
                  <div key={section.heading} className="pp-rich-section">
                    <h3>{section.heading}</h3>
                    {section.paragraphs?.map((paragraph) => (
                      <p key={paragraph}>{paragraph}</p>
                    ))}
                    {section.bullets && (
                      <ul>
                        {section.bullets.map((bullet) => (
                          <li key={bullet}>{bullet}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>

              <div className="pp-panel">
                <h2 className="pp-panel__title">Lưu ý chuẩn bị trước giờ thi</h2>
                <ul className="pp-checklist">
                  {exam.checklist.map((item) => (
                    <li key={item}>
                      <CheckCircle size={18} weight="fill" aria-hidden="true" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>

                <div className="pp-hero__actions">
                  <PortalSmartLink
                    href="/contact#consultation-form"
                    className="portal-btn portal-btn--primary"
                  >
                    <span>
                      {exam.registrationStatus === 'closed'
                        ? 'Đăng ký tư vấn đợt tiếp theo'
                        : 'Đăng ký dự thi / Nhận tư vấn'}
                    </span>
                    <ArrowRight size={15} weight="bold" aria-hidden="true" />
                  </PortalSmartLink>
                  <PortalSmartLink href="/exams" className="portal-btn portal-btn--outline">
                    <ArrowLeft size={15} weight="bold" aria-hidden="true" />
                    <span>Tất cả lịch thi</span>
                  </PortalSmartLink>
                </div>
              </div>
            </div>

            <aside className="pp-detail-sidebar">
              <div className="pp-sidebar-card">
                <h2 className="pp-panel__title">Tra cứu kết quả nhanh</h2>
                <p className="portal-section__desc">
                  Phiếu điểm phân tích và hướng dẫn đối soát kết quả được gửi trực tiếp qua email
                  đăng ký. Nếu chưa nhận được thông báo, bạn có thể gửi yêu cầu cho Ban Khảo thí.
                </p>
                <PortalSmartLink
                  href="/support"
                  className="portal-btn portal-btn--outline portal-btn--full"
                >
                  <span>Mở trung tâm hỗ trợ</span>
                  <ArrowRight size={15} weight="bold" aria-hidden="true" />
                </PortalSmartLink>
              </div>

              <div className="pp-sidebar-card">
                <h2 className="pp-panel__title">Các kỳ thi khác</h2>
                <div className="pp-related-list">
                  {otherExams.map((item) => (
                    <PortalSmartLink
                      key={item.id}
                      href={`/exams/${item.slug}`}
                      className="pp-related-item"
                    >
                      <span className="portal-mono-code">
                        {item.scheduleCode} · {item.eventDate}
                      </span>
                      <strong>{item.title}</strong>
                    </PortalSmartLink>
                  ))}
                </div>
              </div>

              <div className="pp-sidebar-card">
                <h2 className="pp-panel__title">Hỗ trợ khảo thí nhanh</h2>
                <p className="portal-section__desc">{BRAND_CONTACT.workingHours}</p>
                <div className="pp-related-list">
                  <a href={BRAND_CONTACT.hotlineHref} className="pp-related-item">
                    <span>
                      <PhoneCall size={14} weight="bold" aria-hidden="true" /> Tổng đài tư vấn
                    </span>
                    <strong>{BRAND_CONTACT.hotline}</strong>
                  </a>
                  <a href={`mailto:${BRAND_CONTACT.email}`} className="pp-related-item">
                    <span>
                      <EnvelopeSimple size={14} weight="bold" aria-hidden="true" /> Email học vụ
                    </span>
                    <strong>{BRAND_CONTACT.email}</strong>
                  </a>
                </div>
              </div>
            </aside>
          </div>
        </div>
      </section>
    </>
  );
}
