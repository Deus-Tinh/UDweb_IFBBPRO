import { useState } from 'react';
import { ArrowRight, CalendarBlank, Clock } from '@phosphor-icons/react';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { FEATURED_COURSES, formatVnd } from '@/layouts/static/data/portalData';
import { ROUTES } from '@/shared/constants';

const LANGUAGE_FILTERS = [
  'Tất cả',
  'IELTS',
  'TOEIC',
  'Giao tiếp',
  'Tiếng Nhật',
  'Tiếng Hàn',
  'Tiếng Trung',
] as const;

export function FeaturedCoursesSection() {
  const [selectedGroup, setSelectedGroup] = useState<string>('Tất cả');

  const visibleCourses =
    selectedGroup === 'Tất cả'
      ? FEATURED_COURSES
      : FEATURED_COURSES.filter((course) => course.languageGroup === selectedGroup);

  return (
    <>
      <section id="featured-courses" className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <span className="portal-eyebrow">CHƯƠNG TRÌNH NỔI BẬT</span>
              <h2 className="portal-section__title">Các khóa học đang mở tuyển sinh</h2>
            </div>
            <PortalSmartLink href={ROUTES.COURSES} className="portal-btn portal-btn--outline">
              <span>Nhận tư vấn chọn lớp</span>
              <ArrowRight size={15} weight="bold" aria-hidden="true" />
            </PortalSmartLink>
          </div>

          <div
            className="portal-filter-bar"
            role="tablist"
            aria-label="Lọc khóa học theo nhóm ngôn ngữ"
          >
            {LANGUAGE_FILTERS.map((group) => (
              <button
                key={group}
                type="button"
                role="tab"
                aria-selected={selectedGroup === group}
                className={`portal-filter-btn${selectedGroup === group ? ' is-active' : ''}`}
                onClick={() => setSelectedGroup(group)}
              >
                {group}
              </button>
            ))}
          </div>

          <div className="portal-courses__grid">
            {visibleCourses.map((course) => (
              <article key={course.id} className="portal-course-card">
                <div className="portal-course-card__media">
                  <img src={course.thumbnailUrl} alt={course.title} />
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
                </div>

                <div className="portal-course-card__body">
                  <div className="portal-course-card__meta">
                    <span className="portal-mono-code">{course.courseCode}</span>
                    <span>{course.levelLabel}</span>
                  </div>

                  <h3 className="portal-course-card__title">{course.title}</h3>
                  <p className="portal-course-card__desc">{course.summary}</p>

                  <div className="portal-course-card__specs">
                    <span>
                      <Clock size={14} weight="bold" aria-hidden="true" /> {course.durationWeeks}{' '}
                      tuần
                    </span>
                    <span>
                      <CalendarBlank size={14} weight="bold" aria-hidden="true" />{' '}
                      {course.sessionsCount} buổi học
                    </span>
                  </div>

                  <div className="portal-course-card__price-row">
                    <span className="portal-course-card__price-old">
                      {formatVnd(course.originalFee)}
                    </span>
                    <strong className="portal-course-card__price-new">
                      {formatVnd(course.promoFee)}
                    </strong>
                  </div>

                  <div className="portal-course-card__actions">
                    <PortalSmartLink
                      href={`${ROUTES.COURSES}/${course.slug}`}
                      className="portal-btn portal-btn--outline"
                    >
                      Chi tiết
                    </PortalSmartLink>
                    <PortalSmartLink
                      href={`${ROUTES.COURSES}/${course.slug}`}
                      className="portal-btn portal-btn--primary"
                    >
                      Xem lớp
                    </PortalSmartLink>
                  </div>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Mid-page split consultation banner */}
      <section className="portal-split-cta" aria-label="Tư vấn lộ trình cá nhân">
        <div className="portal-split-cta__left">
          <div className="portal-split-cta__inner">
            <span className="portal-eyebrow portal-eyebrow--light">TƯ VẤN CHUYÊN MÔN 1 - 1</span>
            <h2 className="portal-split-cta__title">
              Chưa rõ trình độ hiện tại? Kiểm tra xếp lớp miễn phí cùng giảng viên IFBBPRO
            </h2>
            <p className="portal-split-cta__desc">
              Đánh giá đủ 4 kỹ năng trong 45 phút và nhận bản đề xuất lớp học, ca học và dự toán học
              phí cụ thể.
            </p>
            <PortalSmartLink
              href={`${ROUTES.CONTACT}#consultation-form`}
              className="portal-btn portal-btn--white"
            >
              <span>Liên hệ ngay</span>
              <ArrowRight size={15} weight="bold" aria-hidden="true" />
            </PortalSmartLink>
          </div>
        </div>

        <div className="portal-split-cta__right">
          <img
            src="/images/gallery-workshop.jpg"
            alt="Lớp thực hành giao tiếp chuyên sâu tại IFBBPRO"
          />
          <div className="portal-split-cta__overlay">
            <div className="portal-split-cta__kpi">
              <strong>45 phút</strong>
              <span>Đánh giá đầu vào trực tiếp hoặc phòng máy, trả kết quả ngay trong buổi</span>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
