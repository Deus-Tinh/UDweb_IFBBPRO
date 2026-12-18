import type {
  AuthUser,
  LoginPayload,
  LoginResponseData,
  RegisterPayload,
  RegisterResponseData,
} from '@/features/auth/types/auth.types';
import { HttpClientError, httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';

const TOKEN_STORAGE_KEY = 'ifbbpro_access_token';
const AUTH_REQUEST_TIMEOUT_MS = 12_000;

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

/**
 * Chỉ xóa JWT trong localStorage khi máy chủ từ chối xác thực (401/403).
 * Giữ lại token khi gặp lỗi mạng/timeout/5xx tạm thời (ví dụ MySQL XAMPP đang khởi động lại)
 * để tránh mất oan phiên đăng nhập hợp lệ.
 */
export function shouldClearAccessTokenOnHydrateError(error: unknown): boolean {
  return error instanceof HttpClientError && (error.status === 401 || error.status === 403);
}

async function withAuthTimeout<T>(
  executor: (signal: AbortSignal) => Promise<T>,
  timeoutMs = AUTH_REQUEST_TIMEOUT_MS,
): Promise<T> {
  const controller = new AbortController();
  let didTimeout = false;
  const timerId = window.setTimeout(() => {
    didTimeout = true;
    controller.abort();
  }, timeoutMs);

  try {
    return await executor(controller.signal);
  } catch (error) {
    if (didTimeout) {
      throw new HttpClientError(
        'Yêu cầu xác thực quá thời gian phản hồi (timeout). Vui lòng kiểm tra kết nối máy chủ và thử lại.',
        408,
      );
    }
    throw error;
  } finally {
    window.clearTimeout(timerId);
  }
}

export async function loginRequest(payload: LoginPayload): Promise<LoginResponseData> {
  const response = await withAuthTimeout((signal) =>
    httpRequest<ApiResponse<LoginResponseData>>('/auth/login', {
      method: 'POST',
      body: payload,
      skipAuth: true,
      signal,
    }),
  );
  return response.data;
}

export async function registerRequest(
  payload: RegisterPayload,
): Promise<{ data: RegisterResponseData; message: string }> {
  const response = await withAuthTimeout((signal) =>
    httpRequest<ApiResponse<RegisterResponseData>>('/auth/register', {
      method: 'POST',
      body: payload,
      skipAuth: true,
      signal,
    }),
  );
  return {
    data: response.data,
    message:
      response.message ||
      (response.data.status === 'ACTIVE'
        ? 'Đăng ký tài khoản học viên thành công.'
        : 'Yêu cầu đăng ký đang chờ Giáo vụ xác minh hồ sơ học viên.'),
  };
}

export async function fetchMeRequest(): Promise<AuthUser> {
  const response = await withAuthTimeout((signal) =>
    httpRequest<ApiResponse<{ user: AuthUser }>>('/auth/me', {
      method: 'GET',
      signal,
    }),
  );
  return response.data.user;
}

export async function logoutRequest(): Promise<void> {
  await withAuthTimeout((signal) =>
    httpRequest<ApiResponse<{ loggedOut: boolean }>>('/auth/logout', {
      method: 'POST',
      signal,
    }),
  );
}
