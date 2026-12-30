export const categories = {
  scholarship: 'Học bổng',
  sibling: 'Anh chị em',
  early_bird: 'Đăng ký sớm',
  policy: 'Chính sách',
  special: 'Trường hợp đặc biệt',
};
export interface DiscountRequest {
  invoiceId: number;
  discountCategory: keyof typeof categories;
  discountType: 'percent' | 'fixed';
  discountValue: number;
  reason: string;
}
export type Decision = 'approved' | 'rejected';
export interface Discount extends Omit<DiscountRequest, 'reason'> {
  id: number;
  invoiceCode: string;
  studentName: string;
  computedAmount: number;
  amountDueBefore: number;
  amountDueAfter: number;
  status: 'pending' | Decision;
  reason?: string;
  decisionNote?: string | null;
  createdAt: string;
}
