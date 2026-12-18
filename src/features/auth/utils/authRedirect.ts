import type { UserRole } from '@/features/auth/types/auth.types';
import { hasAnyRole, WORKSPACE_ROUTE_ROLES } from '@/features/auth/utils/permissions';
import { ROUTES } from '@/shared/constants';

function hasControlCharacters(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i);
    if (code <= 0x1f || code === 0x7f) {
      return true;
    }
  }
  return false;
}

export type AuthModalMode = 'login' | 'register';

let lastRecordedTriggerElement: HTMLElement | null = null;
let manualLogoutPending = false;

export function rememberAuthModalTrigger(element: HTMLElement | null): void {
  lastRecordedTriggerElement = element;
}

export function peekAuthModalTrigger(): HTMLElement | null {
  return lastRecordedTriggerElement;
}

export function markManualLogoutRedirect(): void {
  manualLogoutPending = true;
}

export function isManualLogoutPending(): boolean {
  return manualLogoutPending;
}

export function clearManualLogoutRedirect(): void {
  manualLogoutPending = false;
}

export interface UrlPartsLike {
  pathname: string;
  search: string;
  hash: string;
}

export function parseAuthModalMode(search: string): AuthModalMode | null {
  const params = new URLSearchParams(search);
  const raw = params.get('auth');
  if (raw === 'login' || raw === 'register') {
    return raw;
  }
  return null;
}

/**
 * Xây dựng đường dẫn mở/đóng/chuyển tab Auth Modal trên URL hiện tại,
 * bảo toàn 100% các query parameter khác và hash (#consultation-register...).
 */
export function buildAuthModalHref(location: UrlPartsLike, mode: AuthModalMode | null): string {
  const params = new URLSearchParams(location.search);
  if (mode === null) {
    params.delete('auth');
  } else {
    params.set('auth', mode);
  }
  const nextQuery = params.toString();
  const pathname = location.pathname || ROUTES.HOME;
  const hash = location.hash || '';
  return `${pathname}${nextQuery ? `?${nextQuery}` : ''}${hash}`;
}

/**
 * Chỉ chấp nhận đường dẫn nội bộ hợp lệ bắt đầu bằng đúng một dấu `/`.
 * Chặn tuyệt đối open-redirect (`https://`, `//`, `/\`) và vòng lặp `/login` hoặc `?auth=`.
 */
export function sanitizeInternalReturnPath(from: unknown): string | null {
  if (typeof from !== 'string') {
    return null;
  }
  const trimmed = from.trim();
  if (!trimmed.startsWith('/') || trimmed.startsWith('//') || trimmed.includes('\\')) {
    return null;
  }
  if (hasControlCharacters(trimmed)) {
    return null;
  }

  let parsed: URL;
  try {
    parsed = new URL(trimmed, 'http://ifbbpro.local');
  } catch {
    return null;
  }

  if (parsed.origin !== 'http://ifbbpro.local') {
    return null;
  }

  if (parsed.pathname === ROUTES.LOGIN || parsed.pathname === ROUTES.FORBIDDEN) {
    return null;
  }

  if (parsed.searchParams.has('auth')) {
    return null;
  }

  return `${parsed.pathname}${parsed.search}${parsed.hash}`;
}

interface ProtectedPrefixRule {
  prefix: string;
  allowedRoles: readonly UserRole[];
}

const PROTECTED_ROUTE_RULES: readonly ProtectedPrefixRule[] = [
  { prefix: ROUTES.ADMIN, allowedRoles: WORKSPACE_ROUTE_ROLES.admin },
  { prefix: ROUTES.STAFF, allowedRoles: WORKSPACE_ROUTE_ROLES.staff },
  { prefix: ROUTES.TEACHER, allowedRoles: WORKSPACE_ROUTE_ROLES.teacher },
  { prefix: ROUTES.STUDENT, allowedRoles: WORKSPACE_ROUTE_ROLES.student },
];

export function getRequiredRolesForPath(pathname: string): readonly UserRole[] | null {
  for (const rule of PROTECTED_ROUTE_RULES) {
    if (pathname === rule.prefix || pathname.startsWith(`${rule.prefix}/`)) {
      return rule.allowedRoles;
    }
  }
  return null;
}

export type PostAuthDestination =
  | { type: 'stay' }
  | { type: 'redirect'; to: string }
  | { type: 'forbidden'; attemptedPath: string; requiredRoles: readonly UserRole[] };

/**
 * Quyết định điều hướng sau khi Đăng nhập / Đăng ký thành công theo ngữ cảnh:
 * - Không có state.from (mở từ trang chủ/trang hiện tại): đóng Modal, giữ nguyên trang & vị trí cuộn.
 * - Có state.from nội bộ hợp lệ và đủ quyền: quay lại đúng đường dẫn ban đầu.
 * - Có state.from nội bộ hợp lệ nhưng sai quyền: chuyển thẳng sang /403.
 */
export function resolvePostAuthDestination(role: UserRole, rawFrom: unknown): PostAuthDestination {
  const safeFrom = sanitizeInternalReturnPath(rawFrom);
  if (!safeFrom) {
    return { type: 'stay' };
  }

  const parsed = new URL(safeFrom, 'http://ifbbpro.local');
  const requiredRoles = getRequiredRolesForPath(parsed.pathname);

  if (requiredRoles && !hasAnyRole(role, requiredRoles)) {
    return {
      type: 'forbidden',
      attemptedPath: parsed.pathname,
      requiredRoles,
    };
  }

  return {
    type: 'redirect',
    to: safeFrom,
  };
}
