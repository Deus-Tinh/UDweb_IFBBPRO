import {
  ArrowLeft,
  ArrowRight,
  BookOpenText,
  CalendarBlank,
  CheckCircle,
  Clock,
  FileText,
  MapPin,
  PhoneCall,
} from '@phosphor-icons/react';
import { useParams } from 'react-router-dom';
import { PortalBreadcrumb } from '@/layouts/static/components/PortalBreadcrumb';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { BRAND_CONTACT, TUITION_DISCOUNT_TIERS, formatVnd } from '@/layouts/static/data/portalData';
import type { PortalCourseCohort } from '@/layouts/static/data/portalPagesData';
import { PORTAL_COURSES } from '@/layouts/static/data/portalPagesData';

function getCohortBadgeText(cohort: PortalCourseCohort): string {
  if (cohort.status === 'almost_full') {
    return `Sắp đầy · Còn ${cohort.seatsLeft} chỗ`;
  }
  if (cohort.status === 'upcoming') {
    return `Sắp khai giảng · ${cohort.seatsLeft} chỗ`;
  }
  return `Còn ${cohort.seatsLeft} chỗ`;
}

function getCohortBadgeClass(status: PortalCourseCohort['status']): string {
  if (status === 'almost_full') {
    return 'portal-status-badge portal-status-badge--almost_full';
  }
  if (status === 'upcoming') {
    return 'portal-status-badge portal-status-badge--upcoming';
  }
  return 'portal-status-badge portal-status-badge--open';
}

export function CourseDetailPortalView() {
  const { slug } = useParams<{ slug: string }>();
  const course = PORTAL_COURSES.find((item) => item.slug === slug);

  if (!course) {
    return (
      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <PortalBreadcrumb
            tone="dark"
            items={[
              { label: 'Trang chủ', href: '/' },
              { label: 'Khóa học', href: '/courses' },
              { label: 'Không tìm thấy khóa học' },
            ]}
          />
          <div className="pp-empty">
            <div className="pp-empty__icon" aria-hidden="true">
              <BookOpenText size={28} weight="bold" />
            </div>
            <h1 className="pp-empty__title">Không tìm thấy khóa học</h1>
            <p className="pp-empty__desc">
              Chương trình bạn tìm kiếm hiện không có trong danh mục hoặc đường dẫn đã thay đổi.
            </p>
            <PortalSmartLink href="/courses" className="portal-btn portal-btn--primary">
              <ArrowLeft size={15} weight="bold" aria-hidden="true" />
              <span>Quay lại danh mục khóa học</span>
            </PortalSmartLink>
          </div>
        </div>
      </section>
    );
  }

  const sameGroupCourses = PORTAL_COURSES.filter(
    (item) => item.slug !== course.slug && item.languageGroup === course.languageGroup,
  );
  const otherCourses = PORTAL_COURSES.filter(
    (item) => item.slug !== course.slug && item.languageGroup !== course.languageGroup,
  );
  const relatedCourses = [...sameGroupCourses, ...otherCourses].slice(0, 3);

  return (
    <>
      <section className="pp-detail-hero">
        <div className="portal-container">
          <PortalBreadcrumb
            tone="dark"
            items={[
              { label: 'Trang chủ', href: '/' },
              { label: 'Khóa học', href: '/courses' },
              { label: course.title },
            ]}
          />

          <div className="pp-detail-hero__grid">
            <div className="pp-detail-hero__content">
              <div className="pp-detail-hero__badges">
                <span
                  className={`portal-status-badge${
                    course.enrollmentStatus === 'open'
                      ? ' portal-status-badge--open'
                      : ' portal-status-badge--upcoming'
                  }`}
                >
                  {course.enrollmentStatus === 'open' ? 'Đang tuyển sinh' : 'Sắp khai giảng'}
                </span>
                {course.discountPercent > 0 && (
                  <span className="portal-discount-badge">-{course.discountPercent}%</span>
                )}
                <span className="portal-mono-code">{course.courseCode}</span>
                <span className="portal-mono-tag">{course.levelLabel}</span>
              </div>

              <h1 className="pp-detail-hero__title">{course.title}</h1>
              <p className="portal-section__desc">{course.summary}</p>

              <div className="portal-course-card__price-row" style={{ marginTop: '1rem' }}>
                <span className="portal-course-card__price-old">
                  {formatVnd(course.originalFee)}
                </span>
                <strong className="portal-course-card__price-new" style={{ fontSize: '1.35rem' }}>
                  {formatVnd(course.promoFee)}
                </strong>
              </div>
            </div>

            <div className="pp-detail-hero__media">
              <img src={course.thumbnailUrl} alt={course.title} />
            </div>
          </div>
        </div>
      </section>

      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="pp-detail-grid">
            <div className="pp-detail-main">
              <div className="pp-panel">
                <h2 className="pp-panel__title">Chính sách ưu đãi học phí</h2>
                <div className="pp-tier-grid">
                  {TUITION_DISCOUNT_TIERS.map((tier) => (
                    <div key={tier.label} className="pp-meta-card">
                      <strong className="portal-mono-code" style={{ fontSize: '1.1rem' }}>
                        {tier.label}
                      </strong>
                      <span>{tier.condition}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="pp-panel">
                <h2 className="pp-panel__title">Tổng quan &amp; nội dung đào tạo</h2>
                <div className="pp-meta-grid" style={{ marginBottom: '1.25rem' }}>
                  <div className="pp-meta-card">
                    <span>Đối tượng phù hợp</span>
                    <strong>{course.targetAudience}</strong>
                  </div>
                  <div className="pp-meta-card">
                    <span>Chuẩn đầu ra mục tiêu</span>
                    <strong>{course.outcomeLabel}</strong>
                  </div>
                  <div className="pp-meta-card">
                    <span>Thời lượng chương trình</span>
                    <strong>
                      {course.durationWeeks} tuần · {course.sessionsCount} buổi
                    </strong>
                  </div>
                </div>

                <div className="pp-rich-section">
                  <h3>Nội dung học trọng tâm</h3>
                  <ul className="pp-checklist">
                    {course.curriculum.map((item) => (
                      <li key={item}>
                        <CheckCircle size={18} weight="fill" aria-hidden="true" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="pp-rich-section">
                  <h3>Quyền lợi học viên</h3>
                  <ul className="pp-checklist">
                    {course.benefits.map((item) => (
                      <li key={item}>
                        <CheckCircle size={18} weight="fill" aria-hidden="true" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="pp-panel">
                <h2 className="pp-panel__title">Các lớp đang mở khai giảng</h2>
                <div className="pp-cohort-list">
                  {course.cohorts.map((cohort) => (
                    <article key={cohort.classCode} className="pp-cohort-card">
                      <div className="pp-cohort-card__info">
                        <div className="pp-detail-hero__badges" style={{ marginBottom: '0.25rem' }}>
                          <span className="portal-mono-code">{cohort.classCode}</span>
                          <span className={getCohortBadgeClass(cohort.status)}>
                            {getCohortBadgeText(cohort)}
                          </span>
                        </div>
                        <strong>
                          <CalendarBlank size={14} weight="bold" aria-hidden="true" />{' '}
                          {cohort.scheduleDays} · Khai giảng: {cohort.startDate}
                        </strong>
                        <div className="pp-cohort-card__meta">
                          <span>
                            <Clock size={14} weight="bold" aria-hidden="true" /> {cohort.timeSlot}
                          </span>
                          <span>
                            <MapPin size={14} weight="bold" aria-hidden="true" /> {cohort.campus}
                          </span>
                        </div>
                      </div>

                      <PortalSmartLink
                        href="/contact#consultation-form"
                        className="portal-btn portal-btn--primary"
                      >
                        <span>Giữ chỗ ngay</span>
                        <ArrowRight size={14} weight="bold" aria-hidden="true" />
                      </PortalSmartLink>
                    </article>
                  ))}
                </div>
              </div>

              <div className="pp-panel">
                <h2 className="pp-panel__title">Tài liệu tham khảo kèm theo</h2>
                <div className="pp-doc-mini-list">
                  {course.relatedDocuments.map((doc) => (
                    <div key={doc.code} className="pp-doc-mini-item">
                      <div>
                        <span className="portal-mono-code">{doc.code}</span>
                        <strong>{doc.title}</strong>
                      </div>
                      <span>
                        <FileText size={14} weight="bold" aria-hidden="true" /> {doc.format} ·{' '}
                        {doc.sizeLabel}
                      </span>
                    </div>
                  ))}
                </div>
                <div style={{ marginTop: '1rem' }}>
                  <PortalSmartLink href="/documents" className="portal-inline-link">
                    <span>Xem toàn bộ kho tài liệu</span>
                    <ArrowRight size={14} weight="bold" aria-hidden="true" />
                  </PortalSmartLink>
                </div>
              </div>
            </div>

            <aside className="pp-detail-sidebar">
              <div className="pp-sidebar-card">
                <h2 className="pp-panel__title">Học phí &amp; Đăng ký</h2>
                <div className="pp-price-box">
                  <span className="pp-price-box__old">
                    Học phí gốc: {formatVnd(course.originalFee)}
                  </span>
                  <strong className="pp-price-box__current">{formatVnd(course.promoFee)}</strong>
                  <span className="pp-price-box__note">Cập nhật gần nhất: {course.updatedAt}</span>
                </div>

                <div className="pp-related-list" style={{ marginTop: '1rem' }}>
                  <PortalSmartLink
                    href="/contact#consultation-form"
                    className="portal-btn portal-btn--primary portal-btn--full"
                  >
                    <span>Đăng ký tư vấn khóa học</span>
                    <ArrowRight size={15} weight="bold" aria-hidden="true" />
                  </PortalSmartLink>
                  <a
                    href={BRAND_CONTACT.hotlineHref}
                    className="portal-btn portal-btn--outline portal-btn--full"
                  >
                    <PhoneCall size={15} weight="bold" aria-hidden="true" />
                    <span>Gọi {BRAND_CONTACT.hotline}</span>
                  </a>
                </div>
              </div>

              <div className="pp-sidebar-card">
                <h2 className="pp-panel__title">Khóa học liên quan</h2>
                <div className="pp-related-list">
                  {relatedCourses.map((item) => (
                    <PortalSmartLink
                      key={item.id}
                      href={`/courses/${item.slug}`}
                      className="pp-related-item"
                    >
                      <span className="portal-mono-code">
                        {item.courseCode} · {item.languageGroup}
                      </span>
                      <strong>{item.title}</strong>
                      <span>{formatVnd(item.promoFee)}</span>
                    </PortalSmartLink>
                  ))}
                </div>
              </div>
            </aside>
          </div>
        </div>
      </section>
    </>
  );
}
