import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { AffectedScope, ChangePreview, ScheduleNotice } from '../types/affected';

export async function previewChanges(scope: AffectedScope) {
  const response = await httpRequest<ApiResponse<ChangePreview>>(
    '/staff/schedules/affected/preview',
    {
      method: 'POST',
      body: scope,
    },
  );
  return response.data;
}

export async function approveChanges(
  scope: AffectedScope,
  expected: ChangePreview,
  reason: string,
) {
  const response = await httpRequest<
    ApiResponse<{ scheduleIds: number[]; notificationCount: number }>
  >('/staff/schedules/affected/approve', { method: 'POST', body: { ...scope, expected, reason } });
  return response.data;
}

export async function fetchNotices() {
  const result = await httpRequest<ApiResponse<{ notifications: ScheduleNotice[] }>>(
    '/schedules/notifications',
  );
  return result.data.notifications;
}

export function markNoticeRead(id: number) {
  return httpRequest<ApiResponse<{ id: number }>>(`/schedules/notifications/${id}/read`, {
    method: 'PATCH',
  });
}
