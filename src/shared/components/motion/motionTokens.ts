export const SHADCN_EASE = [0.22, 1, 0.36, 1] as const;

export const SHADCN_SPRING = {
  type: 'spring' as const,
  stiffness: 460,
  damping: 36,
  mass: 0.75,
};

export const SHADCN_POPOVER_TRANSITION = {
  duration: 0.16,
  ease: SHADCN_EASE,
};

export const SHADCN_REVEAL_TRANSITION = {
  duration: 0.38,
  ease: SHADCN_EASE,
};
