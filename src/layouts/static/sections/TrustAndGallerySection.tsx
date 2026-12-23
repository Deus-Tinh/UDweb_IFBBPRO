import { useState } from 'react';
import { ArrowLeft, ArrowRight, Quotes, Star } from '@phosphor-icons/react';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import {
  GALLERY_PHOTOS,
  PORTAL_STATS,
  STUDENT_FEEDBACKS,
  WHY_CHOOSE_ITEMS,
} from '@/layouts/static/data/portalData';
import { ROUTES } from '@/shared/constants';

const FEEDBACK_PAGE_SIZE = 3;

export function TrustAndGallerySection() {
  const [feedbackPage, setFeedbackPage] = useState(0);
  const totalPages = Math.ceil(STUDENT_FEEDBACKS.length / FEEDBACK_PAGE_SIZE);
  const visibleFeedbacks = STUDENT_FEEDBACKS.slice(
    feedbackPage * FEEDBACK_PAGE_SIZE,
    feedbackPage * FEEDBACK_PAGE_SIZE + FEEDBACK_PAGE_SIZE,
  );

  return (
    <>
      {/* Vì sao chọn trung tâm */}
      <section className="portal-section">
        <div className="portal-container portal-why__layout">
          <div className="portal-why__left">
            <div className="portal-why__photo">
              <img src="/images/course-academic.jpg" alt="Tài liệu học tập chuẩn hóa tại IFBBPRO" />
            </div>
            <div className="portal-why__callout">
              <strong>100% lớp học chuẩn hóa đầu ra</strong>
              <p>
                Công khai tiến độ chuyên cần, lịch kiểm tra giữa kỳ và phản hồi giảng viên trên hệ
                thống.
              </p>
              <PortalSmartLink href="#student-feedback" className="portal-why__link">
                <span>Xem phản hồi học viên</span>
                <ArrowRight size={15} weight="bold" aria-hidden="true" />
              </PortalSmartLink>
            </div>
          </div>

          <div className="portal-why__right">
            <h2 className="portal-section__title">Vì sao học viên chọn IFBBPRO</h2>
            <p className="portal-section__desc">
              Chú trọng kỷ luật học thuật, sĩ số lớp gọn và sự minh bạch trong mọi quy trình học vụ
              để học viên đạt mục tiêu đúng thời hạn.
            </p>

            <div className="portal-why__grid">
              {WHY_CHOOSE_ITEMS.map((item) => (
                <article key={item.id} className="portal-why-card">
                  <span className="portal-why-card__index">{item.indexLabel}</span>
                  <h3 className="portal-why-card__title">{item.title}</h3>
                  <p className="portal-why-card__desc">{item.description}</p>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Phản hồi học viên */}
      <section id="student-feedback" className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <h2 className="portal-section__title">Phản hồi từ học viên đã hoàn thành khóa học</h2>
              <p className="portal-section__desc">
                Tổng hợp đánh giá thực tế về chất lượng giảng dạy, tài liệu ôn luyện và công tác hỗ
                trợ học vụ.
              </p>
            </div>
            <div className="portal-pager">
              <button
                type="button"
                className="portal-icon-btn"
                onClick={() => setFeedbackPage((prev) => (prev - 1 + totalPages) % totalPages)}
                aria-label="Trang phản hồi trước"
              >
                <ArrowLeft size={16} weight="bold" />
              </button>
              <span className="portal-pager__count">
                {feedbackPage + 1} / {totalPages}
              </span>
              <button
                type="button"
                className="portal-icon-btn"
                onClick={() => setFeedbackPage((prev) => (prev + 1) % totalPages)}
                aria-label="Trang phản hồi kế tiếp"
              >
                <ArrowRight size={16} weight="bold" />
              </button>
            </div>
          </div>

          <div className="portal-feedback__grid">
            {visibleFeedbacks.map((item) => (
              <article key={item.id} className="portal-feedback-card">
                <div className="portal-feedback-card__top">
                  <div
                    className="portal-feedback-card__stars"
                    aria-label={`${item.rating} trên 5 sao`}
                  >
                    {Array.from({ length: item.rating }).map((_, idx) => (
                      <Star key={idx} size={15} weight="fill" aria-hidden="true" />
                    ))}
                  </div>
                  <Quotes size={22} weight="fill" className="portal-feedback-card__quote-icon" />
                </div>

                <p className="portal-feedback-card__text">{item.quote}</p>

                <div className="portal-feedback-card__footer">
                  <div className="portal-feedback-card__avatar" aria-hidden="true">
                    {item.studentName
                      .split(' ')
                      .slice(-2)
                      .map((part) => part[0])
                      .join('')}
                  </div>
                  <div>
                    <strong className="portal-feedback-card__name">{item.studentName}</strong>
                    <span className="portal-feedback-card__meta">{item.courseLabel}</span>
                    <span className="portal-feedback-card__badge">{item.achievement}</span>
                  </div>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Thư viện hình ảnh + Thanh 4 chỉ số thống kê */}
      <section className="portal-section">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <h2 className="portal-section__title">
                Không gian đào tạo &amp; hoạt động học thuật
              </h2>
            </div>
            <PortalSmartLink
              href={`${ROUTES.CONTACT}#consultation-form`}
              className="portal-btn portal-btn--outline"
            >
              Đặt lịch tham quan cơ sở
            </PortalSmartLink>
          </div>

          <div className="portal-gallery__stage">
            {GALLERY_PHOTOS.map((photo, index) => (
              <figure
                key={photo.id}
                className={`portal-gallery__item${index === 1 ? ' is-featured' : ''}`}
              >
                <img src={photo.imageUrl} alt={photo.alt} />
                <figcaption className="portal-gallery__caption">
                  <span className="portal-mono-code">{photo.category}</span>
                  <strong>{photo.title}</strong>
                </figcaption>
              </figure>
            ))}
          </div>

          <div className="portal-stats-bar">
            {PORTAL_STATS.map((stat) => (
              <div key={stat.id} className="portal-stats-bar__item">
                <strong className="portal-stats-bar__value">{stat.value}</strong>
                <span className="portal-stats-bar__label">{stat.label}</span>
              </div>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
