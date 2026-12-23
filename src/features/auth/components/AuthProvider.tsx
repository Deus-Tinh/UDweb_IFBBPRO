import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { AuthContext } from '@/features/auth/components/AuthContext';
import {
  clearStoredAccessToken,
  fetchMeRequest,
  getStoredAccessToken,
  loginRequest,
  logoutRequest,
  registerRequest,
  setStoredAccessToken,
  shouldClearAccessTokenOnHydrateError,
} from '@/features/auth/services/authService';
import type {
  AuthUser,
  LoginPayload,
  RegisterOutcome,
  RegisterPayload,
} from '@/features/auth/types/auth.types';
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
    } catch (error) {
      if (shouldClearAccessTokenOnHydrateError(error)) {
        clearStoredAccessToken();
      }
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
      .catch((error: unknown) => {
        if (!cancelled) {
          if (shouldClearAccessTokenOnHydrateError(error)) {
            clearStoredAccessToken();
          }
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

  const register = useCallback(async (payload: RegisterPayload): Promise<RegisterOutcome> => {
    const result = await registerRequest(payload);
    if (result.data.status === 'ACTIVE') {
      setStoredAccessToken(result.data.token);
      setUser(result.data.user);
      return {
        status: 'ACTIVE',
        user: result.data.user,
        expiresAt: null,
        message: result.message,
      };
    }

    return {
      status: 'PENDING_VERIFICATION',
      user: null,
      expiresAt: result.data.expiresAt,
      message: result.message,
    };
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

  const applySessionUpdate = useCallback((nextUser: AuthUser, nextToken?: string) => {
    // Persist new JWT BEFORE updating React state or allowing any subsequent /auth/me call
    if (nextToken) {
      setStoredAccessToken(nextToken);
    }
    setUser(nextUser);
  }, []);

  const value = useMemo(
    () => ({
      user,
      isLoading,
      isAuthenticated: Boolean(user),
      login,
      register,
      logout,
      refreshUser,
      applySessionUpdate,
    }),
    [user, isLoading, login, register, logout, refreshUser, applySessionUpdate],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
