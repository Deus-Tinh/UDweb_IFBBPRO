import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  CancelSessionPayload,
  CancelSessionResponse,
  MakeupPayload,
  MakeupResponse,
  ReschedulePayload,
  RescheduleResponse,
  SessionHistoryResponse,
  SubstitutePayload,
  SubstituteResponse,
} from '../types/adjustments';

export function rescheduleSession(
  scheduleId: number,
  payload: ReschedulePayload,
): Promise<ApiResponse<RescheduleResponse>> {
  return httpRequest<ApiResponse<RescheduleResponse>>(`/staff/schedules/${scheduleId}/reschedule`, {
    method: 'POST',
    body: payload,
  });
}

export function assignSubstitute(
  scheduleId: number,
  payload: SubstitutePayload,
): Promise<ApiResponse<SubstituteResponse>> {
  return httpRequest<ApiResponse<SubstituteResponse>>(`/staff/schedules/${scheduleId}/substitute`, {
    method: 'POST',
    body: payload,
  });
}

export function cancelSession(
  scheduleId: number,
  payload: CancelSessionPayload,
): Promise<ApiResponse<CancelSessionResponse>> {
  return httpRequest<ApiResponse<CancelSessionResponse>>(`/staff/schedules/${scheduleId}/cancel`, {
    method: 'POST',
    body: payload,
  });
}

export function createMakeupSession(
  scheduleId: number,
  payload: MakeupPayload,
): Promise<ApiResponse<MakeupResponse>> {
  return httpRequest<ApiResponse<MakeupResponse>>(`/staff/schedules/${scheduleId}/makeup`, {
    method: 'POST',
    body: payload,
  });
}

export async function fetchSessionHistory(scheduleId: number): Promise<SessionHistoryResponse> {
  const response = await httpRequest<ApiResponse<SessionHistoryResponse>>(
    `/staff/schedules/${scheduleId}/history`,
  );
  return response.data;
}
