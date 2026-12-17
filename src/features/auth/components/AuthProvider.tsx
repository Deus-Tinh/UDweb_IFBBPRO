import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { AuthContext } from '@/features/auth/components/AuthContext';
import {
  clearStoredAccessToken,
  fetchMeRequest,
  getStoredAccessToken,
  loginRequest,
  logoutRequest,
  setStoredAccessToken,
} from '@/features/auth/services/authService';
import type { AuthUser, LoginPayload } from '@/features/auth/types/auth.types';
import { registerAuthTokenProvider } from '@/shared/services';

registerAuthTokenProvider(getStoredAccessToken);

export interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(() => Boolean(getStoredAccessToken()));

  const refreshUser = useCallback(async () => {
    const token = getStoredAccessToken();
    if (!token) {
      setUser(null);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    try {
      const current = await fetchMeRequest();
      setUser(current);
    } catch {
      clearStoredAccessToken();
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    const token = getStoredAccessToken();
    if (!token) {
      return;
    }

    let cancelled = false;
    void fetchMeRequest()
      .then((current) => {
        if (!cancelled) {
          setUser(current);
        }
      })
      .catch(() => {
        if (!cancelled) {
          clearStoredAccessToken();
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (payload: LoginPayload): Promise<AuthUser> => {
    const result = await loginRequest(payload);
    setStoredAccessToken(result.token);
    setUser(result.user);
    return result.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      if (getStoredAccessToken()) {
        await logoutRequest();
      }
    } catch {
      // Clear local session even if server is temporarily unreachable.
    } finally {
      clearStoredAccessToken();
      setUser(null);
    }
  }, []);

  const value = useMemo(
    () => ({
      user,
      isLoading,
      isAuthenticated: Boolean(user),
      login,
      logout,
      refreshUser,
    }),
    [user, isLoading, login, logout, refreshUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
