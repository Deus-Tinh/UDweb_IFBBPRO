import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  LessonDraft,
  ReviewRequest,
  ScheduleReview,
  ScheduleVersion,
} from '../types/approval';

type Result = Pick<ScheduleReview, 'classId' | 'status' | 'version'> & { id: number };

export async function fetchScheduleReviews() {
  const response = await httpRequest<ApiResponse<{ reviews: ScheduleReview[] }>>(
    '/staff/schedule-versions',
  );
  return response.data.reviews;
}

export async function fetchScheduleVersions(classId: number) {
  const response = await httpRequest<ApiResponse<{ versions: ScheduleVersion[] }>>(
    `/staff/classes/${classId}/schedule-versions`,
  );
  return response.data.versions;
}

export function draftLesson(body: LessonDraft & { classId: number }) {
  return httpRequest<ApiResponse<Result>>('/staff/schedules/drafts', { method: 'POST', body });
}

export function reviewSchedule(classId: number, body: ReviewRequest) {
  return httpRequest<ApiResponse<Result>>(`/staff/classes/${classId}/schedule-versions`, {
    method: 'POST',
    body,
  });
}

export function setSessionLock(scheduleId: number, locked: boolean, reason: string) {
  return httpRequest<ApiResponse<{ id: number; isLocked: boolean; checkinOpen: boolean }>>(
    `/staff/schedules/${scheduleId}/lock`,
    { method: 'PATCH', body: { locked, reason } },
  );
}
