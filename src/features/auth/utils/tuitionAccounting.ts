import type {
  RefundPayoutStatus,
  RefundRequestRow,
  TuitionInvoiceRow,
} from '@/features/auth/types/auth.types';

export function getDisbursedRefundAmount(inv: TuitionInvoiceRow): number {
  if (inv.disbursedRefundAmount !== undefined) {
    return Math.max(0, Number(inv.disbursedRefundAmount));
  }
  return Math.max(0, Number(inv.amountRefunded ?? 0));
}

export function getPendingPayoutAmount(inv: TuitionInvoiceRow): number {
  return Math.max(0, Number(inv.pendingPayoutAmount ?? 0));
}

export function getLegacyUnreconciledRefundAmount(inv: TuitionInvoiceRow): number {
  return Math.max(0, Number(inv.legacyUnreconciledRefundAmount ?? 0));
}

export function getNetPaidAmount(inv: TuitionInvoiceRow): number {
  if (inv.netPaid !== undefined) {
    return Math.max(0, Number(inv.netPaid));
  }
  return Math.max(0, Number(inv.amountPaid) - getDisbursedRefundAmount(inv));
}

export function getRemainingBalance(inv: TuitionInvoiceRow): number {
  if (
    inv.paymentStatus === 'paid' ||
    inv.paymentStatus === 'partially_refunded' ||
    inv.paymentStatus === 'refunded' ||
    getPendingPayoutAmount(inv) > 0 ||
    getDisbursedRefundAmount(inv) > 0 ||
    getLegacyUnreconciledRefundAmount(inv) > 0
  ) {
    return 0;
  }
  return inv.remainingBalance ?? Math.max(0, Number(inv.amountDue) - Number(inv.amountPaid));
}

export function getRefundableBalance(inv: TuitionInvoiceRow): number {
  if (
    inv.paymentStatus === 'refunded' ||
    inv.hasLegacyUnreconciledRefund === true ||
    getLegacyUnreconciledRefundAmount(inv) > 0
  ) {
    return 0;
  }
  if (inv.refundableBalance !== undefined) {
    return Math.max(0, Number(inv.refundableBalance));
  }
  const reserved =
    getDisbursedRefundAmount(inv) +
    getPendingPayoutAmount(inv) +
    getLegacyUnreconciledRefundAmount(inv);
  return Math.max(0, Number(inv.amountPaid) - reserved);
}

export function formatInvoiceStatusLabel(
  inv: Pick<
    TuitionInvoiceRow,
    'paymentStatus' | 'pendingPayoutAmount' | 'hasLegacyUnreconciledRefund'
  >,
  variant: 'staff' | 'student' = 'staff',
): string {
  if (inv.hasLegacyUnreconciledRefund) {
    return 'Cần đối soát chứng từ';
  }
  if (getPendingPayoutAmount(inv as TuitionInvoiceRow) > 0) {
    return inv.paymentStatus === 'partially_refunded'
      ? 'Hoàn 1 phần (có khoản chờ chi)'
      : 'Đã duyệt hoàn (chờ chi)';
  }
  switch (inv.paymentStatus) {
    case 'unpaid':
      return 'Chưa đóng';
    case 'partial':
      return 'Đóng một phần';
    case 'paid':
      return variant === 'student' ? 'Đã đóng đủ' : 'Đã thu đủ';
    case 'partially_refunded':
      return 'Hoàn một phần';
    case 'refunded':
      return 'Đã hoàn đủ';
  }
}

export function resolveRefundPayoutStatus(rf: RefundRequestRow): RefundPayoutStatus | null {
  if (rf.status !== 'approved') {
    return null;
  }
  if (rf.payoutStatus) {
    return rf.payoutStatus;
  }
  if (rf.disbursementStatus === 'disbursed' || Boolean(rf.disbursedAt)) {
    return 'disbursed';
  }
  if (rf.disbursementStatus === 'pending_payout') {
    return 'pending_payout';
  }
  return 'legacy_unreconciled';
}

export function canAdminConfirmDisbursement(rf: RefundRequestRow): boolean {
  return resolveRefundPayoutStatus(rf) === 'pending_payout';
}

export function formatRefundPayoutLabel(rf: RefundRequestRow): string {
  const payout = resolveRefundPayoutStatus(rf);
  if (payout === 'disbursed') {
    return 'Đã chi';
  }
  if (payout === 'pending_payout') {
    return 'Chờ chi';
  }
  if (payout === 'legacy_unreconciled') {
    return 'Chờ đối soát chứng từ';
  }
  return '—';
}
