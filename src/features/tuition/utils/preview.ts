import type { DiscountRequest } from '../types/discount';
export function previewDiscount(
  due: number,
  remaining: number,
  type: DiscountRequest['discountType'],
  value: number,
) {
  if (!Number.isSafeInteger(value) || value < 1 || (type === 'percent' && value > 100)) return null;
  const amount = type === 'fixed' ? value : Math.round((due * value) / 100);
  if (amount < 1 || amount > remaining) return null;
  return { amount, after: due - amount, balance: remaining - amount };
}
export function money(amount: number) {
  return amount.toLocaleString('vi-VN', { style: 'currency', currency: 'VND' });
}
