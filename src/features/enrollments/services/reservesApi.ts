import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  CreateReservePayload,
  EnrollmentReserveRow,
  ReserveListResult,
  ReserveReturnPreview,
  ReturnFromReservePayload,
  ReturnFromReserveResult,
} from '../types/reserves.types';

export async function fetchReserves(status?: string): Promise<ReserveListResult> {
  const suffix = status ? `?status=${encodeURIComponent(status)}` : '';
  const res = await httpRequest<ApiResponse<ReserveListResult>>(`/reserves${suffix}`);
  return res.data;
}

export async function createReserve(
  payload: CreateReservePayload,
): Promise<ApiResponse<EnrollmentReserveRow>> {
  return httpRequest<ApiResponse<EnrollmentReserveRow>>('/reserves', {
    method: 'POST',
    body: payload,
  });
}

export async function fetchReserveReturnPreview(
  reserveId: number,
  targetClassId: number,
): Promise<ReserveReturnPreview> {
  const res = await httpRequest<ApiResponse<ReserveReturnPreview>>(
    `/reserves/${reserveId}/return-preview?targetClassId=${targetClassId}`,
  );
  return res.data;
}

export async function returnFromReserve(
  reserveId: number,
  payload: ReturnFromReservePayload,
): Promise<ApiResponse<ReturnFromReserveResult>> {
  return httpRequest<ApiResponse<ReturnFromReserveResult>>(`/reserves/${reserveId}/return`, {
    method: 'POST',
    body: payload,
  });
}
