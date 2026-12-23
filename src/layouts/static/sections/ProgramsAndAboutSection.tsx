import { ArrowRight, CheckSquare, Percent } from '@phosphor-icons/react';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { PROGRAM_GROUPS, TUITION_DISCOUNT_TIERS } from '@/layouts/static/data/portalData';
import { ROUTES } from '@/shared/constants';

export function ProgramsAndAboutSection() {
  return (
    <>
      {/* 1. Nhóm chương trình đào tạo */}
      <section id="program-groups" className="portal-section">
        <div className="portal-container portal-programs__layout">
          <div className="portal-programs__intro">
            <span className="portal-eyebrow">NHÓM CHƯƠNG TRÌNH</span>
            <h2 className="portal-section__title">Các chương trình ngoại ngữ &amp; luyện thi</h2>
            <p className="portal-section__desc">
              Hệ thống khóa học được chia rõ theo mục tiêu đầu ra, giúp học viên dễ chọn đúng cấp độ
              và theo dõi tiến độ trên cổng quản lý IFBBPRO.
            </p>
            <PortalSmartLink href={ROUTES.COURSES} className="portal-btn portal-btn--primary">
              <span>Xem tất cả khóa học</span>
              <ArrowRight size={15} weight="bold" aria-hidden="true" />
            </PortalSmartLink>
          </div>

          <div className="portal-programs__grid">
            {PROGRAM_GROUPS.map((group) => (
              <PortalSmartLink key={group.id} href={group.href} className="portal-program-card">
                <div className="portal-program-card__top">
                  <span className="portal-mono-code">{group.code}</span>
                  <ArrowRight size={15} weight="bold" aria-hidden="true" />
                </div>
                <h3 className="portal-program-card__title">{group.title}</h3>
                <span className="portal-program-card__meta">{group.courseCountLabel}</span>
                <p className="portal-program-card__desc">{group.summary}</p>
              </PortalSmartLink>
            ))}
          </div>
        </div>
      </section>

      {/* 2. Giới thiệu trung tâm */}
      <section id="about-center" className="portal-section portal-section--tinted">
        <div className="portal-container portal-about__grid">
          <div className="portal-about__visual">
            <div className="portal-about__photo-main">
              <img
                src="/images/about-students.jpg"
                alt="Học viên thảo luận nhóm tại Trung tâm Ngoại ngữ IFBBPRO"
              />
            </div>
            <div className="portal-about__subrow">
              <div className="portal-about__stat-box">
                <strong className="portal-about__stat-num">06+</strong>
                <span>Nhóm ngoại ngữ đang chiêu sinh thường xuyên</span>
              </div>
              <div className="portal-about__photo-sub">
                <img
                  src="/images/support-desk.jpg"
                  alt="Khu vực tiếp đón và tư vấn học vụ IFBBPRO"
                />
              </div>
            </div>
          </div>

          <div className="portal-about__content">
            <span className="portal-eyebrow">GIỚI THIỆU TRUNG TÂM</span>
            <h2 className="portal-section__title">TRUNG TÂM NGOẠI NGỮ IFBBPRO</h2>
            <p className="portal-section__desc">
              IFBBPRO xây dựng mô hình đào tạo gắn liền thực hành, kết hợp giữa giảng dạy trực tiếp
              trên lớp và hệ thống quản lý học vụ số hóa từ khâu ghi danh, xếp lớp, điểm danh cho
              đến công bố kết quả đánh giá định kỳ.
            </p>
            <p className="portal-section__desc">
              Mọi khóa học đều công khai rõ sĩ số, giáo trình, lịch khai giảng và biểu phí để học
              viên và phụ huynh chủ động lập kế hoạch học tập dài hạn.
            </p>

            <ul className="portal-checklist">
              <li>
                <CheckSquare size={18} weight="fill" aria-hidden="true" />
                <span>Kiểm tra xếp lớp 4 kỹ năng miễn phí trước khi chọn khóa học</span>
              </li>
              <li>
                <CheckSquare size={18} weight="fill" aria-hidden="true" />
                <span>Giảng viên có chứng chỉ giảng dạy quốc tế và kinh nghiệm luyện thi</span>
              </li>
              <li>
                <CheckSquare size={18} weight="fill" aria-hidden="true" />
                <span>Theo dõi lịch học, học phí, chuyên cần và bảng điểm tập trung</span>
              </li>
            </ul>

            <div className="portal-about__actions">
              <PortalSmartLink href={ROUTES.ABOUT} className="portal-btn portal-btn--primary">
                <span>Tìm hiểu thêm về trung tâm</span>
                <ArrowRight size={15} weight="bold" aria-hidden="true" />
              </PortalSmartLink>
              <PortalSmartLink href={ROUTES.CONTACT} className="portal-btn portal-btn--outline">
                Xem thông tin liên hệ
              </PortalSmartLink>
              <PortalSmartLink href={ROUTES.EXAMS} className="portal-btn portal-btn--outline">
                Lịch kiểm tra gần nhất
              </PortalSmartLink>
            </div>
          </div>
        </div>
      </section>

      {/* 3. Banner ưu đãi học phí */}
      <section id="tuition-promo" className="portal-section portal-section--compact">
        <div className="portal-container">
          <div className="portal-promo-banner">
            <div className="portal-promo-banner__head">
              <div className="portal-promo-banner__icon" aria-hidden="true">
                <Percent size={26} weight="bold" />
              </div>
              <div>
                <span className="portal-promo-banner__tag">CHÍNH SÁCH HỖ TRỢ HỌC PHÍ</span>
                <h2 className="portal-promo-banner__title">
                  Ưu đãi học phí lên đến <span className="portal-text-gold">35%</span> khi đăng ký
                  sớm hoặc theo nhóm
                </h2>
              </div>
              <PortalSmartLink
                href={`${ROUTES.NEWS}?category=uu_dai`}
                className="portal-btn portal-btn--orange portal-promo-banner__cta"
              >
                <span>Xem chi tiết ưu đãi</span>
                <ArrowRight size={15} weight="bold" aria-hidden="true" />
              </PortalSmartLink>
            </div>

            <div className="portal-promo-banner__tiers">
              {TUITION_DISCOUNT_TIERS.map((tier) => (
                <div key={tier.label} className="portal-promo-tier">
                  <strong className="portal-promo-tier__rate">{tier.label}</strong>
                  <span className="portal-promo-tier__cond">{tier.condition}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
