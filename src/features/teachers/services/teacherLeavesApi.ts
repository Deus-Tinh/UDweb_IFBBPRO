import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  CreateTeacherLeavePayload,
  TeacherLeaveDecisionResult,
  TeacherLeaveListResponse,
  TeacherLeaveRequestRow,
  TeacherLeaveStatus,
} from '../types/teacherLeaves.types';

export async function fetchTeacherLeaves(
  filters: { status?: TeacherLeaveStatus | 'all'; teacherId?: number } = {},
): Promise<TeacherLeaveListResponse> {
  const params = new URLSearchParams();
  if (filters.status) params.set('status', filters.status);
  if (filters.teacherId) params.set('teacherId', String(filters.teacherId));
  const query = params.toString();
  const res = await httpRequest<ApiResponse<TeacherLeaveListResponse>>(
    `/teacher-leaves${query ? `?${query}` : ''}`,
  );
  return res.data;
}

export async function createTeacherLeave(
  payload: CreateTeacherLeavePayload,
): Promise<{ data: TeacherLeaveDecisionResult & { id: number }; message: string }> {
  const res = await httpRequest<ApiResponse<TeacherLeaveDecisionResult & { id: number }>>(
    '/teacher-leaves',
    {
      method: 'POST',
      body: payload,
    },
  );
  return {
    data: res.data,
    message: res.message || 'Đã gửi đơn xin nghỉ dạy.',
  };
}

export async function decideTeacherLeave(
  leaveId: number,
  payload: { decision: 'approved' | 'rejected'; reviewNote?: string },
): Promise<{ data: TeacherLeaveDecisionResult; message: string }> {
  const res = await httpRequest<ApiResponse<TeacherLeaveDecisionResult>>(
    `/teacher-leaves/${leaveId}/decision`,
    {
      method: 'POST',
      body: payload,
    },
  );
  return {
    data: res.data,
    message: res.message || 'Đã xử lý đơn xin nghỉ dạy.',
  };
}

export async function cancelTeacherLeave(
  leaveId: number,
  note?: string,
): Promise<{ leave: TeacherLeaveRequestRow; message: string }> {
  const res = await httpRequest<ApiResponse<{ leave: TeacherLeaveRequestRow }>>(
    `/teacher-leaves/${leaveId}/cancel`,
    {
      method: 'POST',
      body: { note: note || '' },
    },
  );
  return {
    leave: res.data.leave,
    message: res.message || 'Đã hủy đơn xin nghỉ dạy.',
  };
}
