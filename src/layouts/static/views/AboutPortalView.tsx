import { ArrowRight, CalendarBlank, CheckCircle, GraduationCap } from '@phosphor-icons/react';
import { PortalPageHero } from '@/layouts/static/components/PortalPageHero';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { BRAND_CONTACT, PORTAL_STATS } from '@/layouts/static/data/portalData';
import {
  ABOUT_INSTRUCTORS,
  ABOUT_PILLARS,
  PORTAL_NEWS,
} from '@/layouts/static/data/portalPagesData';

const ABOUT_HERO_ACTIONS = [
  {
    label: 'Nhận tư vấn ngay',
    href: '/contact#consultation-form',
    variant: 'primary' as const,
  },
  {
    label: 'Xem chương trình đào tạo',
    href: '/courses',
    variant: 'outline' as const,
  },
];

const ABOUT_BREADCRUMB = [{ label: 'Trang chủ', href: '/' }, { label: 'Giới thiệu' }];

const ABOUT_OVERLAY_STATS = [
  { value: '06+', label: 'Nhóm ngoại ngữ' },
  { value: '24+', label: 'Lớp mỗi tháng' },
  { value: '02', label: 'Cơ sở tại TP.HCM' },
];

export function AboutPortalView() {
  const latestNews = PORTAL_NEWS.slice(0, 3);

  return (
    <>
      <PortalPageHero
        variant="soft"
        eyebrow="HÀNH TRÌNH PHÁT TRIỂN NGÔN NGỮ"
        title="Giới thiệu Trung tâm Ngoại ngữ IFBBPRO"
        subtitle="Hệ thống đào tạo và khảo thí ngôn ngữ ứng dụng hướng tới lộ trình minh bạch, sĩ số lớp nhỏ và đồng hành sát sao cho sinh viên cùng người đi làm tại TP. Hồ Chí Minh."
        actions={ABOUT_HERO_ACTIONS}
        breadcrumbItems={ABOUT_BREADCRUMB}
        aside={
          <div className="pp-about-visual">
            <img
              src="/images/about-students.jpg"
              alt="Học viên trao đổi bài học tại Trung tâm Ngoại ngữ IFBBPRO"
            />
            <div className="pp-about-overlay-stats">
              {ABOUT_OVERLAY_STATS.map((stat) => (
                <div key={stat.label} className="pp-about-stat">
                  <strong>{stat.value}</strong>
                  <span>{stat.label}</span>
                </div>
              ))}
            </div>
          </div>
        }
      />

      {/* 3 trụ cột đào tạo */}
      <section className="portal-section">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <span className="portal-eyebrow">GIÁ TRỊ CỐT LÕI</span>
              <h2 className="portal-section__title">Ba trụ cột vận hành tại IFBBPRO</h2>
              <p className="portal-section__desc">
                Mọi chương trình giảng dạy, kiểm tra đánh giá và chăm sóc học vụ đều được chuẩn hóa
                để đảm bảo người học nắm rõ tiến bộ qua từng giai đoạn.
              </p>
            </div>
          </div>

          <div className="pp-grid-3">
            {ABOUT_PILLARS.map((pillar) => (
              <article key={pillar.id} className="pp-pillar-card">
                <span className="portal-mono-code">{pillar.code}</span>
                <h3>{pillar.title}</h3>
                <p>{pillar.description}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Giới thiệu không gian & mô hình đào tạo */}
      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="pp-about-split">
            <div className="pp-about-split__media">
              <img
                src="/images/hero-campus.jpg"
                alt="Không gian phòng học hiện đại tại trụ sở IFBBPRO"
              />
              <span className="pp-about-badge">
                <GraduationCap size={16} weight="bold" aria-hidden="true" />
                <span>IFBBPRO ACADEMY</span>
              </span>
            </div>

            <div>
              <span className="portal-eyebrow">MÔ HÌNH ĐÀO TẠO</span>
              <h2 className="portal-section__title">
                Lớp học quy mô nhỏ, đánh giá đầu vào và theo dõi tiến độ minh bạch
              </h2>
              <p className="portal-section__desc">
                Tại {BRAND_CONTACT.brandFull}, mỗi học viên được kiểm tra năng lực trước khi xếp lớp
                nhằm lựa chọn đúng lộ trình IELTS, TOEIC, VSTEP, Giao tiếp hay Tiếng Nhật, Hàn,
                Trung, Đức. Toàn bộ lịch học, điểm chuyên cần và lịch thi thử được cập nhật đồng bộ
                trên một hệ thống duy nhất.
              </p>

              <ul
                style={{
                  listStyle: 'none',
                  padding: 0,
                  margin: '1.25rem 0 1.5rem',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.65rem',
                }}
              >
                <li style={{ display: 'flex', alignItems: 'flex-start', gap: '0.55rem' }}>
                  <CheckCircle
                    size={18}
                    weight="fill"
                    color="#0d5ef4"
                    style={{ flexShrink: 0, marginTop: '0.18rem' }}
                    aria-hidden="true"
                  />
                  <span>
                    Duy trì 14–16 học viên mỗi lớp để tăng thời lượng sửa phát âm và bài viết trực
                    tiếp.
                  </span>
                </li>
                <li style={{ display: 'flex', alignItems: 'flex-start', gap: '0.55rem' }}>
                  <CheckCircle
                    size={18}
                    weight="fill"
                    color="#0d5ef4"
                    style={{ flexShrink: 0, marginTop: '0.18rem' }}
                    aria-hidden="true"
                  />
                  <span>
                    Hệ thống phòng máy khảo thí chuẩn hóa phục vụ kiểm tra xếp lớp và thi thử hàng
                    tuần.
                  </span>
                </li>
                <li style={{ display: 'flex', alignItems: 'flex-start', gap: '0.55rem' }}>
                  <CheckCircle
                    size={18}
                    weight="fill"
                    color="#0d5ef4"
                    style={{ flexShrink: 0, marginTop: '0.18rem' }}
                    aria-hidden="true"
                  />
                  <span>
                    Linh hoạt chuyển ca, học bù và bảo lưu học phần qua đội ngũ học vụ chuyên trách.
                  </span>
                </li>
              </ul>

              <PortalSmartLink
                href="/contact#consultation-form"
                className="portal-btn portal-btn--primary"
              >
                <span>Đăng ký tham quan &amp; kiểm tra đầu vào</span>
                <ArrowRight size={15} weight="bold" aria-hidden="true" />
              </PortalSmartLink>
            </div>
          </div>

          <div className="portal-stats-bar" style={{ marginTop: '2.5rem' }}>
            {PORTAL_STATS.map((item) => (
              <div key={item.id} className="portal-stats-bar__item">
                <strong className="portal-stats-bar__value">{item.value}</strong>
                <span className="portal-stats-bar__label">{item.label}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Đội ngũ giảng viên */}
      <section className="portal-section">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <span className="portal-eyebrow">ĐỘI NGŨ CHUYÊN MÔN</span>
              <h2 className="portal-section__title">Giảng viên phụ trách các khối ngôn ngữ</h2>
              <p className="portal-section__desc">
                Đội ngũ giảng viên có chứng chỉ giảng dạy quốc tế, kinh nghiệm luyện thi thực chiến
                và luôn theo sát tiến độ từng học viên.
              </p>
            </div>
          </div>

          <div className="pp-grid-3">
            {ABOUT_INSTRUCTORS.map((instructor) => (
              <article key={instructor.id} className="pp-instructor-card">
                <div className="pp-instructor-card__head">
                  <div className="pp-instructor-card__avatar" aria-hidden="true">
                    {instructor.initials}
                  </div>
                  <div className="pp-instructor-card__meta">
                    <h3>{instructor.name}</h3>
                    <p>{instructor.title}</p>
                  </div>
                </div>
                <div>
                  <span className="portal-mono-tag">{instructor.specialty}</span>
                </div>
                <p style={{ margin: 0, fontSize: '0.88rem', color: 'var(--portal-muted)' }}>
                  {instructor.credentials}
                </p>
                <span className="portal-mono-code">{instructor.experienceYears}</span>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Banner CTA nền tối */}
      <section className="portal-dark-cta">
        <div className="portal-container portal-dark-cta__inner">
          <div>
            <h2 className="portal-dark-cta__title">
              Sẵn sàng xây dựng lộ trình ngoại ngữ phù hợp mục tiêu của bạn?
            </h2>
            <p className="portal-dark-cta__desc">
              Khám phá danh mục khóa học đang tuyển sinh hoặc để lại thông tin để chuyên viên tư vấn
              liên hệ trong vòng 24 giờ.
            </p>
          </div>
          <div className="portal-dark-cta__actions">
            <PortalSmartLink href="/courses" className="portal-btn portal-btn--primary-lg">
              <span>Xem khóa học</span>
              <ArrowRight size={15} weight="bold" aria-hidden="true" />
            </PortalSmartLink>
            <PortalSmartLink
              href="/contact#consultation-form"
              className="portal-btn portal-btn--ghost-light"
            >
              Liên hệ tư vấn
            </PortalSmartLink>
          </div>
        </div>
      </section>

      {/* Tin tức mới nhất */}
      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <h2 className="portal-section__title">Thông báo &amp; hoạt động mới nhất</h2>
              <p className="portal-section__desc">
                Cập nhật lịch khai giảng, kỳ thi thử và tin tức học vụ từ {BRAND_CONTACT.brandShort}
                .
              </p>
            </div>
            <PortalSmartLink href="/news" className="portal-btn portal-btn--outline">
              <span>Xem tất cả tin tức</span>
              <ArrowRight size={15} weight="bold" aria-hidden="true" />
            </PortalSmartLink>
          </div>

          <div className="portal-news__grid">
            {latestNews.map((news) => (
              <article key={news.id} className="portal-news-card">
                <div className="portal-news-card__media">
                  <img src={news.thumbnailUrl} alt={news.title} />
                  <span className="portal-news-card__cat">{news.categoryLabel}</span>
                </div>
                <div className="portal-news-card__body">
                  <span className="portal-news-card__date">
                    <CalendarBlank size={14} weight="bold" aria-hidden="true" /> {news.publishedAt}
                  </span>
                  <h3 className="portal-news-card__title">
                    <PortalSmartLink href={`/news/${news.slug}`}>{news.title}</PortalSmartLink>
                  </h3>
                  <p className="portal-news-card__desc">{news.excerpt}</p>
                  <PortalSmartLink href={`/news/${news.slug}`} className="portal-inline-link">
                    <span>Đọc chi tiết</span>
                    <ArrowRight size={14} weight="bold" aria-hidden="true" />
                  </PortalSmartLink>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
