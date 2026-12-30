import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { Discount, DiscountRequest, Decision } from '../types/discount';
const path = '/tuition-discounts';
export async function listDiscounts() {
  const response = await httpRequest<ApiResponse<{ discounts: Discount[] }>>(path);
  return response.data.discounts;
}
export function requestDiscount(body: DiscountRequest) {
  return httpRequest(path, { method: 'POST', body });
}
export function decideDiscount(id: number, decision: Decision, decisionNote: string) {
  return httpRequest(`${path}/${id}/decision`, {
    method: 'POST',
    body: { decision, decisionNote: decisionNote.trim() || undefined },
  });
}
