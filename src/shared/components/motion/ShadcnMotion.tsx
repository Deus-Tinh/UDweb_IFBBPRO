import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { animate, motion, useInView, useScroll, useSpring } from 'motion/react';
import { SHADCN_EASE, SHADCN_REVEAL_TRANSITION } from '@/shared/components/motion/motionTokens';

/**
 * Thanh tiến độ cuộn trang mượt dạng spring (shadcn/ui reading progress bar).
 */
export function ScrollProgressBar() {
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, {
    stiffness: 260,
    damping: 32,
    restDelta: 0.001,
  });

  return <motion.div className="shadcn-scroll-progress" style={{ scaleX }} aria-hidden="true" />;
}

export interface ScrollRevealProps {
  children: ReactNode;
  className?: string;
  delay?: number;
  duration?: number;
  distance?: number;
}

/**
 * Khối hiện nội dung đồng bộ khi cuộn trang (fade + trượt dọc nhẹ, không scale gây nhòe chữ).
 */
export function ScrollReveal({
  children,
  className,
  delay = 0,
  duration = SHADCN_REVEAL_TRANSITION.duration,
  distance = 14,
}: ScrollRevealProps) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: distance }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.1 }}
      transition={{ duration, delay, ease: SHADCN_EASE }}
    >
      {children}
    </motion.div>
  );
}

export interface StaggerGridProps {
  children: ReactNode;
  className?: string;
  stagger?: number;
  delayChildren?: number;
}

/**
 * Container kích hoạt hiệu ứng lần lượt đồng đều cho lưới thẻ khi cuộn tới.
 */
export function StaggerGrid({
  children,
  className,
  stagger = 0.045,
  delayChildren = 0.02,
}: StaggerGridProps) {
  return (
    <motion.div
      className={className}
      initial="hidden"
      whileInView="visible"
      viewport={{ once: true, amount: 0.08 }}
      variants={{
        hidden: {},
        visible: {
          transition: {
            staggerChildren: stagger,
            delayChildren,
          },
        },
      }}
    >
      {children}
    </motion.div>
  );
}

export interface StaggerItemProps {
  children: ReactNode;
  className?: string;
}

/**
 * Wrapper item đồng bộ: chỉ chạy opacity + y nhẹ, không scale để tránh giật viền/chữ.
 */
export function StaggerItem({ children, className }: StaggerItemProps) {
  return (
    <motion.div
      className={className}
      variants={{
        hidden: { opacity: 0, y: 14 },
        visible: {
          opacity: 1,
          y: 0,
          transition: SHADCN_REVEAL_TRANSITION,
        },
      }}
    >
      {children}
    </motion.div>
  );
}

interface ParsedStat {
  prefix: string;
  target: number;
  suffix: string;
  useDotSeparator: boolean;
  minDigits: number;
}

function parseStatValue(raw: string): ParsedStat | null {
  const match = raw.match(/^([^0-9]*)([0-9][0-9.]*)(.*)$/);
  if (!match) {
    return null;
  }
  const [, prefix, numPart, suffix] = match;
  const useDotSeparator = numPart.includes('.');
  const digitsOnly = numPart.replace(/\./g, '');
  const target = Number.parseInt(digitsOnly, 10);
  if (Number.isNaN(target)) {
    return null;
  }
  return {
    prefix,
    target,
    suffix,
    useDotSeparator,
    minDigits: !useDotSeparator && numPart.startsWith('0') ? numPart.length : 1,
  };
}

function formatAnimatedStat(current: number, parsed: ParsedStat): string {
  const rounded = Math.round(current);
  const formattedNumber = parsed.useDotSeparator
    ? rounded.toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.')
    : String(rounded).padStart(parsed.minDigits, '0');
  return `${parsed.prefix}${formattedNumber}${parsed.suffix}`;
}

export interface AnimatedStatNumberProps {
  value: string;
  className?: string;
}

/**
 * Đếm số mượt mà khi cuộn tới (hỗ trợ định dạng 15.000+, 98%, 06+, 60+...).
 */
export function AnimatedStatNumber({ value, className }: AnimatedStatNumberProps) {
  const ref = useRef<HTMLElement | null>(null);
  const isInView = useInView(ref, { once: true, amount: 0.4 });
  const [display, setDisplay] = useState<string>(value);

  useEffect(() => {
    const parsed = parseStatValue(value);
    if (!parsed || !isInView) {
      return;
    }

    const controls = animate(0, parsed.target, {
      duration: 0.95,
      ease: SHADCN_EASE,
      onUpdate: (latest) => {
        setDisplay(formatAnimatedStat(latest, parsed));
      },
      onComplete: () => {
        setDisplay(value);
      },
    });

    return () => controls.stop();
  }, [isInView, value]);

  return (
    <strong ref={ref} className={className}>
      {display}
    </strong>
  );
}
