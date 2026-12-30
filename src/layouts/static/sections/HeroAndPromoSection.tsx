import { useEffect, useState } from 'react';
import { ArrowRight } from '@phosphor-icons/react';
import { HERO_SLIDES } from '@/layouts/static/data/portalData';
import { ScrollReveal } from '@/shared/components';

const AUTOPLAY_MS = 5000;

export function HeroAndPromoSection() {
  const [activeIndex, setActiveIndex] = useState(0);
  const [hasFocus, setHasFocus] = useState(false);

  useEffect(() => {
    if (hasFocus || HERO_SLIDES.length < 2) return;
    const timer = window.setInterval(() => {
      setActiveIndex((index) => (index + 1) % HERO_SLIDES.length);
    }, AUTOPLAY_MS);
    return () => window.clearInterval(timer);
  }, [hasFocus]);

  return (
    <>
      <section
        id="hero-portal"
        className="portal-hero"
        aria-label="Thông tin nổi bật"
        aria-roledescription="Trình chiếu"
        onFocus={() => setHasFocus(true)}
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setHasFocus(false);
        }}
      >
        <div className="portal-container portal-hero__slides">
          {HERO_SLIDES.map((slide, index) => (
            <div key={slide.id} className="portal-hero__grid" inert={index !== activeIndex}>
              <div className="portal-hero__content">
                <span className="portal-eyebrow portal-eyebrow--light">{slide.eyebrow}</span>
                <h1 className="portal-hero__title">{slide.title}</h1>
                <p className="portal-hero__subtitle">{slide.subtitle}</p>
                <div className="portal-hero__actions">
                  <a href={slide.primaryCtaHref} className="portal-btn portal-btn--primary-lg">
                    <span>{slide.primaryCtaLabel}</span>
                    <ArrowRight size={16} weight="bold" aria-hidden="true" />
                  </a>
                  <a href={slide.secondaryCtaHref} className="portal-btn portal-btn--ghost-light">
                    {slide.secondaryCtaLabel}
                  </a>
                </div>
              </div>
              <div className="portal-hero__media">
                <div className="portal-hero__frame">
                  <img src={slide.imageUrl} alt={slide.imageAlt} className="portal-hero__img" />
                  <div className="portal-hero__caption">
                    <span className="portal-mono-tag">{slide.captionCode}</span>
                    <span>{slide.captionText}</span>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Thanh CTA nổi bật ngay dưới Hero */}
      <section className="portal-cta-strip" aria-label="Đăng ký tư vấn nhanh">
        <ScrollReveal className="portal-container portal-cta-strip__inner">
          <p className="portal-cta-strip__text">
            <strong>Đăng ký kiểm tra đầu vào TOEIC / IELTS / Nhật - Hàn - Trung miễn phí</strong> —
            Nhận lộ trình học và báo giá ưu đãi trong 24 giờ.
          </p>
          <a href="#consultation-register" className="portal-btn portal-btn--white">
            <span>ĐĂNG KÝ NGAY</span>
            <ArrowRight size={15} weight="bold" aria-hidden="true" />
          </a>
        </ScrollReveal>
      </section>
    </>
  );
}
