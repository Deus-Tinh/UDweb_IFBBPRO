import { createContext } from 'react';
import type {
  AuthUser,
  LoginPayload,
  RegisterOutcome,
  RegisterPayload,
} from '@/features/auth/types/auth.types';

export interface AuthContextValue {
  user: AuthUser | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (payload: LoginPayload) => Promise<AuthUser>;
  register: (payload: RegisterPayload) => Promise<RegisterOutcome>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  applySessionUpdate: (nextUser: AuthUser, nextToken?: string) => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
