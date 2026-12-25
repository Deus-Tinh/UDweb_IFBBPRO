import { useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight } from '@phosphor-icons/react';
import { HERO_SLIDES } from '@/layouts/static/data/portalData';

export function HeroAndPromoSection() {
  const [activeIndex, setActiveIndex] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    const timer = window.setInterval(() => {
      setActiveIndex((prev) => (prev + 1) % HERO_SLIDES.length);
    }, 6500);
    return () => window.clearInterval(timer);
  }, [paused]);

  const current = HERO_SLIDES[activeIndex] ?? HERO_SLIDES[0];

  const handlePrev = () => {
    setActiveIndex((prev) => (prev - 1 + HERO_SLIDES.length) % HERO_SLIDES.length);
  };

  const handleNext = () => {
    setActiveIndex((prev) => (prev + 1) % HERO_SLIDES.length);
  };

  return (
    <>
      <section
        id="hero-portal"
        className="portal-hero"
        onMouseEnter={() => setPaused(true)}
        onMouseLeave={() => setPaused(false)}
      >
        <div className="portal-container portal-hero__grid">
          <div className="portal-hero__content">
            <span className="portal-eyebrow portal-eyebrow--light">{current.eyebrow}</span>
            <h1 className="portal-hero__title">{current.title}</h1>
            <p className="portal-hero__subtitle">{current.subtitle}</p>

            <div className="portal-hero__actions">
              <a href={current.primaryCtaHref} className="portal-btn portal-btn--primary-lg">
                <span>{current.primaryCtaLabel}</span>
                <ArrowRight size={16} weight="bold" aria-hidden="true" />
              </a>
              <a href={current.secondaryCtaHref} className="portal-btn portal-btn--ghost-light">
                {current.secondaryCtaLabel}
              </a>
            </div>

            <div className="portal-hero__controls" aria-label="Điều khiển slide giới thiệu">
              <div className="portal-hero__dots" role="tablist">
                {HERO_SLIDES.map((slide, index) => (
                  <button
                    key={slide.id}
                    type="button"
                    role="tab"
                    aria-selected={index === activeIndex}
                    aria-label={`Slide ${index + 1}: ${slide.title}`}
                    className={`portal-hero__dot${index === activeIndex ? ' is-active' : ''}`}
                    onClick={() => setActiveIndex(index)}
                  />
                ))}
              </div>
              <div className="portal-hero__arrows">
                <button
                  type="button"
                  className="portal-icon-btn portal-icon-btn--dark"
                  onClick={handlePrev}
                  aria-label="Slide trước"
                >
                  <ArrowLeft size={16} weight="bold" />
                </button>
                <button
                  type="button"
                  className="portal-icon-btn portal-icon-btn--dark"
                  onClick={handleNext}
                  aria-label="Slide kế tiếp"
                >
                  <ArrowRight size={16} weight="bold" />
                </button>
              </div>
            </div>
          </div>

          <div className="portal-hero__media">
            <div className="portal-hero__frame">
              <img src={current.imageUrl} alt={current.imageAlt} className="portal-hero__img" />
              <div className="portal-hero__caption">
                <span className="portal-mono-tag">{current.captionCode}</span>
                <span>{current.captionText}</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Thanh CTA nổi bật ngay dưới Hero */}
      <section className="portal-cta-strip" aria-label="Đăng ký tư vấn nhanh">
        <div className="portal-container portal-cta-strip__inner">
          <p className="portal-cta-strip__text">
            <strong>Đăng ký kiểm tra đầu vào TOEIC / IELTS / Nhật - Hàn - Trung miễn phí</strong> —
            Nhận lộ trình học và báo giá ưu đãi trong 24 giờ.
          </p>
          <a href="#consultation-register" className="portal-btn portal-btn--white">
            <span>ĐĂNG KÝ NGAY</span>
            <ArrowRight size={15} weight="bold" aria-hidden="true" />
          </a>
        </div>
      </section>
    </>
  );
}
