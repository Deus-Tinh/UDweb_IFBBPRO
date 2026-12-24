import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  AdminTimesheetsData,
  StaffTimesheetsData,
  TeacherTimesheetsData,
  TimesheetAttendanceStatus,
} from '../types/timesheets';

function buildQuery(params?: { status?: string; teacherId?: number }): string {
  const qs = new URLSearchParams();
  if (params?.status) qs.set('status', params.status);
  if (params?.teacherId) qs.set('teacherId', String(params.teacherId));
  const raw = qs.toString();
  return raw ? `?${raw}` : '';
}

export async function fetchTeacherTimesheets(): Promise<TeacherTimesheetsData> {
  const res = await httpRequest<ApiResponse<TeacherTimesheetsData>>('/teacher/timesheets');
  return res.data;
}

export async function submitTeacherTimesheetCheckIn(
  scheduleId: number,
  note?: string,
): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number }>>(
    `/teacher/schedules/${scheduleId}/timesheet-checkin`,
    {
      method: 'POST',
      body: { note: note?.trim() || undefined },
    },
  );
  return res.message ?? 'Đã gửi check-in giảng dạy.';
}

export async function fetchStaffTimesheets(params?: {
  status?: string;
  teacherId?: number;
}): Promise<StaffTimesheetsData> {
  const res = await httpRequest<ApiResponse<StaffTimesheetsData>>(
    `/staff/timesheets${buildQuery(params)}`,
  );
  return res.data;
}

export async function confirmStaffTimesheet(payload: {
  scheduleId: number;
  attendanceStatus: TimesheetAttendanceStatus;
  taughtMinutes: number;
  note?: string;
}): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number }>>('/staff/timesheets', {
    method: 'POST',
    body: payload,
  });
  return res.message ?? 'Đã xác nhận chấm công giáo viên.';
}

export async function fetchAdminTimesheets(params?: {
  status?: string;
  teacherId?: number;
}): Promise<AdminTimesheetsData> {
  const res = await httpRequest<ApiResponse<AdminTimesheetsData>>(
    `/admin/timesheets${buildQuery(params)}`,
  );
  return res.data;
}

export async function decideAdminTimesheet(
  timesheetId: number,
  decision: 'approved' | 'rejected',
  reason?: string,
): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number }>>(
    `/admin/timesheets/${timesheetId}/decision`,
    {
      method: 'POST',
      body: { decision, reason: reason?.trim() || undefined },
    },
  );
  return res.message ?? 'Đã cập nhật quyết định duyệt công.';
}
