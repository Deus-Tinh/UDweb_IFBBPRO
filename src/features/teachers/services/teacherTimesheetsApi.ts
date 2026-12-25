import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  SubmitTimesheetPayload,
  TeacherHoursSummaryResponse,
  TeacherTimesheetListResponse,
  TeacherTimesheetRow,
  TimesheetStatus,
} from '../types/teacherTimesheets.types';

export async function fetchTeacherTimesheets(
  filters: {
    status?: TimesheetStatus | 'all';
    teacherId?: number;
    classId?: number;
    fromDate?: string;
    toDate?: string;
  } = {},
): Promise<TeacherTimesheetListResponse> {
  const params = new URLSearchParams();
  if (filters.status) params.set('status', filters.status);
  if (filters.teacherId) params.set('teacherId', String(filters.teacherId));
  if (filters.classId) params.set('classId', String(filters.classId));
  if (filters.fromDate) params.set('fromDate', filters.fromDate);
  if (filters.toDate) params.set('toDate', filters.toDate);
  const q = params.toString();
  const res = await httpRequest<ApiResponse<TeacherTimesheetListResponse>>(
    `/teacher-timesheets${q ? `?${q}` : ''}`,
  );
  return res.data;
}

export async function fetchTeacherHoursSummary(
  filters: { teacherId?: number; fromDate?: string; toDate?: string } = {},
): Promise<TeacherHoursSummaryResponse> {
  const params = new URLSearchParams();
  if (filters.teacherId) params.set('teacherId', String(filters.teacherId));
  if (filters.fromDate) params.set('fromDate', filters.fromDate);
  if (filters.toDate) params.set('toDate', filters.toDate);
  const q = params.toString();
  const res = await httpRequest<ApiResponse<TeacherHoursSummaryResponse>>(
    `/teacher-timesheets/summary${q ? `?${q}` : ''}`,
  );
  return res.data;
}

export async function submitScheduleTimesheet(
  scheduleId: number,
  payload: SubmitTimesheetPayload,
): Promise<{ id: number; timesheet: TeacherTimesheetRow; message: string }> {
  const res = await httpRequest<ApiResponse<{ id: number; timesheet: TeacherTimesheetRow }>>(
    `/schedules/${scheduleId}/timesheet`,
    {
      method: 'PUT',
      body: payload,
    },
  );
  return {
    id: res.data.id,
    timesheet: res.data.timesheet,
    message: res.message || 'Đã ghi nhận giờ thực dạy.',
  };
}

export async function decideTeacherTimesheet(
  timesheetId: number,
  payload: { decision: 'approved' | 'rejected'; approvedMinutes?: number; reviewNote?: string },
): Promise<{ timesheet: TeacherTimesheetRow; message: string }> {
  const res = await httpRequest<ApiResponse<{ timesheet: TeacherTimesheetRow }>>(
    `/teacher-timesheets/${timesheetId}/decision`,
    {
      method: 'POST',
      body: payload,
    },
  );
  return {
    timesheet: res.data.timesheet,
    message: res.message || 'Đã xử lý bản chấm công.',
  };
}
