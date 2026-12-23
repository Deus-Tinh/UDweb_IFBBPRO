import { useMemo, useState } from 'react';
import {
  ArrowRight,
  CaretDown,
  EnvelopeSimple,
  MagnifyingGlass,
  PhoneCall,
  Question,
} from '@phosphor-icons/react';
import { PortalPageHero } from '@/layouts/static/components/PortalPageHero';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { BRAND_CONTACT, SUPPORT_CHANNELS } from '@/layouts/static/data/portalData';
import { SUPPORT_FAQS, SUPPORT_WORKFLOW_STEPS } from '@/layouts/static/data/portalPagesData';
import type { PortalFaqItem } from '@/layouts/static/data/portalPagesData';

type FaqCategoryFilter = 'Tất cả' | PortalFaqItem['category'];

const FAQ_CATEGORIES: readonly FaqCategoryFilter[] = [
  'Tất cả',
  'Tuyển sinh',
  'Khóa học & Lịch học',
  'Lịch thi & Kết quả',
  'Học phí & Bảo lưu',
];

const SUPPORT_HERO_STATS = [
  { value: '04', label: 'Bộ phận chuyên trách' },
  { value: '24h', label: 'Thời gian phản hồi' },
  { value: 'T2–CN', label: 'Hỗ trợ xuyên suốt' },
];

const SUPPORT_BREADCRUMB = [{ label: 'Trang chủ', href: '/' }, { label: 'Hỗ trợ' }];

export function SupportPortalView() {
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<FaqCategoryFilter>('Tất cả');
  const [openFaqId, setOpenFaqId] = useState<string | null>(SUPPORT_FAQS[0]?.id ?? null);

  const filteredFaqs = useMemo(() => {
    const normalized = searchQuery.trim().toLowerCase();
    return SUPPORT_FAQS.filter((faq) => {
      const matchCategory = selectedCategory === 'Tất cả' || faq.category === selectedCategory;
      const matchQuery =
        !normalized ||
        faq.question.toLowerCase().includes(normalized) ||
        faq.answer.toLowerCase().includes(normalized) ||
        faq.category.toLowerCase().includes(normalized);
      return matchCategory && matchQuery;
    });
  }, [searchQuery, selectedCategory]);

  const hasActiveFilter = searchQuery.trim().length > 0 || selectedCategory !== 'Tất cả';

  const handleResetFilters = () => {
    setSearchQuery('');
    setSelectedCategory('Tất cả');
  };

  const handleToggleFaq = (id: string) => {
    setOpenFaqId((prev) => (prev === id ? null : id));
  };

  return (
    <>
      <PortalPageHero
        variant="blue"
        eyebrow="TRUNG TÂM HỖ TRỢ HỌC VIÊN"
        title="Kênh hỗ trợ học vụ, lịch thi & tuyển sinh"
        subtitle="Kết nối đúng đầu mối chuyên trách để giải đáp nhanh về lộ trình học, thủ tục chuyển ca, bảo lưu, học phí và thông tin khảo thí tại IFBBPRO."
        stats={SUPPORT_HERO_STATS}
        breadcrumbItems={SUPPORT_BREADCRUMB}
      />

      {/* 4 kênh hỗ trợ chuyên trách */}
      <section className="portal-section">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <span className="portal-eyebrow">ĐẦU MỐI TIẾP NHẬN</span>
              <h2 className="portal-section__title">
                Các bộ phận hỗ trợ trực tuyến &amp; trực tiếp
              </h2>
              <p className="portal-section__desc">
                Chọn đúng phòng ban theo nhu cầu để được chuyên viên phản hồi đầy đủ và nhanh chóng.
              </p>
            </div>
          </div>

          <div className="pp-grid-2">
            {SUPPORT_CHANNELS.map((channel) => (
              <article key={channel.id} className="portal-support-card">
                <div className="portal-support-card__media">
                  <img src={channel.imageUrl} alt={channel.title} />
                  <span className="portal-support-card__dept">{channel.department}</span>
                </div>
                <div className="portal-support-card__body">
                  <h3 className="portal-support-card__title">{channel.title}</h3>
                  <p className="portal-support-card__desc">{channel.detail}</p>
                  <div className="portal-support-card__footer">
                    <span className="portal-support-card__time">{channel.schedule}</span>
                    <PortalSmartLink href={channel.href} className="portal-inline-link">
                      <span>{channel.actionLabel}</span>
                      <ArrowRight size={14} weight="bold" aria-hidden="true" />
                    </PortalSmartLink>
                  </div>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Quy trình hỗ trợ 3 bước */}
      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <span className="portal-eyebrow">QUY TRÌNH XỬ LÝ</span>
              <h2 className="portal-section__title">3 bước gửi yêu cầu hỗ trợ học vụ</h2>
              <p className="portal-section__desc">
                Cung cấp đầy đủ thông tin ngay từ đầu giúp bộ phận học vụ rút ngắn thời gian tra cứu
                và xác nhận.
              </p>
            </div>
          </div>

          <div className="pp-grid-3">
            {SUPPORT_WORKFLOW_STEPS.map((item) => (
              <article key={item.step} className="pp-step-card">
                <span className="pp-step-card__num">{item.step}</span>
                <h3>{item.title}</h3>
                <p>{item.description}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Câu hỏi thường gặp (FAQ) */}
      <section id="faq" className="portal-section">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <span className="portal-eyebrow">HỎI ĐÁP NHANH</span>
              <h2 className="portal-section__title">Câu hỏi thường gặp (FAQ)</h2>
              <p className="portal-section__desc">
                Tìm kiếm theo từ khóa hoặc lọc theo nhóm chủ đề tuyển sinh, khóa học, lịch thi và
                học phí.
              </p>
            </div>
          </div>

          <div className="pp-controls">
            <div className="pp-controls__row">
              <div className="pp-search">
                <MagnifyingGlass
                  size={18}
                  weight="bold"
                  className="pp-search__icon"
                  aria-hidden="true"
                />
                <label htmlFor="faq-search" className="portal-sr-only">
                  Tìm kiếm câu hỏi thường gặp
                </label>
                <input
                  id="faq-search"
                  type="search"
                  className="pp-search__input"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="Tìm kiếm câu hỏi về xếp lớp, học bù, thi thử, bảo lưu..."
                />
              </div>

              {hasActiveFilter && (
                <button type="button" className="pp-reset-btn" onClick={handleResetFilters}>
                  Làm mới bộ lọc
                </button>
              )}
            </div>

            <div className="portal-filter-bar" role="group" aria-label="Lọc câu hỏi theo chủ đề">
              {FAQ_CATEGORIES.map((category) => (
                <button
                  key={category}
                  type="button"
                  className={`portal-filter-btn${selectedCategory === category ? ' is-active' : ''}`}
                  onClick={() => setSelectedCategory(category)}
                  aria-pressed={selectedCategory === category}
                >
                  {category}
                </button>
              ))}
            </div>
          </div>

          <div className="pp-toolbar">
            <span className="pp-toolbar__count">
              Hiển thị <strong>{filteredFaqs.length}</strong> câu hỏi phù hợp
            </span>
          </div>

          {filteredFaqs.length === 0 ? (
            <div className="pp-empty">
              <Question size={36} weight="bold" className="pp-empty__icon" aria-hidden="true" />
              <h3 className="pp-empty__title">Không tìm thấy câu hỏi phù hợp</h3>
              <p className="pp-empty__desc">
                Hãy thử từ khóa khác hoặc gửi trực tiếp câu hỏi qua biểu mẫu liên hệ để chuyên viên
                hỗ trợ.
              </p>
              <button
                type="button"
                className="portal-btn portal-btn--primary"
                onClick={handleResetFilters}
              >
                Xem tất cả câu hỏi
              </button>
            </div>
          ) : (
            <div className="pp-faq-list">
              {filteredFaqs.map((faq) => {
                const isOpen = openFaqId === faq.id;
                const buttonId = `faq-btn-${faq.id}`;
                const panelId = `faq-panel-${faq.id}`;

                return (
                  <article key={faq.id} className="pp-faq-item">
                    <h3>
                      <button
                        id={buttonId}
                        type="button"
                        className="pp-faq-item__btn"
                        aria-expanded={isOpen}
                        aria-controls={panelId}
                        onClick={() => handleToggleFaq(faq.id)}
                      >
                        <span>
                          <span
                            className="portal-mono-code"
                            style={{ display: 'block', marginBottom: '0.2rem' }}
                          >
                            {faq.category}
                          </span>
                          {faq.question}
                        </span>
                        <CaretDown
                          size={18}
                          weight="bold"
                          className="pp-faq-item__icon"
                          style={{
                            transform: isOpen ? 'rotate(180deg)' : 'rotate(0deg)',
                            transition: 'transform 150ms ease',
                          }}
                          aria-hidden="true"
                        />
                      </button>
                    </h3>
                    <div
                      id={panelId}
                      role="region"
                      aria-labelledby={buttonId}
                      className="pp-faq-item__panel"
                      hidden={!isOpen}
                    >
                      <p style={{ margin: 0 }}>{faq.answer}</p>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>
      </section>

      {/* CTA cuối trang */}
      <section className="portal-dark-cta">
        <div className="portal-container portal-dark-cta__inner">
          <div>
            <h2 className="portal-dark-cta__title">
              Chưa tìm thấy thông tin bạn cần? Liên hệ trực tiếp với IFBBPRO
            </h2>
            <p className="portal-dark-cta__desc">
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}>
                <PhoneCall size={15} weight="bold" aria-hidden="true" />
                <span>Hotline: </span>
                <PortalSmartLink href={BRAND_CONTACT.hotlineHref} style={{ color: '#facc15' }}>
                  <strong>{BRAND_CONTACT.hotline}</strong>
                </PortalSmartLink>
              </span>
              {' | '}
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}>
                <EnvelopeSimple size={15} weight="bold" aria-hidden="true" />
                <span>Email: </span>
                <PortalSmartLink
                  href={`mailto:${BRAND_CONTACT.email}`}
                  style={{ color: '#facc15' }}
                >
                  <strong>{BRAND_CONTACT.email}</strong>
                </PortalSmartLink>
              </span>
            </p>
          </div>
          <div className="portal-dark-cta__actions">
            <PortalSmartLink
              href="/contact#consultation-form"
              className="portal-btn portal-btn--primary-lg"
            >
              <span>Gửi yêu cầu hỗ trợ</span>
              <ArrowRight size={15} weight="bold" aria-hidden="true" />
            </PortalSmartLink>
            <PortalSmartLink
              href={BRAND_CONTACT.hotlineHref}
              className="portal-btn portal-btn--ghost-light"
            >
              Gọi {BRAND_CONTACT.hotline}
            </PortalSmartLink>
          </div>
        </div>
      </section>
    </>
  );
}
