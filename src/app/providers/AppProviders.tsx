import type { ReactNode } from 'react';
import { MotionConfig } from 'motion/react';
import { AuthProvider } from '@/features/auth';

export interface AppProvidersProps {
  children: ReactNode;
}

/**
 * Nơi tập trung các Provider cấp ứng dụng (AuthProvider, MotionConfig...).
 */
export function AppProviders({ children }: AppProvidersProps) {
  return (
    <MotionConfig reducedMotion="user">
      <AuthProvider>{children}</AuthProvider>
    </MotionConfig>
  );
}
