import type { ReactNode } from 'react';
import { AuthProvider } from '@/features/auth';

export interface AppProvidersProps {
  children: ReactNode;
}

/**
 * Nơi tập trung các Provider cấp ứng dụng (AuthProvider, Theme, QueryClient...).
 */
export function AppProviders({ children }: AppProvidersProps) {
  return <AuthProvider>{children}</AuthProvider>;
}
