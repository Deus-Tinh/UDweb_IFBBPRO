import { useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CalendarBlank,
  Clock,
  EnvelopeSimple,
  Newspaper,
  PhoneCall,
  ShareNetwork,
  UserCircle,
} from '@phosphor-icons/react';
import { useParams } from 'react-router-dom';
import { PortalBreadcrumb } from '@/layouts/static/components/PortalBreadcrumb';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { BRAND_CONTACT } from '@/layouts/static/data/portalData';
import { PORTAL_NEWS } from '@/layouts/static/data/portalPagesData';

export function NewsDetailPortalView() {
  const { slug } = useParams<{ slug: string }>();
  const [shareMessage, setShareMessage] = useState<string | null>(null);

  const article = PORTAL_NEWS.find((item) => item.slug === slug);

  const handleCopyShareLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setShareMessage('Đã sao chép liên kết bài viết.');
    } catch {
      setShareMessage('Không thể tự động sao chép — vui lòng sao chép từ thanh địa chỉ.');
    }
  };

  if (!article) {
    return (
      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <PortalBreadcrumb
            tone="dark"
            items={[
              { label: 'Trang chủ', href: '/' },
              { label: 'Tin tức', href: '/news' },
              { label: 'Không tìm thấy bài viết' },
            ]}
          />
          <div className="pp-empty">
            <div className="pp-empty__icon" aria-hidden="true">
              <Newspaper size={28} weight="bold" />
            </div>
            <h1 className="pp-empty__title">Không tìm thấy bài viết</h1>
            <p className="pp-empty__desc">
              Thông báo bạn đang tìm có thể đã được chuyển lưu trữ hoặc đường dẫn không chính xác.
            </p>
            <PortalSmartLink href="/news" className="portal-btn portal-btn--primary">
              <ArrowLeft size={15} weight="bold" aria-hidden="true" />
              <span>Quay lại trang tin tức</span>
            </PortalSmartLink>
          </div>
        </div>
      </section>
    );
  }

  const sameCategory = PORTAL_NEWS.filter(
    (item) => item.slug !== article.slug && item.category === article.category,
  );
  const otherArticles = PORTAL_NEWS.filter(
    (item) => item.slug !== article.slug && item.category !== article.category,
  );
  const relatedNews = [...sameCategory, ...otherArticles].slice(0, 4);

  return (
    <>
      <section className="pp-detail-hero">
        <div className="portal-container">
          <PortalBreadcrumb
            tone="dark"
            items={[
              { label: 'Trang chủ', href: '/' },
              { label: 'Tin tức', href: '/news' },
              { label: article.title },
            ]}
          />

          <div className="pp-detail-hero__content">
            <div className="pp-detail-hero__badges">
              <span className="portal-status-badge portal-status-badge--open">Đã đăng</span>
              <span className="portal-mono-tag">{article.categoryLabel}</span>
            </div>
            <h1 className="pp-detail-hero__title">{article.title}</h1>
          </div>
        </div>
      </section>

      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="pp-detail-grid">
            <article className="pp-detail-main">
              <div className="pp-panel">
                <div className="pp-detail-hero__media" style={{ marginBottom: '1.25rem' }}>
                  <img src={article.thumbnailUrl} alt={article.title} />
                </div>

                <div className="pp-doc-card__meta" style={{ marginBottom: '1rem' }}>
                  <span>
                    <CalendarBlank size={14} weight="bold" aria-hidden="true" />{' '}
                    {article.publishedAt}
                  </span>
                  <span>
                    <UserCircle size={14} weight="bold" aria-hidden="true" /> {article.author}
                  </span>
                  <span>
                    <Clock size={14} weight="bold" aria-hidden="true" /> {article.readTimeLabel}
                  </span>
                </div>

                <p className="pp-summary-callout">{article.excerpt}</p>

                {article.sections.map((section) => (
                  <div key={section.heading} className="pp-rich-section">
                    <h2 className="pp-rich-section__heading">{section.heading}</h2>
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

                <div style={{ marginTop: '1.5rem' }}>
                  <PortalSmartLink href="/news" className="portal-btn portal-btn--outline">
                    <ArrowLeft size={15} weight="bold" aria-hidden="true" />
                    <span>Quay lại danh sách tin tức</span>
                  </PortalSmartLink>
                </div>
              </div>
            </article>

            <aside className="pp-detail-sidebar">
              <div className="pp-sidebar-card">
                <h2 className="pp-panel__title">Chia sẻ bài viết</h2>
                <button
                  type="button"
                  className="portal-btn portal-btn--primary portal-btn--full"
                  onClick={() => void handleCopyShareLink()}
                >
                  <ShareNetwork size={16} weight="bold" aria-hidden="true" />
                  <span>Sao chép liên kết</span>
                </button>
                {shareMessage && (
                  <p
                    className="portal-section__desc"
                    role="status"
                    style={{ marginTop: '0.65rem' }}
                  >
                    {shareMessage}
                  </p>
                )}
              </div>

              <div className="pp-sidebar-card">
                <h2 className="pp-panel__title">Bài viết liên quan</h2>
                <div className="pp-related-list">
                  {relatedNews.map((item) => (
                    <PortalSmartLink
                      key={item.id}
                      href={`/news/${item.slug}`}
                      className="pp-related-item"
                    >
                      <span className="portal-mono-code">
                        {item.categoryLabel} · {item.publishedAt}
                      </span>
                      <strong>{item.title}</strong>
                    </PortalSmartLink>
                  ))}
                </div>
              </div>

              <div className="pp-sidebar-card">
                <h2 className="pp-panel__title">Hỗ trợ nhanh</h2>
                <div className="pp-related-list">
                  <a href={BRAND_CONTACT.hotlineHref} className="pp-related-item">
                    <span>
                      <PhoneCall size={14} weight="bold" aria-hidden="true" /> Hotline tư vấn
                    </span>
                    <strong>{BRAND_CONTACT.hotline}</strong>
                  </a>
                  <a href={`mailto:${BRAND_CONTACT.email}`} className="pp-related-item">
                    <span>
                      <EnvelopeSimple size={14} weight="bold" aria-hidden="true" /> Email học vụ
                    </span>
                    <strong>{BRAND_CONTACT.email}</strong>
                  </a>
                  <PortalSmartLink
                    href="/contact#consultation-form"
                    className="portal-btn portal-btn--outline portal-btn--full"
                  >
                    <span>Gửi yêu cầu tư vấn</span>
                    <ArrowRight size={15} weight="bold" aria-hidden="true" />
                  </PortalSmartLink>
                </div>
              </div>
            </aside>
          </div>
        </div>
      </section>
    </>
  );
}
