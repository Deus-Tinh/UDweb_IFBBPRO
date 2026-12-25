import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  ClassTransferPreview,
  ClassTransferRow,
  CreateClassTransferPayload,
  CreateClassTransferResult,
  EligibleTransferEnrollment,
} from '../types/classTransfers.types';

export async function fetchEligibleTransferEnrollments(): Promise<EligibleTransferEnrollment[]> {
  const res = await httpRequest<ApiResponse<{ items: EligibleTransferEnrollment[] }>>(
    '/class-transfers/eligible-enrollments',
  );
  return res.data.items;
}

export async function fetchClassTransferPreview(
  enrollmentId: number,
  targetClassId: number,
): Promise<ClassTransferPreview> {
  const res = await httpRequest<ApiResponse<ClassTransferPreview>>(
    `/class-transfers/preview?enrollmentId=${enrollmentId}&targetClassId=${targetClassId}`,
  );
  return res.data;
}

export async function fetchClassTransfers(studentId?: number): Promise<ClassTransferRow[]> {
  const suffix = studentId ? `?studentId=${studentId}` : '';
  const res = await httpRequest<ApiResponse<{ items: ClassTransferRow[] }>>(
    `/class-transfers${suffix}`,
  );
  return res.data.items;
}

export async function createClassTransfer(
  payload: CreateClassTransferPayload,
): Promise<ApiResponse<CreateClassTransferResult>> {
  return httpRequest<ApiResponse<CreateClassTransferResult>>('/class-transfers', {
    method: 'POST',
    body: payload,
  });
}
