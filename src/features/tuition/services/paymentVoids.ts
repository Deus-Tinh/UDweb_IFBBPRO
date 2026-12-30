import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { PaymentVoid, Receipt } from '../types/paymentVoid';

const path = '/payment-voids';
export async function listVoids() {
  const response =
    await httpRequest<ApiResponse<{ requests: PaymentVoid[]; receipts: Receipt[] }>>(path);
  return response.data;
}
export function requestVoid(paymentId: number, reason: string) {
  return httpRequest(path, { method: 'POST', body: { paymentId, reason: reason.trim() } });
}
export function decideVoid(id: number, decision: 'approved' | 'rejected', decisionNote: string) {
  return httpRequest(path + '/' + id + '/decision', {
    method: 'POST',
    body: { decision, decisionNote: decisionNote.trim() || undefined },
  });
}
