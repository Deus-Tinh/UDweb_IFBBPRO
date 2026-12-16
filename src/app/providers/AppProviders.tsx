import type { ReactNode } from 'react';

export interface AppProvidersProps {
  children: ReactNode;
}

/**
 * Nơi tập trung các Provider cấp ứng dụng (Auth, Theme, QueryClient...)
 * khi các module tương ứng được triển khai.
 */
export function AppProviders({ children }: AppProvidersProps) {
  return <>{children}</>;
}
