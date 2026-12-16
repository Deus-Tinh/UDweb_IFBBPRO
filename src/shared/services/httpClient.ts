import type { ApiErrorPayload } from '@/shared/types';
import { getAppConfig } from '@/shared/utils';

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
}

export async function httpRequest<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { apiBaseUrl } = getAppConfig();
  const normalizedBase = apiBaseUrl.replace(/\/+$/, '');
  const normalizedEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const { body, headers, ...rest } = options;

  const response = await fetch(`${normalizedBase}${normalizedEndpoint}`, {
    ...rest,
    headers: {
      'Content-Type': 'application/json',
      ...headers,
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  const isJson = response.headers.get('content-type')?.includes('application/json');
  const data = isJson ? await response.json() : undefined;

  if (!response.ok) {
    const payload = data as ApiErrorPayload | undefined;
    throw new HttpClientError(
      payload?.message || `Request failed with status ${response.status}`,
      response.status,
      payload,
    );
  }

  return data as T;
}
