import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  ClassAttendanceSummaryResponse,
  StaffAttendanceAlertsResponse,
  StudentAttendanceSummaryResponse,
} from '../types/attendanceAnalytics.types';

export async function fetchClassAttendanceSummary(
  classId: number,
  warningOnly = false,
): Promise<ClassAttendanceSummaryResponse> {
  const res = await httpRequest<ApiResponse<ClassAttendanceSummaryResponse>>(
    `/classes/${classId}/attendance-summary?warningOnly=${warningOnly ? 'true' : 'false'}`,
  );
  return res.data;
}

export async function fetchStaffAttendanceAlerts(
  filters: {
    classId?: number;
    courseId?: number;
    level?: 'all' | 'warning' | 'critical';
  } = {},
): Promise<StaffAttendanceAlertsResponse> {
  const params = new URLSearchParams();
  if (filters.classId) params.set('classId', String(filters.classId));
  if (filters.courseId) params.set('courseId', String(filters.courseId));
  if (filters.level) params.set('level', filters.level);
  const query = params.toString();
  const res = await httpRequest<ApiResponse<StaffAttendanceAlertsResponse>>(
    `/staff/attendance-alerts${query ? `?${query}` : ''}`,
  );
  return res.data;
}

export async function fetchStudentAttendanceSummary(
  studentId?: number | null,
): Promise<StudentAttendanceSummaryResponse> {
  const suffix = studentId ? `?studentId=${studentId}` : '';
  const res = await httpRequest<ApiResponse<StudentAttendanceSummaryResponse>>(
    `/student/attendance-summary${suffix}`,
  );
  return res.data;
}
