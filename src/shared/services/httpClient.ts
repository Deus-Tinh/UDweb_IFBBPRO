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

export interface DownloadResult {
  blob: Blob;
  filename: string | null;
  contentType: string;
}

function parseFilenameFromDisposition(disposition: string | null): string | null {
  if (!disposition) return null;
  const utf8Match = /filename\*=UTF-8''([^;\s]+)/i.exec(disposition);
  if (utf8Match?.[1]) {
    try {
      return decodeURIComponent(utf8Match[1]);
    } catch {
      return utf8Match[1];
    }
  }
  const plainMatch = /filename="?([^";]+)"?/i.exec(disposition);
  return plainMatch?.[1]?.trim() || null;
}

export async function httpDownload(
  endpoint: string,
  options: Omit<RequestOptions, 'body'> = {},
): Promise<DownloadResult> {
  const { apiBaseUrl } = getAppConfig();
  const normalizedBase = apiBaseUrl.replace(/\/+$/, '');
  const normalizedEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const { headers, skipAuth = false, ...rest } = options;

  const authToken = !skipAuth && registeredTokenProvider ? registeredTokenProvider() : null;
  const mergedHeaders: Record<string, string> = {};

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
    });
  } catch {
    throw new HttpClientError(
      `Không kết nối được tới API (${normalizedBase}). Hãy kiểm tra Backend Python FastAPI (backend-py/start-dev.ps1) & MySQL trên XAMPP đã bật chưa.`,
      0,
    );
  }

  if (!response.ok) {
    const isJson = response.headers.get('content-type')?.includes('application/json');
    const payload = isJson ? ((await response.json()) as ApiErrorPayload) : undefined;
    throw new HttpClientError(
      payload?.message || `Tải tệp thất bại với mã trạng thái ${response.status}`,
      response.status,
      payload,
    );
  }

  const blob = await response.blob();
  return {
    blob,
    filename: parseFilenameFromDisposition(response.headers.get('content-disposition')),
    contentType: response.headers.get('content-type') || 'application/octet-stream',
  };
}

export async function httpDownloadBlob(endpoint: string): Promise<Blob> {
  const result = await httpDownload(endpoint, { method: 'GET' });
  return result.blob;
}
