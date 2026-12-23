import type { RefundRequestRow, TuitionInvoiceRow } from '@/features/auth/types/auth.types';
import {
  canAdminConfirmDisbursement,
  formatInvoiceStatusLabel,
  formatRefundPayoutLabel,
  getDisbursedRefundAmount,
  getNetPaidAmount,
  getPendingPayoutAmount,
  getRefundableBalance,
  getRemainingBalance,
  resolveRefundPayoutStatus,
} from '@/features/auth/utils/tuitionAccounting';

export function verifyTuitionAccounting(): void {
  const assert = (cond: boolean, message: string) => {
    if (!cond) {
      throw new Error(`TuitionAccounting assertion failed: ${message}`);
    }
  };

  // Scenario 1: 5,000,000 paid, 1,000,000 approved (pending_payout), 0 disbursed -> netPaid MUST remain 5,000,000
  const pendingPayoutInvoice: TuitionInvoiceRow = {
    id: 10,
    invoiceCode: 'PT-TEST-010',
    classCode: 'IEL65-26A',
    amountDue: 5_000_000,
    amountPaid: 5_000_000,
    amountRefunded: 0,
    approvedRefundAmount: 1_000_000,
    pendingPayoutAmount: 1_000_000,
    disbursedRefundAmount: 0,
    legacyUnreconciledRefundAmount: 0,
    hasLegacyUnreconciledRefund: false,
    netPaid: 5_000_000,
    remainingBalance: 0,
    refundableBalance: 4_000_000,
    paymentStatus: 'paid',
    dueDate: '2026-12-20',
    paidAt: '2026-12-18 09:00:00',
  };

  assert(
    getDisbursedRefundAmount(pendingPayoutInvoice) === 0,
    'Disbursed refund must be 0 before payout confirmation',
  );
  assert(
    getPendingPayoutAmount(pendingPayoutInvoice) === 1_000_000,
    'Pending payout must reflect 1,000,000 reserved refund',
  );
  assert(
    getNetPaidAmount(pendingPayoutInvoice) === 5_000_000,
    'Thực thu (netPaid) must stay 5,000,000 until payout is disbursed',
  );
  assert(
    getRefundableBalance(pendingPayoutInvoice) === 4_000_000,
    'Refundable balance must reserve 1,000,000 pending payout -> 4,000,000 left',
  );
  assert(getRemainingBalance(pendingPayoutInvoice) === 0, 'Remaining tuition debt must remain 0');
  assert(
    formatInvoiceStatusLabel(pendingPayoutInvoice) === 'Đã duyệt hoàn (chờ chi)',
    'Pending payout invoice label must indicate approved pending disbursement',
  );

  // Scenario 2: After Admin confirms disburse -> netPaid becomes 4,000,000
  const disbursedInvoice: TuitionInvoiceRow = {
    ...pendingPayoutInvoice,
    amountRefunded: 1_000_000,
    pendingPayoutAmount: 0,
    disbursedRefundAmount: 1_000_000,
    netPaid: 4_000_000,
    paymentStatus: 'partially_refunded',
  };
  assert(
    getDisbursedRefundAmount(disbursedInvoice) === 1_000_000 &&
      getNetPaidAmount(disbursedInvoice) === 4_000_000 &&
      getRemainingBalance(disbursedInvoice) === 0,
    'After disbursement, netPaid becomes 4,000,000 and debt does not reopen',
  );

  // Scenario 3: Legacy unreconciled approved refund (no tuition_payments row)
  const legacyRefund: RefundRequestRow = {
    id: 1,
    invoiceId: 1,
    invoiceCode: 'PT-2026-001',
    amount: 1_000_000,
    reason: 'Legacy',
    status: 'approved',
    createdAt: '2026-12-17 08:14:43',
    disbursedAt: null,
    disbursementStatus: null,
    payoutStatus: 'legacy_unreconciled',
  };
  assert(
    resolveRefundPayoutStatus(legacyRefund) === 'legacy_unreconciled',
    'Legacy approved refund without ledger row must classify as legacy_unreconciled',
  );
  assert(
    !canAdminConfirmDisbursement(legacyRefund),
    'Admin must NOT see blind disburse button for legacy_unreconciled refund',
  );
  assert(
    formatRefundPayoutLabel(legacyRefund) === 'Chờ đối soát chứng từ',
    'Legacy unreconciled refund label must ask for reconciliation',
  );

  const pendingRefund: RefundRequestRow = {
    ...legacyRefund,
    id: 2,
    disbursementStatus: 'pending_payout',
    payoutStatus: 'pending_payout',
  };
  assert(
    canAdminConfirmDisbursement(pendingRefund),
    'Admin must be able to confirm payout when payoutStatus is pending_payout',
  );

  // Scenario 4: Partially-refunded invoice with unresolved legacy reserve must stay locked (0 refundable)
  const unresolvedLegacyPartial: TuitionInvoiceRow = {
    ...disbursedInvoice,
    amountRefunded: 1_000_000,
    disbursedRefundAmount: 0,
    pendingPayoutAmount: 0,
    legacyUnreconciledRefundAmount: 1_000_000,
    hasLegacyUnreconciledRefund: true,
    refundableBalance: undefined,
    netPaid: 5_000_000,
  };
  assert(
    getRefundableBalance(unresolvedLegacyPartial) === 0,
    'Legacy unreconciled partially_refunded invoice must report 0 refundable balance until reconciled',
  );
}
