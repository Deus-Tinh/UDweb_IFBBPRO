import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FocusEvent,
  type KeyboardEvent,
  type PointerEvent,
  type TransitionEvent,
} from 'react';
import { ArrowRight, CaretLeft, CaretRight } from '@phosphor-icons/react';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { HERO_SLIDES, type HeroSlideItem } from '@/layouts/static/data/portalData';
import { ROUTES } from '@/shared/constants';

const AUTOPLAY_MS = 5000;
const SNAP_FALLBACK_MS = 700;
const SWIPE_THRESHOLD_PX = 48;
const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)';

interface DisplaySlide {
  slide: HeroSlideItem;
  key: string;
  isClone: boolean;
  realIndex: number;
  isRealFirstSlide: boolean;
}

const SLIDE_COUNT = HERO_SLIDES.length;
const HAS_LOOP = SLIDE_COUNT > 1;
const DISPLAY_SLIDES: DisplaySlide[] = (() => {
  if (SLIDE_COUNT === 0) {
    return [];
  }
  const realSlides: DisplaySlide[] = HERO_SLIDES.map((slide, index) => ({
    slide,
    key: slide.id,
    isClone: false,
    realIndex: index,
    isRealFirstSlide: index === 0,
  }));
  if (!HAS_LOOP) {
    return realSlides;
  }
  const firstSlide = HERO_SLIDES[0];
  const lastSlide = HERO_SLIDES[SLIDE_COUNT - 1];
  return [
    {
      slide: lastSlide,
      key: `clone-start-${lastSlide.id}`,
      isClone: true,
      realIndex: SLIDE_COUNT - 1,
      isRealFirstSlide: false,
    },
    ...realSlides,
    {
      slide: firstSlide,
      key: `clone-end-${firstSlide.id}`,
      isClone: true,
      realIndex: 0,
      isRealFirstSlide: false,
    },
  ];
})();

export function HeroAndPromoSection() {
  const slideCount = SLIDE_COUNT;
  const hasLoop = HAS_LOOP;
  const [trackIndex, setTrackIndex] = useState(hasLoop ? 1 : 0);
  const [isSnapping, setIsSnapping] = useState(false);
  const [hoverPaused, setHoverPaused] = useState(false);
  const [focusPaused, setFocusPaused] = useState(false);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState<boolean>(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return false;
    }
    return window.matchMedia(REDUCED_MOTION_QUERY).matches;
  });

  const timerRef = useRef<number | null>(null);
  const remainingMsRef = useRef<number>(AUTOPLAY_MS);
  const startedAtRef = useRef<number | null>(null);
  const snapTimeoutRef = useRef<number | null>(null);
  const snapRaf1Ref = useRef<number | null>(null);
  const snapRaf2Ref = useRef<number | null>(null);
  const swipeStartRef = useRef<{ pointerId: number; x: number; y: number } | null>(null);
  const lastPointerTypeRef = useRef<string>('mouse');

  const maxTrackIndex = hasLoop ? slideCount + 1 : 0;
  const safeTrackIndex = hasLoop ? Math.min(Math.max(trackIndex, 0), maxTrackIndex) : 0;
  const activeIndex = hasLoop ? (safeTrackIndex - 1 + slideCount) % slideCount : 0;
  const isOnClone = hasLoop && (safeTrackIndex === 0 || safeTrackIndex === slideCount + 1);
  const effectivePaused = hoverPaused || focusPaused || prefersReducedMotion || slideCount <= 1;

  const clearSnapTimers = useCallback(() => {
    if (snapTimeoutRef.current !== null) {
      window.clearTimeout(snapTimeoutRef.current);
      snapTimeoutRef.current = null;
    }
    if (snapRaf1Ref.current !== null) {
      window.cancelAnimationFrame(snapRaf1Ref.current);
      snapRaf1Ref.current = null;
    }
    if (snapRaf2Ref.current !== null) {
      window.cancelAnimationFrame(snapRaf2Ref.current);
      snapRaf2Ref.current = null;
    }
  }, []);

  useEffect(() => clearSnapTimers, [clearSnapTimers]);

  const snapFromClone = useCallback(
    (cloneTrackIndex: number) => {
      if (!hasLoop) return;
      const target =
        cloneTrackIndex === 0 ? slideCount : cloneTrackIndex === slideCount + 1 ? 1 : null;
      if (target === null) return;

      clearSnapTimers();
      setIsSnapping(true);
      setTrackIndex(target);

      snapRaf1Ref.current = window.requestAnimationFrame(() => {
        snapRaf1Ref.current = null;
        snapRaf2Ref.current = window.requestAnimationFrame(() => {
          snapRaf2Ref.current = null;
          setIsSnapping(false);
        });
      });
    },
    [clearSnapTimers, hasLoop, slideCount],
  );

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return;
    }
    const mediaQuery = window.matchMedia(REDUCED_MOTION_QUERY);
    const handleChange = (event: MediaQueryListEvent) => {
      setPrefersReducedMotion(event.matches);
    };
    mediaQuery.addEventListener('change', handleChange);
    return () => mediaQuery.removeEventListener('change', handleChange);
  }, []);

  useEffect(() => {
    if (!isOnClone) {
      return;
    }
    const delay = prefersReducedMotion ? 0 : SNAP_FALLBACK_MS;
    const timeoutId = window.setTimeout(() => {
      snapTimeoutRef.current = null;
      snapFromClone(safeTrackIndex);
    }, delay);
    snapTimeoutRef.current = timeoutId;

    return () => {
      window.clearTimeout(timeoutId);
      if (snapTimeoutRef.current === timeoutId) {
        snapTimeoutRef.current = null;
      }
    };
  }, [isOnClone, prefersReducedMotion, safeTrackIndex, snapFromClone]);

  useEffect(() => {
    if (effectivePaused || slideCount <= 1) {
      return;
    }

    startedAtRef.current = Date.now();
    const delay = remainingMsRef.current;

    const timeoutId = window.setTimeout(() => {
      timerRef.current = null;
      startedAtRef.current = null;
      remainingMsRef.current = AUTOPLAY_MS;
      setTrackIndex((prev) => (prev >= slideCount + 1 ? prev : prev + 1));
    }, delay);

    timerRef.current = timeoutId;

    return () => {
      window.clearTimeout(timeoutId);
      if (timerRef.current === timeoutId) {
        timerRef.current = null;
      }
      if (startedAtRef.current !== null) {
        const elapsed = Date.now() - startedAtRef.current;
        remainingMsRef.current = Math.max(0, remainingMsRef.current - elapsed);
        startedAtRef.current = null;
      }
    };
  }, [activeIndex, effectivePaused, slideCount]);

  const resetAutoplayTimer = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    startedAtRef.current = null;
    remainingMsRef.current = AUTOPLAY_MS;
  }, []);

  const handlePrev = useCallback(() => {
    if (slideCount <= 1 || isSnapping) return;
    if (prefersReducedMotion) {
      resetAutoplayTimer();
      setTrackIndex(((activeIndex - 1 + slideCount) % slideCount) + 1);
      return;
    }
    if (safeTrackIndex <= 0) return;
    resetAutoplayTimer();
    setTrackIndex((prev) => Math.max(0, prev - 1));
  }, [
    activeIndex,
    isSnapping,
    prefersReducedMotion,
    resetAutoplayTimer,
    safeTrackIndex,
    slideCount,
  ]);

  const handleNext = useCallback(() => {
    if (slideCount <= 1 || isSnapping) return;
    if (prefersReducedMotion) {
      resetAutoplayTimer();
      setTrackIndex(((activeIndex + 1) % slideCount) + 1);
      return;
    }
    if (safeTrackIndex >= slideCount + 1) return;
    resetAutoplayTimer();
    setTrackIndex((prev) => Math.min(slideCount + 1, prev + 1));
  }, [
    activeIndex,
    isSnapping,
    prefersReducedMotion,
    resetAutoplayTimer,
    safeTrackIndex,
    slideCount,
  ]);

  const handleTrackTransitionEnd = (event: TransitionEvent<HTMLDivElement>) => {
    if (event.target !== event.currentTarget || event.propertyName !== 'transform') {
      return;
    }
    if (isOnClone) {
      snapFromClone(safeTrackIndex);
    }
  };

  const handleMouseEnter = () => {
    if (lastPointerTypeRef.current !== 'touch') {
      setHoverPaused(true);
    }
  };

  const handleMouseLeave = () => {
    setHoverPaused(false);
  };

  const handlePointerMove = (event: PointerEvent<HTMLElement>) => {
    if (event.pointerType === 'mouse') {
      lastPointerTypeRef.current = 'mouse';
    }
  };

  const handleFocusCapture = () => {
    setFocusPaused(true);
  };

  const handleBlurCapture = (event: FocusEvent<HTMLElement>) => {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
      setFocusPaused(false);
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.altKey || event.ctrlKey || event.metaKey || slideCount <= 1) {
      return;
    }
    if (event.key === 'ArrowLeft') {
      event.preventDefault();
      handlePrev();
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      handleNext();
    }
  };

  const handlePointerDown = (event: PointerEvent<HTMLDivElement>) => {
    lastPointerTypeRef.current = event.pointerType;
    if (event.pointerType === 'touch') {
      setHoverPaused(false);
    }
    const target = event.target;
    if (target instanceof Element && target.closest('a, button')) {
      swipeStartRef.current = null;
      return;
    }
    if (event.pointerType === 'mouse' && event.button !== 0) {
      swipeStartRef.current = null;
      return;
    }
    swipeStartRef.current = {
      pointerId: event.pointerId,
      x: event.clientX,
      y: event.clientY,
    };
  };

  const handlePointerUp = (event: PointerEvent<HTMLDivElement>) => {
    const start = swipeStartRef.current;
    if (!start || start.pointerId !== event.pointerId) return;
    swipeStartRef.current = null;

    if (slideCount <= 1) return;
    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;
    if (Math.abs(dx) >= SWIPE_THRESHOLD_PX && Math.abs(dx) > Math.abs(dy)) {
      if (dx < 0) {
        handleNext();
      } else {
        handlePrev();
      }
    }
  };

  const handlePointerCancel = (event: PointerEvent<HTMLDivElement>) => {
    if (swipeStartRef.current?.pointerId === event.pointerId) {
      swipeStartRef.current = null;
    }
  };

  const heroClassName = [
    'portal-hero',
    effectivePaused ? 'is-paused' : '',
    prefersReducedMotion ? 'is-reduced-motion' : '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <>
      {slideCount > 0 ? (
        <section
          id="hero-portal"
          className={heroClassName}
          aria-roledescription="carousel"
          aria-label="Chương trình nổi bật IFBBPRO"
          tabIndex={0}
          onMouseEnter={handleMouseEnter}
          onMouseLeave={handleMouseLeave}
          onPointerMove={handlePointerMove}
          onFocusCapture={handleFocusCapture}
          onBlurCapture={handleBlurCapture}
          onKeyDown={handleKeyDown}
        >
          <div
            className="portal-hero__viewport"
            onPointerDown={handlePointerDown}
            onPointerUp={handlePointerUp}
            onPointerCancel={handlePointerCancel}
          >
            <div
              className={`portal-hero__track${isSnapping ? ' is-snapping' : ''}`}
              style={{ transform: `translateX(-${safeTrackIndex * 100}%)` }}
              onTransitionEnd={handleTrackTransitionEnd}
            >
              {DISPLAY_SLIDES.map((item, trackPos) => {
                const isActiveTrackSlide = trackPos === safeTrackIndex;
                const { slide } = item;
                return (
                  <article
                    key={item.key}
                    className={`portal-hero__slide${isActiveTrackSlide ? ' is-active' : ''}`}
                    role="group"
                    aria-roledescription="slide"
                    aria-label={`${item.realIndex + 1} / ${slideCount}: ${slide.title}`}
                    aria-hidden={item.isClone || !isActiveTrackSlide}
                  >
                    <img
                      src={slide.imageUrl}
                      alt={slide.imageAlt}
                      className="portal-hero__bg-img"
                      loading={item.isClone || item.isRealFirstSlide ? 'eager' : 'lazy'}
                      draggable={false}
                    />
                    <div className="portal-hero__scrim" aria-hidden="true" />
                    <div className="portal-container portal-hero__slide-inner">
                      <div className="portal-hero__content">
                        <span className="portal-eyebrow portal-eyebrow--light">
                          {slide.eyebrow}
                        </span>
                        {item.isRealFirstSlide ? (
                          <h1 className="portal-hero__title">{slide.title}</h1>
                        ) : (
                          <h2 className="portal-hero__title">{slide.title}</h2>
                        )}
                        <p className="portal-hero__subtitle">{slide.subtitle}</p>
                        <div className="portal-hero__actions">
                          <PortalSmartLink
                            href={slide.primaryCtaHref}
                            className="portal-btn portal-btn--primary-lg"
                            tabIndex={!item.isClone && isActiveTrackSlide ? 0 : -1}
                          >
                            <span>{slide.primaryCtaLabel}</span>
                            <ArrowRight size={16} weight="bold" aria-hidden="true" />
                          </PortalSmartLink>
                          <PortalSmartLink
                            href={slide.secondaryCtaHref}
                            className="portal-btn portal-btn--ghost-light"
                            tabIndex={!item.isClone && isActiveTrackSlide ? 0 : -1}
                          >
                            {slide.secondaryCtaLabel}
                          </PortalSmartLink>
                        </div>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>

            {slideCount > 1 ? (
              <>
                <button
                  type="button"
                  className="portal-icon-btn portal-icon-btn--dark portal-hero__arrow portal-hero__arrow--prev"
                  onClick={handlePrev}
                  aria-label="Slide trước"
                >
                  <CaretLeft size={18} weight="bold" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  className="portal-icon-btn portal-icon-btn--dark portal-hero__arrow portal-hero__arrow--next"
                  onClick={handleNext}
                  aria-label="Slide kế tiếp"
                >
                  <CaretRight size={18} weight="bold" aria-hidden="true" />
                </button>
              </>
            ) : null}
          </div>
        </section>
      ) : null}

      {/* Thanh CTA nổi bật ngay dưới Hero */}
      <section className="portal-cta-strip" aria-label="Đăng ký tư vấn nhanh">
        <div className="portal-container portal-cta-strip__inner">
          <p className="portal-cta-strip__text">
            <strong>Đăng ký kiểm tra đầu vào TOEIC / IELTS / Nhật - Hàn - Trung miễn phí</strong> —
            Nhận lộ trình học và báo giá ưu đãi trong 24 giờ.
          </p>
          <PortalSmartLink
            href={`${ROUTES.CONTACT}#consultation-form`}
            className="portal-btn portal-btn--white"
          >
            <span>ĐĂNG KÝ NGAY</span>
            <ArrowRight size={15} weight="bold" aria-hidden="true" />
          </PortalSmartLink>
        </div>
      </section>
    </>
  );
}
