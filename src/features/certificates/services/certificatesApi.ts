import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  CertificateEligibilityResult,
  CertificateListResult,
  CertificateRow,
  CertificateVerifyResult,
} from '../types/certificates.types';

export async function fetchCertificateEligibility(
  classId: number,
): Promise<CertificateEligibilityResult> {
  const res = await httpRequest<ApiResponse<CertificateEligibilityResult>>(
    `/certificates/eligibility?classId=${classId}`,
  );
  return res.data;
}

export async function fetchCertificates(params?: {
  studentId?: number;
  classId?: number;
  status?: string;
}): Promise<CertificateListResult> {
  const qs = new URLSearchParams();
  if (params?.studentId) qs.set('studentId', String(params.studentId));
  if (params?.classId) qs.set('classId', String(params.classId));
  if (params?.status) qs.set('status', params.status);
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  const res = await httpRequest<ApiResponse<CertificateListResult>>(`/certificates${suffix}`);
  return res.data;
}

export async function issueCertificate(
  enrollmentId: number,
  notes?: string,
): Promise<ApiResponse<CertificateRow>> {
  return httpRequest<ApiResponse<CertificateRow>>('/certificates', {
    method: 'POST',
    body: { enrollmentId, notes: notes || undefined },
  });
}

export async function revokeCertificate(
  certId: number,
  reason: string,
): Promise<ApiResponse<CertificateRow>> {
  return httpRequest<ApiResponse<CertificateRow>>(`/certificates/${certId}/revoke`, {
    method: 'POST',
    body: { reason },
  });
}

export async function verifyCertificateCode(code: string): Promise<CertificateVerifyResult> {
  const res = await httpRequest<ApiResponse<CertificateVerifyResult>>(
    `/certificates/verify?code=${encodeURIComponent(code.trim())}`,
    { skipAuth: true },
  );
  return res.data;
}
