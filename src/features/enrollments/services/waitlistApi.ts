import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  CreateWaitlistPayload,
  PromoteWaitlistPayload,
  PromoteWaitlistResult,
  UpdateWaitlistPayload,
  WaitlistEntryRow,
  WaitlistListResult,
  WaitlistMatchingClass,
  WaitlistShift,
} from '../types/waitlist.types';

export interface WaitlistFilterParams {
  courseId?: number;
  studentId?: number;
  preferredShift?: WaitlistShift | '';
  campusId?: number;
  status?: string;
}

export async function fetchWaitlistEntries(
  filters: WaitlistFilterParams = {},
): Promise<WaitlistListResult> {
  const qs = new URLSearchParams();
  if (filters.courseId) qs.set('courseId', String(filters.courseId));
  if (filters.studentId) qs.set('studentId', String(filters.studentId));
  if (filters.preferredShift) qs.set('preferredShift', filters.preferredShift);
  if (filters.campusId) qs.set('campusId', String(filters.campusId));
  if (filters.status) qs.set('status', filters.status);
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  const res = await httpRequest<ApiResponse<WaitlistListResult>>(`/waitlist${suffix}`);
  return res.data;
}

export async function createWaitlistEntry(
  payload: CreateWaitlistPayload,
): Promise<ApiResponse<WaitlistEntryRow>> {
  return httpRequest<ApiResponse<WaitlistEntryRow>>('/waitlist', {
    method: 'POST',
    body: payload,
  });
}

export async function updateWaitlistEntry(
  entryId: number,
  payload: UpdateWaitlistPayload,
): Promise<ApiResponse<WaitlistEntryRow>> {
  return httpRequest<ApiResponse<WaitlistEntryRow>>(`/waitlist/${entryId}`, {
    method: 'PATCH',
    body: payload,
  });
}

export async function fetchWaitlistMatchingClasses(
  entryId: number,
): Promise<{ entryId: number; classes: WaitlistMatchingClass[] }> {
  const res = await httpRequest<ApiResponse<{ entryId: number; classes: WaitlistMatchingClass[] }>>(
    `/waitlist/${entryId}/matching-classes`,
  );
  return res.data;
}

export async function promoteWaitlistEntry(
  entryId: number,
  payload: PromoteWaitlistPayload,
): Promise<ApiResponse<PromoteWaitlistResult>> {
  return httpRequest<ApiResponse<PromoteWaitlistResult>>(`/waitlist/${entryId}/promote`, {
    method: 'POST',
    body: payload,
  });
}
