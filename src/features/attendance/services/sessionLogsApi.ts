import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  ClassSessionLogsResponse,
  SessionLogScheduleItem,
  UpsertSessionLogPayload,
} from '../types/sessionLogs.types';

export async function fetchClassSessionLogs(classId: number): Promise<ClassSessionLogsResponse> {
  const res = await httpRequest<ApiResponse<ClassSessionLogsResponse>>(
    `/classes/${classId}/session-logs`,
  );
  return res.data;
}

export async function upsertScheduleSessionLog(
  scheduleId: number,
  payload: UpsertSessionLogPayload,
): Promise<{ session: SessionLogScheduleItem; message: string }> {
  const res = await httpRequest<ApiResponse<{ id: number; session: SessionLogScheduleItem }>>(
    `/schedules/${scheduleId}/session-log`,
    {
      method: 'PUT',
      body: payload,
    },
  );
  return {
    session: res.data.session,
    message: res.message || 'Đã lưu nội dung buổi học.',
  };
}

export async function updateCourseSessionLogPolicy(
  courseId: number,
  sessionLogEditHours: number,
): Promise<{ courseId: number; sessionLogEditHours: number; message: string }> {
  const res = await httpRequest<
    ApiResponse<{ courseId: number; courseCode: string; sessionLogEditHours: number }>
  >(`/staff/courses/${courseId}/session-log-policy`, {
    method: 'PATCH',
    body: { sessionLogEditHours },
  });
  return {
    courseId: res.data.courseId,
    sessionLogEditHours: res.data.sessionLogEditHours,
    message: res.message || 'Đã cập nhật hạn sửa nội dung buổi học.',
  };
}
