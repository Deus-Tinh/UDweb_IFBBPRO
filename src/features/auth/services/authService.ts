import type { AuthUser, LoginPayload, LoginResponseData } from '@/features/auth/types/auth.types';
import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';

const TOKEN_STORAGE_KEY = 'ifbbpro_access_token';

export function getStoredAccessToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredAccessToken(token: string): void {
  try {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } catch {
    // Ignore storage restriction errors in private browsing modes.
  }
}

export function clearStoredAccessToken(): void {
  try {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage restriction errors.
  }
}

export async function loginRequest(payload: LoginPayload): Promise<LoginResponseData> {
  const response = await httpRequest<ApiResponse<LoginResponseData>>('/auth/login', {
    method: 'POST',
    body: payload,
    skipAuth: true,
  });
  return response.data;
}

export async function fetchMeRequest(): Promise<AuthUser> {
  const response = await httpRequest<ApiResponse<{ user: AuthUser }>>('/auth/me', {
    method: 'GET',
  });
  return response.data.user;
}

export async function logoutRequest(): Promise<void> {
  await httpRequest<ApiResponse<{ loggedOut: boolean }>>('/auth/logout', {
    method: 'POST',
  });
}
