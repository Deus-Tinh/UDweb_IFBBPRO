import type { ApiErrorPayload } from '@/shared/types';
import { getAppConfig } from '@/shared/utils';

type TokenProvider = () => string | null;

let registeredTokenProvider: TokenProvider | null = null;

export function registerAuthTokenProvider(provider: TokenProvider | null): void {
  registeredTokenProvider = provider;
}

export class HttpClientError extends Error {
  readonly status: number;
  readonly payload?: ApiErrorPayload;

  constructor(message: string, status: number, payload?: ApiErrorPayload) {
    super(message);
    this.name = 'HttpClientError';
    this.status = status;
    this.payload = payload;
  }
}

export interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
  skipAuth?: boolean;
}

export async function httpRequest<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { apiBaseUrl } = getAppConfig();
  const normalizedBase = apiBaseUrl.replace(/\/+$/, '');
  const normalizedEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const { body, headers, skipAuth = false, ...rest } = options;

  const authToken = !skipAuth && registeredTokenProvider ? registeredTokenProvider() : null;

  const mergedHeaders: Record<string, string> = {
    'Content-Type': 'application/json',
  };

  if (authToken) {
    mergedHeaders.Authorization = `Bearer ${authToken}`;
  }

  if (headers) {
    const incoming = new Headers(headers);
    incoming.forEach((value, key) => {
      mergedHeaders[key] = value;
    });
  }

  let response: Response;
  try {
    response = await fetch(`${normalizedBase}${normalizedEndpoint}`, {
      ...rest,
      headers: mergedHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new HttpClientError(
      `Không kết nối được tới API (${normalizedBase}). Hãy kiểm tra Backend Python FastAPI (backend-py/start-dev.ps1) & MySQL trên XAMPP đã bật chưa.`,
      0,
    );
  }

  const isJson = response.headers.get('content-type')?.includes('application/json');
  const data = isJson ? await response.json() : undefined;

  if (!response.ok) {
    const payload = data as ApiErrorPayload | undefined;
    throw new HttpClientError(
      payload?.message || `Yêu cầu thất bại với mã trạng thái ${response.status}`,
      response.status,
      payload,
    );
  }

  return data as T;
}

export async function httpDownloadBlob(endpoint: string): Promise<Blob> {
  const { apiBaseUrl } = getAppConfig();
  const normalizedBase = apiBaseUrl.replace(/\/+$/, '');
  const normalizedEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const authToken = registeredTokenProvider ? registeredTokenProvider() : null;
  const headers: Record<string, string> = {};
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }

  let response: Response;
  try {
    response = await fetch(`${normalizedBase}${normalizedEndpoint}`, {
      method: 'GET',
      headers,
    });
  } catch {
    throw new HttpClientError(`Không kết nối được tới API (${normalizedBase}).`, 0);
  }

  if (!response.ok) {
    const isJson = response.headers.get('content-type')?.includes('application/json');
    const payload = isJson ? ((await response.json()) as ApiErrorPayload) : undefined;
    throw new HttpClientError(
      payload?.message || `Không tải được tệp (mã trạng thái ${response.status}).`,
      response.status,
      payload,
    );
  }

  return response.blob();
}
