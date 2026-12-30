export interface Receipt {
  paymentId: number;
  amount: number;
  referenceCode: string | null;
  invoiceCode: string;
  studentName: string;
  transactedAt: string;
}
export interface PaymentVoid extends Receipt {
  id: number;
  status: 'pending' | 'approved' | 'rejected';
  reason: string;
  requestedBy: string;
  decidedBy: string | null;
  createdAt: string;
  decidedAt: string | null;
  decisionNote: string | null;
}
